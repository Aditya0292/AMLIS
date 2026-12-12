import pytest

from libs.contracts import Direction
from services.calibration.advisory import classify
from services.calibration.reliability import Estimate


@pytest.mark.parametrize(
    ("grounded", "integrity", "spread", "count", "lower", "upper", "expected"),
    [
        (True, True, 0.01, 100, 0.62, 0.79, None),
        (False, True, 0.01, 100, 0.62, 0.79, "ungrounded"),
        (True, False, 0.01, 100, 0.62, 0.79, "integrity"),
        (True, True, 0.40, 100, 0.62, 0.79, "model_disagreement"),
        (True, True, 0.01, 1, 0.62, 0.79, "insufficient_samples"),
        (True, True, 0.01, 100, 0.58, 0.96, "interval_too_wide"),
        (True, True, 0.01, 100, 0.51, 0.75, "interval_crosses_edge"),
    ],
)
def test_advisory_neutralizes_each_failed_condition(
    grounded: bool,
    integrity: bool,
    spread: float,
    count: int,
    lower: float,
    upper: float,
    expected: str | None,
) -> None:
    result = classify(
        Estimate(0.71, lower, upper, count), grounded=grounded, integrity_ok=integrity, disagreement=spread
    )
    assert result.abstain == (expected is not None)
    assert result.direction == (Direction.FLAT if expected else Direction.LONG)
    if expected:
        assert expected in result.reasons
