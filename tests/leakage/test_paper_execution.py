import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

import pytest

from apps.cli.paper import open_desk
from libs.contracts.paper import PaperOrder, PaperPortfolio, PaperQuote, PaperRiskApproval
from services.ledger.audit import verify_existing

MARK = datetime(2026, 11, 28, 14, 30, tzinfo=UTC)


def order(key: str, mode: Literal["DEMO", "LIVE"] = "DEMO", size: int = 10) -> PaperOrder:
    return PaperOrder(
        request_id=key,
        symbol="SPY",
        mode=mode,
        side="buy",
        quantity=size,
        limit_cents=10000,
        probability_up=0.7,
        decided_at=MARK,
    )


def quote() -> PaperQuote:
    return PaperQuote(symbol="SPY", price_cents=10000, event_time=MARK, knowable_at=MARK)


def fill_count(path: Path) -> int:
    with closing(sqlite3.connect(path)) as db:
        return int(db.execute("SELECT count(*) FROM paper_fills").fetchone()[0])


def test_live_risk_expiry_and_replay_are_blocked(tmp_path: Path) -> None:
    path = tmp_path / "paper.db"
    desk = open_desk(path, lambda: MARK)
    assert desk.submit(order("live", "LIVE"), quote()).fill_id is None
    assert desk.submit(order("oversize", size=1000), quote()).fill_id is None
    future = quote().model_copy(update={"knowable_at": MARK + timedelta(seconds=1)})
    assert "unavailable" in desk.submit(order("future"), future).reason
    opening = desk.submit(order("ok"), quote())
    assert opening.fill_id == 1 and opening.fee_cents == 50
    assert verify_existing(path, opening.audit_head) == opening.audit_head
    with pytest.raises(ValueError, match="consumed"):
        desk.submit(order("ok", size=9), quote())
    later = open_desk(path, lambda: MARK + timedelta(seconds=31))
    assert later.submit(order("expired"), quote()).fill_id is None
    assert fill_count(path) == 1
    with closing(sqlite3.connect(path)) as db:
        payloads = [json.loads(p) for (p,) in db.execute("select payload from audit order by sequence")]
        actual = db.execute("select id,decision_ref from paper_fills").fetchone()
    decision = next(
        row for row in payloads if row.get("kind") == "paper_decision" and row["request_id"] == "ok"
    )
    assert decision["risk"]["decision"]["approved"] and decision["compliance"]["decision"]["cleared"]
    assert actual[0] == opening.fill_id


def test_kill_switch_persists_and_is_audited(tmp_path: Path) -> None:
    path = tmp_path / "paper.db"
    desk = open_desk(path, lambda: MARK)
    assert desk.set_halt(True) == verify_existing(path)
    reopened = open_desk(path, lambda: MARK)
    assert "kill switch" in reopened.submit(order("blocked"), quote()).reason
    reopened.set_halt(False)
    assert reopened.submit(order("allowed"), quote()).fill_id == 1


def test_gateway_refuses_mismatched_risk_and_compliance(tmp_path: Path) -> None:
    path = tmp_path / "paper.db"
    desk = open_desk(path, lambda: MARK)
    risk = desk._risk
    compliance = desk._compliance

    def mismatch_risk(
        draft: PaperOrder, mark: PaperQuote, state: PaperPortfolio, now: datetime
    ) -> PaperRiskApproval:
        return risk(draft, mark, state, now).model_copy(update={"order_ref": "different"})

    desk._risk = mismatch_risk
    assert "Risk approval does not match" in desk.submit(order("wrong-risk"), quote()).reason
    desk._risk = risk
    desk._compliance = lambda o, r, t: compliance(o, r, t).model_copy(update={"risk_ref": "different"})
    assert "Compliance approval mismatch" in desk.submit(order("wrong-compliance"), quote()).reason
    assert fill_count(path) == 0


def test_append_failure_rolls_back_fill_and_request(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from services.execution import paper

    path = tmp_path / "paper.db"
    desk = open_desk(path, lambda: MARK)
    original = paper.append_audit
    before = verify_existing(path)

    def fail(db: sqlite3.Connection, payload: str) -> str:
        if json.loads(payload).get("kind") == "paper_fill":
            raise sqlite3.OperationalError("fixture disk failure")
        return original(db, payload)

    with monkeypatch.context() as context:
        context.setattr(paper, "append_audit", fail)
        with pytest.raises(sqlite3.OperationalError, match="disk"):
            desk.submit(order("retry"), quote())
    assert fill_count(path) == 0 and verify_existing(path) == before
    assert desk.submit(order("retry"), quote()).fill_id == 1


def test_concurrent_requests_can_only_fill_once(tmp_path: Path) -> None:
    path = tmp_path / "paper.db"
    desk = open_desk(path, lambda: MARK)

    def submit(_: int) -> int | None:
        try:
            return desk.submit(order("same"), quote()).fill_id
        except ValueError as error:
            assert "consumed" in str(error)
            return None

    with ThreadPoolExecutor(4) as worker:
        assert list(worker.map(submit, range(4))).count(1) == 1
    assert fill_count(path) == 1


def test_audit_tampering_blocks_submission(tmp_path: Path) -> None:
    path = tmp_path / "paper.db"
    desk = open_desk(path, lambda: MARK)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE audit SET payload='changed' WHERE sequence=1")
    with pytest.raises(ValueError, match="entry 1"):
        desk.submit(order("reject"), quote())
    assert fill_count(path) == 0


def test_independent_compliance_veto_and_socket_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import socket

    def block(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Paper gates must never open a socket")

    monkeypatch.setattr(socket, "socket", block)
    path = tmp_path / "paper.db"
    desk = open_desk(path, lambda: MARK)
    low_price = quote().model_copy(update={"price_cents": 100})
    denied = desk.submit(order("compliance-only", size=101), low_price)
    assert denied.fill_id is None and "compliance limit" in denied.reason
    assert desk.submit(order("accepted"), quote()).fill_id == 1


def test_expiry_is_rechecked_after_compliance(tmp_path: Path) -> None:
    path = tmp_path / "paper.db"
    times = iter((MARK, MARK, MARK + timedelta(seconds=31)))
    desk = open_desk(path, lambda: next(times))
    assert "expiry" in desk.submit(order("race"), quote()).reason
    assert fill_count(path) == 0
