import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from apps.cli import assurance
from apps.cli.paper import demo, open_desk
from libs.contracts.paper import PaperOrder, PaperQuote
from services.ledger.audit import verify_existing


@pytest.mark.parametrize(
    ("case", "quantity", "level"),
    [
        ("pass", 10, "clear"),
        ("flag", 10, "flag"),
        ("reduce", 5, "reduce"),
        ("abstain", 0, "clear"),
        ("halt", 0, "halt"),
    ],
)
def test_paper_fixture_audits_assurance_before_submission(
    tmp_path: Path,
    case: str,
    quantity: int,
    level: str,
) -> None:
    path = tmp_path / "paper.db"
    result = demo(path, case, "DEMO", case)
    assert result.quantity == quantity
    assert (result.fill_id is not None) == (quantity > 0)
    assert verify_existing(path, result.audit_head) == result.audit_head
    with closing(sqlite3.connect(path)) as db:
        entries = [
            (digest, json.loads(p))
            for digest, p in db.execute("select digest,payload from audit order by sequence")
        ]
    receipt, advice = next((digest, p) for digest, p in entries if p["kind"] == "paper_assurance")
    assert advice["rationale"] and advice["decision"]["abstain"] == (quantity == 0)
    assert advice["decision"]["level"] == level
    order_entries = [p for _, p in entries if p["kind"] == "paper_decision"]
    if quantity:
        assert len(order_entries) == 1 and order_entries[0]["assurance_ref"] == receipt
        assert order_entries[0]["risk"]["decision"]["approved"]
        assert order_entries[0]["compliance"]["decision"]["cleared"]
        assert order_entries[0]["order"]["quantity"] == quantity
    else:
        assert not order_entries


def test_assurance_receipt_cannot_authorize_a_different_order(tmp_path: Path) -> None:
    path = tmp_path / "paper.db"
    outcome = demo(path, "original", "DEMO", "reduce")
    with closing(sqlite3.connect(path)) as db:
        records = [json.loads(payload) for (payload,) in db.execute("select payload from audit")]
    entry = next(record for record in records if record["kind"] == "paper_decision")
    original = PaperOrder.model_validate(entry["order"])
    quote = PaperQuote(
        symbol=original.symbol,
        price_cents=original.limit_cents,
        event_time=original.decided_at,
        knowable_at=original.decided_at,
    )
    other = PaperOrder.model_validate(original.model_dump() | {"request_id": "other", "quantity": 10})
    desk = open_desk(path, lambda: original.decided_at)
    with pytest.raises(ValueError, match="Assurance receipt does not match the submission"):
        desk.submit(other, quote, assurance_ref=entry["assurance_ref"])
    assert verify_existing(path, outcome.audit_head) == outcome.audit_head


def test_rationale_failure_records_abstention(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def invalid_rationale(*_args: object) -> str:
        raise ValueError("Invalid rationale")

    monkeypatch.setattr(assurance, "rationale", invalid_rationale)
    path = tmp_path / "paper.db"
    outcome = demo(path, "original", "DEMO")
    assert outcome.fill_id is None
    assert outcome.reason == "Abstain | rationale unavailable"
    with closing(sqlite3.connect(path)) as db:
        records = [json.loads(payload) for (payload,) in db.execute("select payload from audit")]
    assert len(records) == 1
    assert records[0]["kind"] == "paper_assurance"
    assert "rationale_unavailable" in records[0]["decision"]["reasons"]
    assert verify_existing(path, outcome.audit_head) == outcome.audit_head
