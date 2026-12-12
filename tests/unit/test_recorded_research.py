from datetime import UTC, datetime
from pathlib import Path

import pytest

from apps.cli.research import append_research_call
from services.ledger.audit import AuditLedger
from services.llm_research.provider import Completion, Limits, Meter, Provider
from services.llm_research.recording import RecordingProvider, ReplayProvider


def test_recorded_provider_replays_identical_head_and_cost_without_live_calls(tmp_path: Path) -> None:
    class SingleUseProvider:
        name = "provider-fixture"
        model = "pinned-snapshot"
        calls = 0

        def complete(self, prompt: str, max_output: int) -> Completion:
            self.calls += 1
            if self.calls == 1:
                raise OSError("Transient transport failure")
            assert self.calls == 2, "A replay must not call the original transport"
            return Completion(
                '{"role":"analyst","stance":"neutral","rationale":"Captured evidence","citations":[]}',
                input_tokens=3,
                output_tokens=5,
            )

    run_id = "research-fixture-001"
    timestamp = datetime(2026, 1, 1, tzinfo=UTC)
    limits = Limits(1, 2, 5000, 5000, 5000, "fixture", 64, retry_attempts=1)

    def run(path: Path, source: Provider) -> tuple[str, int]:
        ledger = AuditLedger(path)
        meter = Meter(limits, lambda record: append_research_call(ledger, record), run_id=run_id)
        report = meter.call(source, "analyst", "Assess test evidence", (), timestamp)
        assert report is not None and report.rationale == "Captured evidence"
        assert meter.call(source, "analyst", "Assess test evidence", (), timestamp) == report
        return ledger.verify(), meter.spent

    original = SingleUseProvider()
    recorder = RecordingProvider(original, run_id=run_id)
    first = run(tmp_path / "recorded.db", recorder)
    tape = tmp_path / "responses.json"
    tape_hash = recorder.save(tape)
    with pytest.raises(FileExistsError):
        recorder.save(tape)
    with pytest.raises(ValueError, match="hash mismatch"):
        ReplayProvider(tape, expected_hash="0" * 64, run_id=run_id)
    with pytest.raises(ValueError, match="run ID mismatch"):
        ReplayProvider(tape, expected_hash=tape_hash, run_id="another-run")

    replay = ReplayProvider(tape, expected_hash=tape_hash, run_id=run_id)
    with pytest.raises(ValueError, match="unused attempts"):
        replay.assert_consumed()
    with pytest.raises(ValueError, match="request mismatch"):
        replay.complete("different prompt", 64)
    assert run(tmp_path / "replayed.db", replay) == first
    replay.assert_consumed()
    with pytest.raises(ValueError, match="exhausted"):
        replay.complete("extra prompt", 64)
    assert original.calls == 2
