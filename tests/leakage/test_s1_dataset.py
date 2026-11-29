import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from apps.cli.main import main
from libs.common.pit import LookAheadError
from services.ledger.audit import AuditLedger
from services.system1.dataset import Dataset, SplitPlan, build_dataset

START = datetime(2025, 1, 1, tzinfo=UTC)
PLAN = SplitPlan(
    validation_start=START + timedelta(days=10),
    test_start=START + timedelta(days=20),
    embargo_seconds=86400,
)
VERSION = "a" * 40


def append(ledger: AuditLedger, day: int, **changes: object) -> str:
    timestamp = (START + timedelta(days=day)).isoformat()
    return ledger.append(
        json.dumps(
            {
                "kind": "system1_observation_v1",
                "task": "router_escalation",
                "group_id": f"group-{day}",
                "state": f"state on day {day}",
                "decision_at": timestamp,
                "state_knowable_at": timestamp,
                "label": "clear",
                "label_knowable_at": timestamp,
            }
            | changes
        )
    )


@pytest.mark.parametrize("field", ["label_knowable_at", "state_knowable_at"])
def test_build_rejects_future_data_even_in_embargo(tmp_path: Path, field: str) -> None:
    ledger = AuditLedger(tmp_path / "audit.db")
    head = append(ledger, 10, **{field: (PLAN.validation_start + timedelta(seconds=1)).isoformat()})
    with pytest.raises(LookAheadError):
        build_dataset(ledger.path, head, PLAN, VERSION)


@pytest.mark.parametrize("changes", [{"group_id": "group-1"}, {"state": " ＳＴＡＴＥ  on Day 1 "}])
def test_build_rejects_cross_split_duplicate(tmp_path: Path, changes: dict[str, str]) -> None:
    ledger = AuditLedger(tmp_path / "audit.db")
    append(ledger, 1)
    head = append(ledger, 21, **changes)
    with pytest.raises(ValueError, match="crosses split boundaries"):
        build_dataset(ledger.path, head, PLAN, VERSION)


def test_build_is_anchored_and_exports_a_deterministic_bundle(tmp_path: Path) -> None:
    ledger = AuditLedger(tmp_path / "audit.db")
    ledger.append('{"kind":"paper_fill","outcome":"profit"}')
    append(ledger, 21, label="halt")
    append(ledger, 10)
    append(ledger, 11)
    append(ledger, 20)
    prior = append(ledger, 1)
    head = append(ledger, 4, label="flag")
    with pytest.raises(ValueError, match="does not match checkpoint"):
        build_dataset(ledger.path, prior, PLAN, VERSION)

    bundle = build_dataset(ledger.path, head, PLAN, VERSION)
    assert [example.partition for example in bundle.examples] == ["train", "train", "validation", "test"]
    assert bundle.embargoed == 2
    assert bundle.support[0].class_counts == (("clear", 1), ("flag", 1), ("reduce", 0), ("halt", 0))
    assert bundle.support[0].minimum_class_support == 0
    assert bundle.digest() == build_dataset(ledger.path, head, PLAN, VERSION).digest()
    new_head = append(ledger, 22)
    assert bundle.digest() != build_dataset(ledger.path, new_head, PLAN, VERSION).digest()

    output = tmp_path / "dataset.json"
    args = [
        "system1",
        "dataset",
        str(ledger.path),
        "--expected-head",
        new_head,
        "--code-version",
        VERSION,
        "--validation-start",
        PLAN.validation_start.isoformat(),
        "--test-start",
        PLAN.test_start.isoformat(),
        "--embargo-seconds",
        str(PLAN.embargo_seconds),
        "--output",
        str(output),
    ]
    assert main(args) == 0
    saved = Dataset.model_validate_json(output.read_bytes())
    assert saved.digest() == hashlib.sha256(output.read_bytes()).hexdigest()
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2
    assert saved.canonical_bytes() == output.read_bytes()


def test_legacy_and_outcome_events_cannot_become_training_labels(tmp_path: Path) -> None:
    ledger = AuditLedger(tmp_path / "audit.db")
    head = ledger.append('{"kind":"paper_decision","cleared":true}')
    with pytest.raises(ValueError, match="No contemporaneous System 1 observations"):
        build_dataset(ledger.path, head, PLAN, VERSION)


def test_unknown_observation_schema_fails_closed(tmp_path: Path) -> None:
    ledger = AuditLedger(tmp_path / "audit.db")
    head = append(ledger, 1, kind="system1_observation_v2")
    with pytest.raises(ValueError, match="system1_observation_v1"):
        build_dataset(ledger.path, head, PLAN, VERSION)
