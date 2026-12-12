"""A rank-one linear autoencoder for locally normalized return windows."""

from dataclasses import dataclass
from datetime import datetime
from math import sqrt
from statistics import fmean, pstdev

from libs.config import get_regime_config
from services.regime.hmm import ReturnObservation, visible

_WIDTH = 5


def _window(values: tuple[float, ...], end: int, lookback: int) -> tuple[float, ...]:
    start = end - _WIDTH
    scale = max(pstdev(values[start - lookback : start]), 1e-5)
    return tuple(value / scale for value in values[start:end])


def _dot(x: tuple[float, ...], y: tuple[float, ...]) -> float:
    return sum(a * b for a, b in zip(x, y, strict=True))


@dataclass(frozen=True)
class ShockScore:
    flagged: bool
    magnitude: float


@dataclass(frozen=True)
class ShockAutoencoder:
    trained_through: datetime
    lookback: int
    center: tuple[float, ...]
    encoder: tuple[float, ...]
    threshold: float

    def score(self, history: tuple[ReturnObservation, ...], cutoff: datetime) -> ShockScore:
        rows = visible(history, cutoff)
        if cutoff < self.trained_through:
            raise ValueError("Shock model postdates the decision")
        if len(rows) < self.lookback + _WIDTH:
            raise ValueError("Insufficient shock history")
        vector = _window(tuple(row.value for row in rows), len(rows), self.lookback)
        error = _residual(vector, self.center, self.encoder)
        return ShockScore(error > self.threshold, error)


def _residual(row: tuple[float, ...], center: tuple[float, ...], encoder: tuple[float, ...]) -> float:
    x = tuple(a - b for a, b in zip(row, center, strict=True))
    projection = _dot(x, encoder)
    return fmean((value - projection * weight) ** 2 for value, weight in zip(x, encoder, strict=True))


def fit_shocks(history: tuple[ReturnObservation, ...], cutoff: datetime) -> ShockAutoencoder:
    rows = visible(history, cutoff)
    config = get_regime_config().shock_detector
    lookback = max(10, config.lookback_window)
    values = tuple(row.value for row in rows)
    windows = [_window(values, end, lookback) for end in range(lookback + _WIDTH, len(rows) + 1)]
    if len(windows) < 20:
        raise ValueError("Insufficient observations to fit shock detector")
    center = tuple(fmean(column) for column in zip(*windows, strict=True))
    centered = [tuple(a - b for a, b in zip(row, center, strict=True)) for row in windows]
    columns = list(zip(*centered, strict=True))
    covariance = tuple(tuple(_dot(a, b) for b in columns) for a in columns)
    encoder = tuple(
        1.0 if i == max(range(_WIDTH), key=lambda k: covariance[k][k]) else 0.0 for i in range(_WIDTH)
    )
    for _ in range(32):
        vector = tuple(_dot(line, encoder) for line in covariance)
        norm = sqrt(_dot(vector, vector))
        if norm <= 1e-12:
            break
        encoder = tuple(value / norm for value in vector)
    errors = [_residual(row, center, encoder) for row in windows]
    threshold = max(
        config.min_reconstruction_error, fmean(errors) + config.anomaly_threshold_std * pstdev(errors)
    )
    return ShockAutoencoder(cutoff, lookback, center, encoder, threshold)
