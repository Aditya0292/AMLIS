from datetime import UTC, datetime

from libs.contracts.models import ResearchEvidence
from services.llm_research.analysts import for_analyst


def test_event_paths_use_distinct_evidence() -> None:
    t = datetime(2026, 1, 1, tzinfo=UTC)
    evidence = tuple(
        ResearchEvidence(evidence_id=role, source=role, knowable_at=t, text=role)
        for role in ("calendar", "shock", "news", "cross_asset")
    )
    for item in evidence:
        assert for_analyst(evidence, item.source, t) == (item,)


def test_sentiment_and_issuer_news_emit_structured_neutral_reports_without_data() -> None:
    from services.llm_research.analysts import ISSUER_ANALYSTS
    from services.llm_research.config import load_research_config
    from services.llm_research.mock import MockProvider
    from services.llm_research.provider import Meter

    config = load_research_config()
    meter = Meter(config.limits, lambda _: None, run_id="analyst-leakage-test")
    decision = datetime(2026, 1, 1, tzinfo=UTC)
    for role in ISSUER_ANALYSTS:
        report = meter.call(MockProvider(), role, config.prompts[role], (), decision)
        assert report is not None
        assert report.role == role and report.stance == "neutral" and report.citations == ()
