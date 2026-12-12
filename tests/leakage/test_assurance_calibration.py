from datetime import UTC, datetime, timedelta

import pytest

from libs.common.pit import LookAheadError
from services.calibration.reliability import CalibrationSample, Signal, blend, fit_reliability


def test_blend_and_fit_enforce_availability() -> None:
    t = datetime(2026, 1, 1, tzinfo=UTC)
    later = t + timedelta(days=1)
    assert blend((Signal("quant", 0.7, t), Signal("research", 0.4, t)), t) == pytest.approx(0.6)
    sample = CalibrationSample(0.9, t, later, True)
    with pytest.raises(LookAheadError):
        fit_reliability((sample,), t)
    with pytest.raises(LookAheadError):
        blend((Signal("quant", 0.7, later),), t)
    model = fit_reliability((sample,), later)
    with pytest.raises(LookAheadError):
        model.estimate(0.9, t)
    estimate = model.estimate(0.9, later)
    assert estimate.observations == 1 and estimate.lower < 0.5 and estimate.upper == 1
    assert model.estimate(0.5, later).observations == 0
