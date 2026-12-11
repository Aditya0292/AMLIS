"""Regressions for evidence-linked debate handoffs, citations, and point-in-time checks."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from apps.cli.replay_ensemble import recorded_debate
from libs.common.pit import LookAheadError
from libs.contracts.models import AnalystReport, LLMCallRecord, ResearchEvidence
from services.llm_research.analysts import for_analyst
from services.llm_research.debate import (
    debate_evidence,
    decision_is_long,
    parse_debate_stance,
    trace_original_citations,
)
from services.llm_research.mock import MockProvider
from services.llm_research.provider import Completion, Limits, Meter


def test_equal_stance_with_different_rationales_and_citations_differs_downstream() -> None:
    decision = datetime(2026, 1, 5, 21, 0, tzinfo=UTC)
    first = AnalystReport(
        role="bull",
        stance="bull",
        rationale="Momentum breakout above 50-day average",
        citations=("close:2026-01-05",),
    )
    second = AnalystReport(
        role="bull",
        stance="bull",
        rationale="Positive macro surprise supports upside",
        citations=("calendar:2026-01-05",),
    )
    ev_first = debate_evidence((first,), decision)
    ev_second = debate_evidence((second,), decision)
    assert ev_first != ev_second
    assert ev_first[0].text != ev_second[0].text
    assert parse_debate_stance(ev_first[0].text) == "bull"
    assert "Momentum breakout" in ev_first[0].text
    assert "close:2026-01-05" in ev_first[0].text


def test_trace_original_citations_resolves_debate_chain() -> None:
    history = (
        AnalystReport(role="technical", stance="bull", rationale="Trend up", citations=("close:1",)),
        AnalystReport(
            role="bull",
            stance="bull",
            rationale="Supports trend",
            citations=("debate:0:technical",),
        ),
        AnalystReport(
            role="bear",
            stance="bear",
            rationale="Valuation stretched",
            citations=("fundamental:1",),
        ),
        AnalystReport(role="base", stance="bull", rationale="Balanced upside", citations=("close:1",)),
    )
    facilitator = AnalystReport(
        role="facilitator",
        stance="bull",
        rationale="Majority bull",
        citations=("debate:0:bull", "debate:2:base"),
    )
    assert trace_original_citations(facilitator, history) == ("close:1",)


def test_shock_anomaly_is_interpreted_and_facilitator_reads_json_debate() -> None:
    decision = datetime(2026, 1, 5, 21, 0, tzinfo=UTC)
    provider = MockProvider("mock-v1")
    shock_ev = ResearchEvidence(
        evidence_id="shock:2026-01-05",
        source="shock",
        knowable_at=decision,
        text="Market anomaly detected",
    )
    prompt = json.dumps(
        {
            "role": "shock",
            "instruction": "Assess shock.",
            "as_of": decision.isoformat(),
            "evidence": [shock_ev.model_dump(mode="json")],
        }
    )
    reply = json.loads(provider.complete(prompt, 256).text)
    assert reply["stance"] == "bear"
    assert reply["citations"] == ["shock:2026-01-05"]

    records: list[LLMCallRecord] = []
    meter = Meter(Limits(0, 0, 1000, 10000, 10000, "free", 256), records.append, run_id="debate-test")
    evidence = (
        ResearchEvidence(
            evidence_id="close:2026-01-05",
            source="technical",
            knowable_at=decision,
            text="signal=positive",
        ),
        shock_ev,
    )
    reports = recorded_debate(meter, provider, decision, evidence)
    assert len(reports) == 8
    assert reports[-1].role == "facilitator"
    assert reports[-1].stance == "bull"
    assert "close:2026-01-05" in trace_original_citations(reports[-1], reports)


def test_missing_analyst_unsupported_citation_and_future_evidence() -> None:
    decision = datetime(2026, 1, 5, 21, 0, tzinfo=UTC)
    records: list[LLMCallRecord] = []
    meter = Meter(Limits(0, 0, 1000, 10000, 10000, "free", 256), records.append, run_id="invalid-test")

    class BadCitationProvider:
        name = "test"
        model = "bad-cite"

        def complete(self, prompt: str, max_output: int) -> Completion:
            return Completion(
                json.dumps(
                    {
                        "role": "technical",
                        "stance": "bull",
                        "rationale": "Fabricated source",
                        "citations": ["invented:999"],
                    }
                ),
                10,
                10,
            )

    allowed = (
        ResearchEvidence(
            evidence_id="close:1",
            source="technical",
            knowable_at=decision,
            text="signal=positive",
        ),
    )
    assert meter.call(BadCitationProvider(), "technical", "Check", allowed, decision) is None
    assert records[-1].status == "invalid"
    assert not decision_is_long((), "debate")

    future = (
        ResearchEvidence(
            evidence_id="future:1",
            source="technical",
            knowable_at=decision + timedelta(minutes=1),
            text="signal=positive",
        ),
    )
    with pytest.raises(LookAheadError):
        for_analyst(future, "technical", decision)
