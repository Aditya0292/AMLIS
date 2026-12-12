"""Controls for future-data leakage. Apply the same feature to a full and an as-of history."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from statistics import fmean, pstdev

import pytest

from libs.contracts import OHLCVBar
from services.feature_plane.technical import technical_features


def assert_prefix_invariant(
    feature: Callable[[tuple[float, ...], int], float], observations: tuple[float, ...], decision: int
) -> None:
    prefix = observations[: decision + 1]
    expected = feature(prefix, decision)
    assert feature(observations, decision) == expected, "future observations changed the output"
    poisoned = prefix + tuple(1_000_000.0 + i for i in range(len(observations) - len(prefix)))
    assert feature(poisoned, decision) == expected, "future observations changed the output"


@pytest.mark.parametrize(
    "feature",
    [
        lambda x, i: x[min(i + 1, len(x) - 1)],
        lambda x, i: fmean(x[i - 1 : i + 2]),
        lambda x, i: (x[i] - fmean(x)) / pstdev(x),
        lambda x, i: x[i] / max(x),
        lambda x, i: x[-1] / x[i] - 1,
    ],
)
def test_detector_exposes_planted_features(feature: Callable[[tuple[float, ...], int], float]) -> None:
    with pytest.raises(AssertionError, match="future observations"):
        assert_prefix_invariant(feature, (1.0, 2.0, 4.0, 8.0, 16.0), 2)


def test_detector_accepts_trailing_window() -> None:
    assert_prefix_invariant(lambda x, i: fmean(x[i - 1 : i + 1]), (1.0, 2.0, 4.0, 8.0, 16.0), 2)


def test_technical_outputs_ignore_poisoned_unpublished_same_bar_close() -> None:
    t = datetime(2026, 1, 1, tzinfo=UTC)
    history = tuple(
        OHLCVBar(
            symbol="SPY",
            timestamp=t + timedelta(days=i),
            knowable_at=t + timedelta(days=i),
            open=100 + i,
            low=100 + i,
            high=100 + i,
            close=100 + i,
            volume=1,
        )
        for i in range(55)
    )
    decision = history[-1].timestamp
    poisoned = history[-1].model_copy(
        update={"close": 9999.0, "high": 9999.0, "knowable_at": decision + timedelta(seconds=1)}
    )
    assert technical_features(history[:-1] + (poisoned,), "SPY", decision) == technical_features(
        history[:-1], "SPY", decision
    )
