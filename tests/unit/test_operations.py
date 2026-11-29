import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from apps.cli.paper import demo, open_desk
from libs.common.pit import LookAheadError
from libs.contracts.models import LLMCallRecord
from services.ledger.audit import AuditLedger
from services.observability.drift import DriftSample, compare_drift
from services.observability.status import observe_audit


def test_paper_health_checks_audit_checkpoint_and_operator_halt(tmp_path: Path) -> None:
    stamp = datetime(2026, 11, 28, 14, 30, tzinfo=UTC)
    path = tmp_path / "paper.db"
    assert observe_audit(path, "bad").ledger.status == "down"
    good = demo(path, "health", "DEMO").audit_head
    assert observe_audit(path, good).desk.status == "healthy"
    stopped = open_desk(path, lambda: stamp).set_halt(True)
    assert observe_audit(path, good).ledger.status == "down"
    status = observe_audit(path, stopped)
    assert status.ledger.status == "healthy"
    assert status.desk.detail == "operator_halt"


def test_charges_come_from_terminal_events_without_losing_outstanding_calls(tmp_path: Path) -> None:
    ledger = AuditLedger(tmp_path / "research.db")
    record = LLMCallRecord(
        call_id="complete",
        timestamp=datetime(2025, 1, 1, tzinfo=UTC),
        provider="fixture",
        model="fixture",
        prompt_hash="redacted",
        input_tokens=0,
        output_tokens=0,
        cost_microusd=0,
        elapsed_ms=0,
        price_version="example",
        status="started",
    )
    first = ledger.append(
        json.dumps(
            {"kind": "research_authorization", "decision": record.timestamp.isoformat(), "arm": "vote"}
        )
    )
    ledger.append(record.model_dump_json())
    ledger.append(record.model_copy(update={"status": "valid", "cost_microusd": 700}).model_dump_json())
    ledger.append('{"kind":"position"}')
    second = ledger.append(
        json.dumps(
            {"kind": "research_authorization", "decision": record.timestamp.isoformat(), "arm": "debate"}
        )
    )
    head = ledger.append(record.model_copy(update={"call_id": "pending"}).model_dump_json())
    status = observe_audit(ledger.path, head)
    decisions = {group.decision_ref: group for group in status.costs}
    assert decisions[first].research_mode == "vote"
    assert decisions[first].settled_microusd == 700
    assert decisions[first].terminal_calls == 1
    assert decisions[second].research_mode == "debate"
    assert decisions[second].outstanding_calls == 1


def test_drift_alerts_respect_settlement_time() -> None:
    def window(start: datetime, shift: int, outcome: bool) -> tuple[DriftSample, ...]:
        return tuple(
            DriftSample(
                feature=index + shift,
                prediction=0.9,
                outcome=outcome,
                decided_at=start + timedelta(days=index),
                settled_at=start + timedelta(days=index + 1),
            )
            for index in range(20)
        )

    anchor = datetime(2025, 1, 1, tzinfo=UTC)
    reference = window(anchor, 0, True)
    current = window(anchor + timedelta(days=21), 100, False)
    report = compare_drift(reference, current, anchor + timedelta(days=41))
    assert report.feature_alert and report.calibration_alert
    with pytest.raises(LookAheadError):
        compare_drift(reference, current, anchor + timedelta(days=40))
