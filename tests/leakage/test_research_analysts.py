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
