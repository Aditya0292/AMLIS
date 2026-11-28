"""Three volatility regimes estimated on a dated training prefix."""

from dataclasses import dataclass
from datetime import datetime
from itertools import pairwise
from math import exp, isfinite, log, sqrt
from statistics import fmean
from typing import Literal

from libs.contracts import RegimeState

Weights = tuple[float, float, float]
_TRANSITIONS = ((0.94, 0.055, 0.005), (0.03, 0.94, 0.03), (0.005, 0.055, 0.94))


@dataclass(frozen=True)
class ReturnObservation:
    knowable_at: datetime
    value: float


def visible(
    history: tuple[ReturnObservation, ...],
    cutoff: datetime,
) -> tuple[ReturnObservation, ...]:
    if cutoff.utcoffset() is None or any(row.knowable_at.utcoffset() is None for row in history):
        raise ValueError("Regime availability requires timezone-aware timestamps")
    result = tuple(row for row in history if row.knowable_at <= cutoff)
    if any(not isfinite(row.value) or abs(row.value) > 10 for row in result):
        raise ValueError("Expected finite log returns within the supported range")
    if any(left.knowable_at >= right.knowable_at for left, right in pairwise(result)):
        raise ValueError("Expected unique, increasing observation times")
    return result


@dataclass(frozen=True)
class VolatilityHMM:
    trained_through: datetime
    sigma: Weights
    status: Literal["fitted", "conservative"]
    probabilities: Weights

    def filter(self, history: tuple[ReturnObservation, ...], cutoff: datetime) -> Weights:
        rows = visible(history, cutoff)
        if cutoff < self.trained_through:
            raise ValueError("Model postdates the decision")
        if self.status == "conservative":
            return (0.0, 0.0, 1.0)
        weights = self.probabilities
        for row in rows:
            if row.knowable_at > self.trained_through:
                weights = _step(weights, row.value, self.sigma)
        return weights

    def predict(self, history: tuple[ReturnObservation, ...], cutoff: datetime) -> RegimeState:
        return RegimeState(
            timestamp=cutoff, regime_probs=self.filter(history, cutoff), shock_flag=False, shock_magnitude=0.0
        )


def _step(weights: Weights, value: float, sigma: Weights) -> Weights:
    prior = [sum(weights[i] * _TRANSITIONS[i][j] for i in range(3)) for j in range(3)]
    scores = [log(p) - log(s) - 0.5 * (value / s) ** 2 for p, s in zip(prior, sigma, strict=True)]
    peak = max(scores)
    a, b, c = (exp(score - peak) for score in scores)
    total = a + b + c
    return a / total, b / total, c / total


def fit_regime(history: tuple[ReturnObservation, ...], cutoff: datetime) -> VolatilityHMM:
    rows = visible(history, cutoff)
    magnitudes = sorted(abs(row.value) for row in rows)
    if len(magnitudes) < 30 or max(magnitudes) - min(magnitudes) < 1e-8:
        return VolatilityHMM(cutoff, (0.0, 0.0, 0.0), "conservative", (0.0, 0.0, 1.0))
    # Use ordered, robust magnitude bands to estimate zero-mean Gaussian emissions.
    lower, upper = len(magnitudes) // 3, 2 * len(magnitudes) // 3
    raw = [
        sqrt(fmean(value * value for value in band))
        for band in (magnitudes[:lower], magnitudes[lower:upper], magnitudes[upper:])
    ]
    low = max(raw[0], 1e-5)
    mid = max(raw[1], low * 1.25)
    sigma = (low, mid, max(raw[2], mid * 1.25))
    weights: Weights = (1 / 3, 1 / 3, 1 / 3)
    for row in rows:
        weights = _step(weights, row.value, sigma)
    return VolatilityHMM(cutoff, sigma, "fitted", weights)
