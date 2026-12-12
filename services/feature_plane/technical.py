"""Technical indicators on point-in-time, daily closing bars."""

from datetime import datetime
from math import log, sqrt
from statistics import fmean, stdev

from libs.config import get_feature_schema
from libs.contracts import FeatureValue, OHLCVBar


def _ema(values: list[float], period: int) -> list[float]:
    if len(values) < period:
        return []
    result = [fmean(values[:period])]
    weight = 2 / (period + 1)
    for value in values[period:]:
        result.append(result[-1] + weight * (value - result[-1]))
    return result


def technical_features(bars: tuple[OHLCVBar, ...], symbol: str, as_of: datetime) -> tuple[FeatureValue, ...]:
    if as_of.utcoffset() is None:
        raise ValueError("Decision timestamp requires a timezone")
    history = sorted(
        (b for b in bars if b.symbol == symbol and b.knowable_at <= as_of), key=lambda b: b.timestamp
    )
    if len({b.timestamp for b in history}) != len(history):
        raise ValueError("Supply one as-of vintage per close")
    prices = [b.close for b in history]
    schema = get_feature_schema()
    values: dict[str, float] = {}

    def period(name: str) -> int:
        return schema.get_feature(name).lookback_periods

    for name in ("sma_20", "sma_50"):
        n = period(name)
        if len(prices) >= n:
            values[name] = fmean(prices[-n:])
    n = period("rsi_14")
    changes = [b - a for a, b in zip(prices[:-1], prices[1:], strict=True)]
    if len(changes) >= n:
        gain = fmean(max(x, 0) for x in changes[:n])
        loss = fmean(max(-x, 0) for x in changes[:n])
        for x in changes[n:]:
            gain = ((n - 1) * gain + max(x, 0)) / n
            loss = ((n - 1) * loss + max(-x, 0)) / n
        values["rsi_14"] = 100 * gain / (gain + loss) if gain + loss else 50
    n = period("volatility_20")
    if len(prices) > n:
        values["volatility_20"] = sqrt(252) * stdev(
            log(b) - log(a) for a, b in zip(prices[-n - 1 : -1], prices[-n:], strict=True)
        )
    slow = _ema(prices, period("macd_line"))
    if slow:
        fast = _ema(prices, 12)
        line = [a - b for a, b in zip(fast[-len(slow) :], slow, strict=True)]
        values["macd_line"] = line[-1]
        signal = _ema(line, period("macd_signal"))
        if signal:
            values["macd_signal"] = signal[-1]
            values["macd_hist"] = line[-1] - signal[-1]
    return tuple(FeatureValue(symbol=symbol, name=k, value=v, knowable_at=as_of) for k, v in values.items())
