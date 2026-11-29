"""Conservative decision rules for a calibrated empirical estimate."""

from dataclasses import dataclass

from libs.contracts import Direction
from services.calibration.reliability import Estimate


@dataclass(frozen=True)
class Advisory:
    direction: Direction
    estimate: Estimate
    reasons: tuple[str, ...]

    @property
    def abstain(self) -> bool:
        return self.direction == Direction.FLAT


def classify(estimate: Estimate, *, grounded: bool, integrity_ok: bool, disagreement: float) -> Advisory:
    if not 0 <= estimate.lower <= estimate.probability <= estimate.upper <= 1 or not 0 <= disagreement <= 1:
        raise ValueError("Invalid calibrated estimate or disagreement")
    reasons = tuple(
        reason
        for reason, blocks in (
            ("ungrounded", not grounded),
            ("integrity", not integrity_ok),
            ("model_disagreement", disagreement > 0.30),
            ("insufficient_samples", estimate.observations < 24),
            ("interval_too_wide", estimate.upper - estimate.lower > 0.35),
            ("interval_crosses_edge", estimate.lower <= 0.52 and estimate.upper >= 0.48),
        )
        if blocks
    )
    direction = Direction.FLAT if reasons else (Direction.LONG if estimate.lower > 0.52 else Direction.SHORT)
    return Advisory(direction, estimate, reasons)
