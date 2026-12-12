from datetime import UTC, datetime, timedelta

import pytest

from libs.common.pit import LookAheadError
from libs.contracts.models import ResearchEvidence
from services.llm_research.graph import compile_research
from services.llm_research.mock import MockProvider
from services.llm_research.provider import Completion, Limits, Meter


def test_mock_graph_tracks_attempt_and_actual_cost() -> None:
    records = []
    meter = Meter(Limits(2, 3, 5000, 5000, 5000, "fixture", 64), records.append, run_id="graph-test")
    t = datetime(2026, 1, 1, tzinfo=UTC)
    evidence = (
        ResearchEvidence(evidence_id="fixture", source="mock", knowable_at=t, text="signal=positive"),
    )
    run = compile_research(
        (("analyst", lambda _: meter.call(MockProvider(), "analyst", "review", evidence, t)),)
    )
    result = run({"history": ()})
    assert result["history"][0].stance == "bull"
    assert [r.status for r in records] == ["started", "valid"]
    assert records[1].cost_microusd == 2 * records[1].input_tokens + 3 * records[1].output_tokens
    with pytest.raises(LookAheadError):
        meter.call(
            MockProvider(),
            "analyst",
            "review",
            (evidence[0].model_copy(update={"knowable_at": t + timedelta(days=1)}),),
            t,
        )


@pytest.mark.parametrize(
    "limits",
    [
        Limits(1, 1, 0, 5000, 5000, "fixture", 64),
        Limits(1, 1, 5000, 0, 5000, "fixture", 64),
        Limits(1, 1, 5000, 5000, 0, "fixture", 64),
    ],
)
def test_budget_denial_precedes_provider(limits: Limits) -> None:
    class Never(MockProvider):
        def complete(self, prompt: str, max_output: int) -> Completion:
            raise AssertionError("Provider called after budget denial")

    records = []
    t = datetime(2026, 1, 1, tzinfo=UTC)
    assert (
        Meter(limits, records.append, run_id="graph-test").call(Never(), "analyst", "review", (), t) is None
    )
    assert records[0].status == "denied"


@pytest.mark.parametrize(
    ("text", "output", "status"),
    [
        ("bad JSON", 1, "invalid"),
        (
            '{"role":"analyst","stance":"bull","rationale":"unsupported","citations":["invented"]}',
            5,
            "invalid",
        ),
        ("{}", 100, "over_limit"),
    ],
)
def test_invalid_completion_abstains_and_is_charged(text: str, output: int, status: str) -> None:
    class Invalid(MockProvider):
        def complete(self, prompt: str, max_output: int) -> Completion:
            return Completion(text, 1, output)

    records = []
    t = datetime(2026, 1, 1, tzinfo=UTC)
    assert (
        Meter(Limits(2, 3, 5000, 5000, 5000, "fixture", 64), records.append, run_id="graph-test").call(
            Invalid(), "analyst", "review", (), t
        )
        is None
    )
    assert records[-1].status == status
    assert records[-1].cost_microusd == 2 + 3 * output


def test_transient_retry_is_metered_and_cache_is_scoped_to_model() -> None:
    class Once(MockProvider):
        remaining = 1

        def complete(self, prompt: str, max_output: int) -> Completion:
            if self.remaining:
                self.remaining -= 1
                raise OSError("transient")
            return super().complete(prompt, max_output)

    records = []
    meter = Meter(
        Limits(1, 1, 5000, 5000, 5000, "fixture", 64, retry_attempts=1), records.append, run_id="graph-test"
    )
    t = datetime(2026, 1, 1, tzinfo=UTC)
    provider = Once()
    report = meter.call(provider, "analyst", "review", (), t)
    assert report is not None
    assert [r.status for r in records] == ["started", "unavailable", "started", "valid"]
    assert records[0].call_id != records[2].call_id
    billed = meter.spent
    assert meter.call(provider, "analyst", "review", (), t) == report
    assert records[-1].status == "cached" and meter.spent == billed
    assert meter.call(MockProvider("new-version"), "analyst", "review", (), t) == report
    assert records[-1].status == "valid" and meter.spent > billed
