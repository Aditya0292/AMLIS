"""Tests for advisory conference roles, OKF/memory prompt wiring, and bounded batching."""

import json
import time
from datetime import UTC, datetime

from apps.cli.replay_ensemble import recorded_debate
from libs.contracts import KnowledgeRef
from libs.contracts.models import AnalystReport, LLMCallRecord, ResearchEvidence
from services.llm_research.config import load_research_config
from services.llm_research.graph import compile_research_batched
from services.llm_research.mock import MockProvider
from services.llm_research.provider import Completion, Limits, Meter


def test_research_config_includes_advisory_and_trader_roles() -> None:
    config = load_research_config()
    expected = {
        "technical",
        "fundamental",
        "news",
        "calendar",
        "shock",
        "cross_asset",
        "sentiment",
        "company_news",
        "bull",
        "bear",
        "base",
        "facilitator",
        "risky",
        "neutral",
        "safe",
        "trader",
    }
    assert expected <= set(config.prompts)


def test_extended_conference_wires_reflection_and_okf_into_prompts() -> None:
    decision = datetime(2026, 1, 5, 21, 0, tzinfo=UTC)
    seen_prompts: list[dict[str, object]] = []

    class CapturingMock(MockProvider):
        def complete(self, prompt: str, max_output: int) -> Completion:
            seen_prompts.append(json.loads(prompt))
            return super().complete(prompt, max_output)

    records: list[LLMCallRecord] = []
    meter = Meter(Limits(0, 0, 1000, 50000, 50000, "free", 256), records.append, run_id="conf-v1")
    evidence = (
        ResearchEvidence(
            evidence_id="close:1",
            source="technical",
            knowable_at=decision,
            text="signal=positive",
        ),
        ResearchEvidence(
            evidence_id="fund:1",
            source="fundamental",
            knowable_at=decision,
            text="signal=positive",
        ),
    )
    okf = (
        (
            KnowledgeRef(bundle_id="spy-rules", type="guide", version="1.0", path="spy.md"),
            "Always verify trend with risk limits.",
        ),
    )
    reports = recorded_debate(
        meter,
        CapturingMock(),
        decision,
        evidence,
        include_advisory=True,
        reflection_summary="Resolved prior misses short=0/2, medium=1/4, long=0/0",
        knowledge=okf,
    )
    assert [r.role for r in reports] == [
        "technical",
        "fundamental",
        "calendar",
        "shock",
        "bull",
        "bear",
        "base",
        "facilitator",
        "risky",
        "neutral",
        "safe",
        "trader",
    ]
    assert all("Memory: Resolved prior misses" in str(p["instruction"]) for p in seen_prompts)
    assert all("[spy-rules@1.0] Always verify trend" in str(p["instruction"]) for p in seen_prompts)


def test_compile_research_batched_preserves_deterministic_role_order() -> None:
    def delayed(role: str, delay: float) -> AnalystReport:
        time.sleep(delay)
        return AnalystReport(role=role, stance="neutral", rationale=f"{role} done", citations=())

    run = compile_research_batched(
        (
            (
                ("technical", lambda _: delayed("technical", 0.04)),
                ("fundamental", lambda _: delayed("fundamental", 0.01)),
                ("calendar", lambda _: delayed("calendar", 0.02)),
                ("shock", lambda _: None),
            ),
            (
                (
                    "facilitator",
                    lambda hist: AnalystReport(
                        role="facilitator",
                        stance="neutral",
                        rationale=f"saw {len(hist)}",
                        citations=(),
                    ),
                ),
            ),
        ),
        max_workers=2,
    )
    result = run({"history": ()})
    assert [r.role for r in result["history"]] == ["technical", "fundamental", "calendar", "facilitator"]
    assert result["history"][-1].rationale == "saw 3"
