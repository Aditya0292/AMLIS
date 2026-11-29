"""Reproducible synthetic teacher observations for GPU pipeline verification."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from random import Random

from services.ledger.audit import AuditLedger
from services.system1.dataset import Dataset, Observation, SplitPlan, Task, build_dataset

_START = datetime(2025, 1, 1, 21, tzinfo=UTC)
_PLAN = SplitPlan(
    validation_start=_START + timedelta(days=40),
    test_start=_START + timedelta(days=60),
    embargo_seconds=86400,
)
_CASES: dict[Task, tuple[tuple[str, str], ...]] = {
    "router_escalation": (
        ("clear", "Three research opinions agree. Volatility and spread stayed within limits."),
        ("flag", "Two opinions disagree. Data is current and remaining risk checks are ordinary."),
        ("reduce", "Spread widened and several stress tests failed. Quotes are still current."),
        ("halt", "The only usable quote is stale and its evidence source cannot be verified."),
    ),
    "event_severity": (
        ("low", "A scheduled analyst note caused a small move and no increase in volume."),
        ("moderate", "A company revised earnings guidance and its shares moved sharply."),
        ("severe", "Trading was suspended across several venues after liquidity vanished."),
    ),
    "verifier_grounding": (
        ("grounded", "The claim says opening volume was {value}. The cited trace shows {value}."),
        ("ungrounded", "The claim says opening volume was {value}. The cited trace shows {other}."),
    ),
    "compliance_check": (
        ("clear", "The symbol is within the approved paper universe and the demo account is active."),
        ("flag", "The proposed symbol appears on an exclusion list in the active paper policy."),
    ),
}


def build_fixture(ledger_path: Path, code_version: str) -> Dataset:
    """Generate teaching fixtures that have no market execution or provider cost."""
    with ledger_path.open("xb"):
        pass
    ledger = AuditLedger(ledger_path)
    rng = Random(20261129)
    for partition_start, days in ((0, 32), (41, 8), (61, 8)):
        for day in range(partition_start, partition_start + days):
            stamp = _START + timedelta(days=day)
            for task, cases in _CASES.items():
                for index, (label, template) in enumerate(cases):
                    value = rng.randrange(1000, 99000)
                    state = template.format(value=value, other=value + rng.randrange(10, 300))
                    state += f" The contemporaneous reference count was {value}."
                    observation = Observation(
                        kind="system1_observation_v1",
                        task=task,
                        group_id=f"synthetic-{day}-{task}-{index}",
                        decision_at=stamp,
                        state_knowable_at=stamp,
                        label_knowable_at=stamp,
                        state=state,
                        label=label,
                    )
                    ledger.append(observation.model_dump_json())
    return build_dataset(ledger_path, ledger.verify(), _PLAN, code_version)
