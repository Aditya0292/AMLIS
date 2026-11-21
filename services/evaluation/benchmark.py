"""Precommitted single-asset buy-and-hold replay on synthetic closing marks."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from math import isfinite, sqrt
from statistics import fmean, stdev

from libs.common.pit import assert_point_in_time
from libs.contracts import OHLCVBar


@dataclass(frozen=True)
class BenchmarkResult:
    symbol: str
    start: datetime
    end: datetime
    oos_start: datetime
    fee_bps_per_side: float
    net_return: float


def _close_at(as_of: Callable[[str, datetime], tuple[OHLCVBar, ...]], symbol: str, ts: datetime) -> float:
    bars = as_of(symbol, ts)
    if not bars or bars[-1].timestamp != ts or bars[-1].symbol != symbol:
        raise ValueError("Missing endpoint close for the requested symbol")
    assert_point_in_time(bars[-1].knowable_at, ts)
    return bars[-1].close


def buy_and_hold(
    as_of: Callable[[str, datetime], tuple[OHLCVBar, ...]],
    symbol: str,
    start: datetime,
    end: datetime,
    oos_start: datetime,
    fee_bps_per_side: float,
) -> BenchmarkResult:
    """Fractional units, entry and exit at preset closes, proportional fees and zero slippage."""
    if any(ts.utcoffset() is None for ts in (start, end, oos_start)):
        raise ValueError("Replay timestamps require timezones")
    if not oos_start <= start < end:
        raise ValueError("Expected an increasing window inside the out-of-sample period")
    if not isfinite(fee_bps_per_side) or not 0 <= fee_bps_per_side < 10000:
        raise ValueError("Invalid per-side fee")

    entry = _close_at(as_of, symbol, start)
    exit_price = _close_at(as_of, symbol, end)
    fee = fee_bps_per_side / 10000
    net_return = (exit_price / entry) * (1 - fee) / (1 + fee) - 1
    return BenchmarkResult(symbol, start, end, oos_start, fee_bps_per_side, net_return)


@dataclass(frozen=True)
class RollingWindow:
    benchmark: BenchmarkResult
    periods_per_year: int
    sharpe: float | None
    sortino: float | None
    max_drawdown: float


def rolling_buy_and_hold(
    as_of: Callable[[str, datetime], tuple[OHLCVBar, ...]],
    symbol: str,
    marks: tuple[datetime, ...],
    window_periods: int,
    periods_per_year: int,
    oos_start: datetime,
    fee_bps_per_side: float,
) -> tuple[RollingWindow, ...]:
    """One independent investment per window. Ratios assume zero risk-free rate and target."""
    if not 1 <= window_periods < len(marks) or periods_per_year <= 0:
        raise ValueError("Invalid window length or annualization")
    if any(t.utcoffset() is None for t in (*marks, oos_start)) or marks[0] < oos_start:
        raise ValueError("Marks must be timezone-aware and out of sample")
    if any(a >= b for a, b in zip(marks[:-1], marks[1:], strict=True)):
        raise ValueError("Marks must be strictly increasing")
    if not isfinite(fee_bps_per_side) or not 0 <= fee_bps_per_side < 10000:
        raise ValueError("Invalid per-side fee")
    prices = [_close_at(as_of, symbol, t) for t in marks]
    fee = fee_bps_per_side / 10000
    reports = []
    for i in range(len(prices) - window_periods):
        window = prices[i : i + window_periods + 1]
        wealth = [p / window[0] / (1 + fee) for p in window]
        wealth[-1] *= 1 - fee
        peak = 1.0
        drawdown = 0.0
        for mark in wealth:
            peak = max(peak, mark)
            drawdown = max(drawdown, 1 - mark / peak)
        wealth[0] = 1.0
        returns = [b / a - 1 for a, b in zip(wealth[:-1], wealth[1:], strict=True)]
        mean = fmean(returns)
        sigma = stdev(returns) if len(returns) > 1 else 0.0
        downside = sqrt(fmean(min(r, 0.0) ** 2 for r in returns))
        benchmark = BenchmarkResult(
            symbol, marks[i], marks[i + window_periods], oos_start, fee_bps_per_side, wealth[-1] - 1
        )
        reports.append(
            RollingWindow(
                benchmark,
                periods_per_year,
                sqrt(periods_per_year) * mean / sigma if sigma else None,
                sqrt(periods_per_year) * mean / downside if downside else None,
                drawdown,
            )
        )
    return tuple(reports)
