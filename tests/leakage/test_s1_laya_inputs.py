import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from services.ledger.audit import AuditLedger
from services.system1 import laya_input
from services.system1.dataset import LABELS, SplitPlan, Task, build_dataset


@pytest.mark.parametrize("task", list(LABELS))
def test_training_adapter_keeps_test_and_audit_metadata_out(tmp_path: Path, task: Task) -> None:
    start = datetime(2025, 1, 1, tzinfo=UTC)
    split = SplitPlan(
        validation_start=start + timedelta(days=5),
        test_start=start + timedelta(days=9),
        embargo_seconds=86400,
    )
    ledger = AuditLedger(tmp_path / "audit.db")
    for partition, day in (("train", 0), ("validation", 6), ("test", 10)):
        moment = (start + timedelta(days=day)).isoformat()
        for index, label in enumerate(LABELS[task]):
            head = ledger.append(
                json.dumps(
                    {
                        "kind": "system1_observation_v1",
                        "task": task,
                        "group_id": f"internal-{partition}-{index}",
                        "decision_at": moment,
                        "state": f"{partition}-only state {index}",
                        "state_knowable_at": moment,
                        "label": label,
                        "label_knowable_at": moment,
                    }
                )
            )
    dataset = build_dataset(ledger.path, head, split, "a" * 40)
    bundle = dataset.canonical_bytes()
    with pytest.raises(ValueError, match="checksum mismatch"):
        laya_input.prepare_training(bundle + b" ", dataset.digest(), task)
    inputs = laya_input.prepare_training(bundle, dataset.digest(), task)
    assert inputs == laya_input.prepare_training(bundle, dataset.digest(), task)
    for partition, payload in (("train", inputs.train_jsonl), ("validation", inputs.validation_jsonl)):
        rows = sorted((json.loads(line) for line in payload.splitlines()), key=lambda row: row["state"])
        assert len(rows) == len(LABELS[task])
        assert b"test-only" not in payload and b"internal-" not in payload
        for index, row in enumerate(rows):
            assert set(row) == {"state", "questions", "expected"}
            assert row["state"] == f"{partition}-only state {index}"
            expected = index if task == "event_severity" else LABELS[task][index]
            assert row["expected"] == {task: expected}
            assert row["questions"][task]["type"] == ("score" if task == "event_severity" else "choice")

    with pytest.raises(ValueError, match="Missing .* train labels"):
        subset = dataset.model_copy(update={"examples": dataset.examples[1:]})
        laya_input.prepare_training(subset.canonical_bytes(), subset.digest(), task)


def test_checkpoint_preflight_refuses_tampering_and_unverified_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "checkpoint"
    root.mkdir()
    weights = root / "model.safetensors"
    data = b"synthetic weights"
    weights.write_bytes(data)
    monkeypatch.setattr(laya_input, "CHECKPOINT_FILES", ((weights.name, sha256(data).hexdigest()),))
    laya_input.verify_checkpoint(root)
    extra = root / "special_tokens_map.json"
    extra.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="pinned manifest"):
        laya_input.verify_checkpoint(root)
    extra.unlink()
    weights.write_bytes(data + b"x")
    with pytest.raises(ValueError, match="checksum mismatch"):
        laya_input.verify_checkpoint(root)
