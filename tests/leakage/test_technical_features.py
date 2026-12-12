from datetime import UTC, datetime, timedelta

import pytest

from libs.contracts import OHLCVBar
from services.feature_plane.technical import technical_features


def test_linear_prices_and_future_invariance() -> None:
    t = datetime(2026, 1, 1, tzinfo=UTC)
    bars = tuple(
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
        for i in range(51)
    )
    cutoff = bars[49].timestamp
    result = technical_features(bars, "SPY", cutoff)
    assert result == technical_features(bars[:-1], "SPY", cutoff)
    values = {f.name: f.value for f in result}
    assert values["sma_50"] == 124.5
    assert values["sma_20"] == 139.5
    assert values["rsi_14"] == 100
    assert values["macd_line"] == pytest.approx(7)
    assert values["macd_hist"] == pytest.approx(0)
    assert values["volatility_20"] > 0
