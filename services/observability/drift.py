"""Operator-visible feature and calibration drift observations."""

from collections import Counter
from datetime import datetime
from math import log

from pydantic import Field, FiniteFloat, model_validator

from libs.common.pit import assert_point_in_time
from libs.contracts.models import Frozen, _Probability, _UtcTimestamp


class DriftSample(Frozen):
    feature: FiniteFloat
    prediction: _Probability
    outcome: bool
    decided_at: _UtcTimestamp
    settled_at: _UtcTimestamp

    @model_validator(mode="after")
    def check_settlement(self) -> "DriftSample":
        if self.settled_at <= self.decided_at:
            raise ValueError("Drift outcomes must settle after their decision")
        return self


class DriftReading(Frozen):
    population_stability_index: FiniteFloat
    brier_increase: FiniteFloat
    feature_alert: bool
    calibration_alert: bool
    reference_size: int = Field(gt=0)
    current_size: int = Field(gt=0)


class DriftWindows(Frozen):
    cutoff: _UtcTimestamp
    reference: tuple[DriftSample, ...]
    current: tuple[DriftSample, ...]


def compare_drift(
    reference: tuple[DriftSample, ...],
    current: tuple[DriftSample, ...],
    cutoff: datetime,
) -> DriftReading:
    if cutoff.utcoffset() is None or min(len(reference), len(current)) < 20:
        raise ValueError("Drift requires an aware cutoff and at least 20 observations per window")
    for sample in reference + current:
        assert_point_in_time(sample.settled_at, cutoff)
    if max(item.settled_at for item in reference) > min(item.decided_at for item in current):
        raise ValueError("Reference outcomes must be settled by the first current decision")
    distribution = sorted(sample.feature for sample in reference)
    edges = tuple(sorted({distribution[len(distribution) * index // 5] for index in range(1, 5)}))
    count = len(edges) + 1
    left = Counter(sum(sample.feature >= edge for edge in edges) for sample in reference)
    right = Counter(sum(sample.feature >= edge for edge in edges) for sample in current)
    psi = 0.0
    for index in range(count):
        origin = (left[index] + 0.5) / (len(reference) + count * 0.5)
        recent = (right[index] + 0.5) / (len(current) + count * 0.5)
        psi += (recent - origin) * log(recent / origin)
    left_brier = sum((x.prediction - x.outcome) ** 2 for x in reference) / len(reference)
    right_brier = sum((x.prediction - x.outcome) ** 2 for x in current) / len(current)
    return DriftReading(
        population_stability_index=psi,
        brier_increase=right_brier - left_brier,
        feature_alert=psi >= 0.25,
        calibration_alert=right_brier - left_brier >= 0.05,
        reference_size=len(reference),
        current_size=len(current),
    )
