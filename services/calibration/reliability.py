"""Frozen point-in-time reliability bins with Wilson intervals."""

from dataclasses import dataclass
from datetime import datetime
from math import sqrt
from typing import Literal

from libs.common.pit import assert_point_in_time

Source = Literal["quant", "research", "market"]
_WEIGHTS: dict[Source, float] = {"quant": 0.6, "research": 0.3, "market": 0.1}
_BINS = 5


@dataclass(frozen=True)
class Signal:
    source: Source
    probability_up: float
    knowable_at: datetime


def blend(signals: tuple[Signal, ...], decision: datetime) -> float:
    if decision.utcoffset() is None:
        raise ValueError("Blending requires an aware cutoff")
    seen = set()
    numerator = weight = 0.0
    for signal in signals:
        if signal.source not in _WEIGHTS or signal.source in seen:
            raise ValueError("Invalid or duplicate forecast source")
        if signal.knowable_at.utcoffset() is None or not 0 <= signal.probability_up <= 1:
            raise ValueError("Invalid probability or availability")
        assert_point_in_time(signal.knowable_at, decision)
        seen.add(signal.source)
        weight += _WEIGHTS[signal.source]
        numerator += _WEIGHTS[signal.source] * signal.probability_up
    if "quant" not in seen:
        raise ValueError("The quant forecast is required")
    return max(0.0, min(1.0, numerator / weight))


@dataclass(frozen=True)
class CalibrationSample:
    score: float
    decision: datetime
    resolved_at: datetime
    up: bool


@dataclass(frozen=True)
class Estimate:
    probability: float
    lower: float
    upper: float
    observations: int


def _index(score: float) -> int:
    if not 0 <= score <= 1:
        raise ValueError("Calibration score outside [0, 1]")
    return min(_BINS - 1, int(score * _BINS))


@dataclass(frozen=True)
class Reliability:
    counts: tuple[tuple[int, int], ...]
    trained_through: datetime

    def estimate(self, score: float, decision: datetime) -> Estimate:
        if decision.utcoffset() is None:
            raise ValueError("Calibration requires an aware cutoff")
        assert_point_in_time(self.trained_through, decision)
        successes, n = self.counts[_index(score)]
        if not n:
            return Estimate(score, 0.0, 1.0, 0)
        point = successes / n
        z = 1.959963984540054
        denominator = 1 + z * z / n
        center = (point + z * z / (2 * n)) / denominator
        radius = z * sqrt(point * (1 - point) / n + z * z / (4 * n * n)) / denominator
        return Estimate(
            point, min(point, max(0.0, center - radius)), max(point, min(1.0, center + radius)), n
        )


def fit_reliability(samples: tuple[CalibrationSample, ...], cutoff: datetime) -> Reliability:
    if cutoff.utcoffset() is None:
        raise ValueError("Calibration requires an aware cutoff")
    buckets = [[0, 0] for _ in range(_BINS)]
    previous = None
    for sample in samples:
        if (
            sample.decision.utcoffset() is None
            or sample.resolved_at.utcoffset() is None
            or sample.decision >= sample.resolved_at
            or (previous is not None and previous >= sample.decision)
        ):
            raise ValueError("Expected unique chronological decisions with later outcomes")
        assert_point_in_time(sample.resolved_at, cutoff)
        previous = sample.decision
        bucket = buckets[_index(sample.score)]
        bucket[0] += int(sample.up)
        bucket[1] += 1
    return Reliability(tuple((yes, n) for yes, n in buckets), cutoff)
