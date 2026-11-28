"""Fixed-length debate synthesis with deterministic consensus fallback."""

from collections.abc import Sequence
from datetime import datetime

from libs.contracts.models import AnalystReport, ResearchEvidence

DEBATE_ROLES = ("bull", "bear", "base", "facilitator")


def debate_evidence(reports: tuple[AnalystReport, ...], decision: datetime) -> tuple[ResearchEvidence, ...]:
    return tuple(
        ResearchEvidence(
            evidence_id=f"debate:{i}:{report.role}",
            source="debate",
            knowable_at=decision,
            text=f"stance={report.stance}",
        )
        for i, report in enumerate(reports)
    )


def decision_is_long(reports: Sequence[AnalystReport], arm: str) -> bool:
    if not reports:
        return False
    if arm == "debate":
        return reports[-1].role == "facilitator" and reports[-1].stance == "bull"
    # Missing/invalid reports act as abstentions and cannot create a majority.
    expected = {"single": 1, "vote": 3}[arm]
    return sum(report.stance == "bull" for report in reports) > expected // 2
