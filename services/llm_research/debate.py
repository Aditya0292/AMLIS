"""Fixed-length debate synthesis with deterministic consensus fallback."""

import json
from collections.abc import Sequence
from datetime import datetime

from libs.contracts import KnowledgeRef
from libs.contracts.models import AnalystReport, ResearchEvidence

DEBATE_ROLES = ("bull", "bear", "base", "facilitator")
ADVISORY_ROLES = ("risky", "neutral", "safe", "trader")
_MAX_EVIDENCE_TEXT = 2048


def build_role_prompt(
    instruction: str,
    *,
    reflection: str = "",
    knowledge: Sequence[tuple[KnowledgeRef, str]] = (),
) -> str:
    """Assemble role prompt from approved instruction, PIT reflection, and OKF bundles."""
    sections = [instruction.strip()]
    if reflection.strip():
        sections.append(f"Memory: {reflection.strip()}")
    if knowledge:
        refs = "; ".join(f"[{ref.bundle_id}@{ref.version}] {text.strip()}" for ref, text in knowledge)
        sections.append(f"Knowledge: {refs}")
    return "\n".join(sections)


def _serialize_report(report: AnalystReport) -> str:
    payload = {
        "citations": list(report.citations),
        "rationale": report.rationale,
        "role": report.role,
        "stance": report.stance,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    if len(encoded) <= _MAX_EVIDENCE_TEXT:
        return encoded
    excess = len(encoded) - _MAX_EVIDENCE_TEXT + 3
    payload["rationale"] = report.rationale[: max(0, len(report.rationale) - excess)] + "..."
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def parse_debate_stance(text: str) -> str | None:
    """Extract the stance from either JSON or legacy key=value debate evidence."""
    if text.startswith("stance="):
        stance = text.partition("=")[2]
        return stance if stance in ("bull", "bear", "neutral") else None
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    if isinstance(payload, dict):
        value = payload.get("stance")
        if isinstance(value, str) and value in ("bull", "bear", "neutral"):
            return value
    return None


def debate_evidence(reports: tuple[AnalystReport, ...], decision: datetime) -> tuple[ResearchEvidence, ...]:
    """Convert prior reports into point-in-time debate evidence preserving rationale and citations."""
    return tuple(
        ResearchEvidence(
            evidence_id=f"debate:{i}:{report.role}",
            source="debate",
            knowable_at=decision,
            text=_serialize_report(report),
        )
        for i, report in enumerate(reports)
    )


def trace_original_citations(
    target: AnalystReport,
    history: Sequence[AnalystReport],
) -> tuple[str, ...]:
    """Resolve debate citation IDs (debate:i:role) back to underlying non-debate evidence IDs."""
    by_id = {f"debate:{i}:{report.role}": report for i, report in enumerate(history)}
    by_role = {report.role: report for report in history}
    resolved: list[str] = []
    seen: set[str] = set()
    stack = list(target.citations)
    while stack:
        citation = stack.pop(0)
        if citation in seen:
            continue
        seen.add(citation)
        linked = by_id.get(citation)
        if linked is None and citation.startswith("debate:"):
            linked = by_role.get(citation.rsplit(":", 1)[-1])
        if linked is not None:
            stack.extend(linked.citations)
        else:
            resolved.append(citation)
    return tuple(resolved)


def decision_is_long(reports: Sequence[AnalystReport], arm: str) -> bool:
    if not reports:
        return False
    if arm == "debate":
        return reports[-1].role == "facilitator" and reports[-1].stance == "bull"
    # Missing/invalid reports act as abstentions and cannot create a majority.
    expected = {"single": 1, "vote": 3}[arm]
    return sum(report.stance == "bull" for report in reports) > expected // 2
