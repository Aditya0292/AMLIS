"""Rationales composed from controlled codes and verified numeric fields."""

from libs.contracts import Direction
from services.trust_assurance.escalation import Escalation

_REASON_LABELS = {
    "ungrounded": "evidence failed verification",
    "integrity": "integrity gate flagged the input",
    "model_disagreement": "model forecasts disagree",
    "insufficient_samples": "calibration bin lacks observations",
    "interval_too_wide": "calibration interval is too wide",
    "interval_crosses_edge": "calibration interval crosses the directional edge",
    "wider_spread": "wider spread",
    "volatility_gap": "volatility gap",
    "consensus_reversal": "consensus reversal",
    "order_direction_or_size": "direction or size conflicts with the proposed order",
}


def rationale(
    direction: Direction, lower: float, upper: float, reasons: tuple[str, ...], escalation: Escalation
) -> str:
    if not 0 <= lower <= upper <= 1:
        raise ValueError("Invalid rationale interval")
    details = tuple(
        dict.fromkeys(
            _REASON_LABELS.get(code, "unspecified advisory finding")
            for code in (*reasons, *escalation.triggers)
        )
    )
    explanation = ", ".join(details) if details else "verified evidence and directional interval"
    label = "Abstain" if direction == Direction.FLAT else direction.value.capitalize()
    return f"{label} | interval {lower:.3f} to {upper:.3f} | {escalation.level} | {explanation}"
