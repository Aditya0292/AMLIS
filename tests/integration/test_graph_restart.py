from datetime import UTC, datetime

import pytest

from apps.cli.replay_ensemble import ANALYST_ROLES, recorded_debate
from libs.contracts.models import ResearchEvidence
from services.llm_research.offline_resume import ResumableFixture
from services.llm_research.provider import Limits, Meter


def test_restart_mid_debate_preserves_reports_meter_and_call_ids(tmp_path, monkeypatch):
    # Fix process telemetry to compare every field in the two raw meter streams.
    monkeypatch.setattr("services.llm_research.provider.monotonic_ns", lambda: 123456)
    path = tmp_path / "graph.db"
    at = datetime(2024, 12, 27, tzinfo=UTC)
    evidence = tuple(
        ResearchEvidence(evidence_id=role, source=role, knowable_at=at, text="signal=positive")
        for role in ANALYST_ROLES
    )

    def run(provider):
        records = []
        meter = Meter(
            Limits(1, 2, 50000, 500000, 500000, "simulated", 256), records.append, run_id="restart-v1"
        )
        reports = recorded_debate(meter, provider, at, evidence, include_advisory=True)
        provider.assert_consumed()
        return reports, records

    class Interrupted(ResumableFixture):
        def complete(self, prompt, max_output):
            if self.position == 6:
                raise RuntimeError("process interrupted")
            return super().complete(prompt, max_output)

    broken = Interrupted(path, "restart-v1", "mock")
    with pytest.raises(RuntimeError, match="interrupted"):
        run(broken)
    with pytest.raises(ValueError, match="checksum"):
        ResumableFixture(path, "other", "mock", expected_head=broken.head)
    resumed = ResumableFixture(path, "restart-v1", "mock", expected_head=broken.head)
    with pytest.raises(ValueError, match="diverged"):
        resumed.complete("changed", 256)
    with pytest.raises(ValueError, match="Unconsumed"):
        resumed.assert_consumed()
    control = ResumableFixture(tmp_path / "control.db", "restart-v1", "mock")
    reports, records = run(resumed)
    assert len(reports) == 12 and reports[-1].role == "trader"
    assert resumed.reused == 6 and resumed.position == 12
    assert (reports, records) == run(control)
    assert resumed.head == control.head
