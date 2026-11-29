"""Build chronological System 1 datasets from a pinned audit snapshot."""

import json
import sqlite3
import unicodedata
from collections import Counter
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from libs.common.pit import assert_point_in_time
from libs.common.sqlite_audit import verify_audit
from libs.contracts.models import Frozen, _UtcTimestamp

Task = Literal["router_escalation", "event_severity", "verifier_grounding", "compliance_check"]
Partition = Literal["train", "validation", "test"]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Identifier = Annotated[str, StringConstraints(min_length=1, max_length=128, strip_whitespace=True)]
LABELS: dict[Task, tuple[str, ...]] = {
    "router_escalation": ("clear", "flag", "reduce", "halt"),
    "event_severity": ("low", "moderate", "severe"),
    "verifier_grounding": ("grounded", "ungrounded"),
    "compliance_check": ("clear", "flag"),
}
PARTITIONS: tuple[Partition, ...] = ("train", "validation", "test")


class Observation(Frozen):
    """A contemporaneous teacher decision and its separate input snapshot."""

    kind: Literal["system1_observation_v1"]
    task: Task
    group_id: Identifier
    decision_at: _UtcTimestamp
    state: str = Field(min_length=1, max_length=8192)
    state_knowable_at: _UtcTimestamp
    label: str
    label_knowable_at: _UtcTimestamp

    @model_validator(mode="after")
    def check_observation(self) -> "Observation":
        assert_point_in_time(self.state_knowable_at, self.decision_at)
        assert_point_in_time(self.label_knowable_at, self.decision_at)
        if self.label not in LABELS[self.task] or not self.state.strip():
            raise ValueError("Observation requires a nonempty state and a task label")
        return self


class SplitPlan(Frozen):
    validation_start: _UtcTimestamp
    test_start: _UtcTimestamp
    embargo_seconds: int = Field(gt=0)

    @model_validator(mode="after")
    def check_window(self) -> "SplitPlan":
        if (self.test_start - self.validation_start).total_seconds() <= self.embargo_seconds:
            raise ValueError("Validation window must extend beyond the embargo")
        return self

    def assign(self, row: Observation) -> Partition | None:
        embargo = timedelta(seconds=self.embargo_seconds)
        if row.decision_at < self.validation_start:
            return "train"
        if row.decision_at >= self.test_start + embargo:
            return "test"
        if self.validation_start + embargo <= row.decision_at < self.test_start:
            return "validation"
        return None


class Example(Frozen):
    partition: Partition
    receipt: Digest
    observation: Observation


class TaskSupport(Frozen):
    task: Task
    partition: Partition
    class_counts: tuple[tuple[str, int], ...]
    minimum_class_support: int


class Dataset(Frozen):
    schema_version: Literal[1] = 1
    source_head: Digest
    code_version: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
    split: SplitPlan
    support: tuple[TaskSupport, ...]
    embargoed: int
    examples: tuple[Example, ...]

    def canonical_bytes(self) -> bytes:
        return json.dumps(
            self.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

    def digest(self) -> str:
        return sha256(self.canonical_bytes()).hexdigest()


def _read_snapshot(path: Path, expected_head: str) -> tuple[tuple[str, Observation], ...]:
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db, db:
        db.execute("BEGIN")
        verify_audit(db, expected_head)
        rows = []
        for digest, payload in db.execute("SELECT digest, payload FROM audit ORDER BY sequence"):
            entry = json.loads(payload)
            kind = entry.get("kind") if isinstance(entry, dict) else None
            if isinstance(kind, str) and kind.startswith("system1_observation_"):
                rows.append((digest, Observation.model_validate(entry)))
        return tuple(rows)


def build_dataset(path: Path, expected_head: str, plan: SplitPlan, code_version: str) -> Dataset:
    rows = sorted(_read_snapshot(path, expected_head), key=lambda item: (item[1].decision_at, item[0]))
    if not rows:
        raise ValueError("No contemporaneous System 1 observations in the pinned audit ledger")
    group_splits: dict[str, Partition] = {}
    snapshot_splits: dict[str, Partition] = {}
    counts: Counter[tuple[Task, Partition, str]] = Counter()
    examples = []
    embargoed = 0
    for receipt, row in rows:
        partition = plan.assign(row)
        if partition is None:
            embargoed += 1
            continue
        normalized = " ".join(unicodedata.normalize("NFKC", row.state).casefold().split())
        if (
            group_splits.setdefault(row.group_id, partition) != partition
            or snapshot_splits.setdefault(normalized, partition) != partition
        ):
            raise ValueError("A decision group or normalized input crosses split boundaries")
        counts[row.task, partition, row.label] += 1
        examples.append(Example(partition=partition, receipt=receipt, observation=row))
    if not examples:
        raise ValueError("No System 1 observations outside the embargo")
    support = []
    for task, labels in LABELS.items():
        for partition in PARTITIONS:
            values = tuple((label, counts[task, partition, label]) for label in labels)
            support.append(
                TaskSupport(
                    task=task,
                    partition=partition,
                    class_counts=values,
                    minimum_class_support=min(count for _, count in values),
                )
            )
    return Dataset(
        source_head=expected_head,
        code_version=code_version,
        split=plan,
        support=tuple(support),
        embargoed=embargoed,
        examples=tuple(examples),
    )
