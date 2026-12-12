"""Allowlisted read-only evidence selection for analyst calls."""

from datetime import datetime

from pydantic import Field

from libs.common.pit import assert_point_in_time
from libs.contracts.models import AnalystReport, Frozen, ResearchEvidence

TECHNICAL_FUNDAMENTAL = ("technical", "fundamental")


class ToolTrace(Frozen):
    role: str
    tool: str = "read_point_in_time_evidence"
    observed: tuple[str, ...] = Field(max_length=16)
    cited: tuple[str, ...] = Field(max_length=16)


def for_analyst(
    evidence: tuple[ResearchEvidence, ...],
    role: str,
    decision: datetime,
) -> tuple[ResearchEvidence, ...]:
    selected = tuple(item for item in evidence if item.source == role)
    for item in selected:
        assert_point_in_time(item.knowable_at, decision)
    if len(selected) > 16:
        raise ValueError("Analyst evidence exceeds fixture limit")
    return selected


def trace(role: str, evidence: tuple[ResearchEvidence, ...], report: AnalystReport | None) -> ToolTrace:
    return ToolTrace(
        role=role,
        observed=tuple(item.evidence_id for item in evidence),
        cited=report.citations if report else (),
    )


EVENT_ANALYSTS = ("news", "calendar", "shock", "cross_asset")
ISSUER_ANALYSTS = ("sentiment", "company_news")
