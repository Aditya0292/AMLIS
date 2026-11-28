"""Deterministic authorization for the offline research workflow."""

from datetime import datetime

from libs.contracts import RiskDecision


def authorize_research(symbol: str, decision: datetime, *, enabled: bool) -> RiskDecision:
    if not enabled:
        reason = "Research kill switch is active"
    elif decision.utcoffset() is None:
        reason = "Decision timestamp requires a timezone"
    elif symbol != "SPY":
        reason = "Instrument outside approved Tier 2 fixture scope"
    else:
        reason = "Approved for offline research"
    return RiskDecision(
        prediction_ref="research",
        routing_ref="offline",
        approved=reason == "Approved for offline research",
        position_size=0,
        reason=reason,
        limits_checked=("kill_switch", "time", "instrument", "offline_only"),
    )
