"""Precommitted single-asset buy-and-hold replay on synthetic closing marks."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from math import isfinite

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

    def close_at(ts: datetime) -> float:
        bars = as_of(symbol, ts)
        if not bars or bars[-1].timestamp != ts or bars[-1].symbol != symbol:
            raise ValueError("Missing endpoint close for the requested symbol")
        assert_point_in_time(bars[-1].knowable_at, ts)
        return bars[-1].close

    entry = close_at(start)
    exit_price = close_at(end)
    fee = fee_bps_per_side / 10000
    net_return = (exit_price / entry) * (1 - fee) / (1 + fee) - 1
    return BenchmarkResult(symbol, start, end, oos_start, fee_bps_per_side, net_return)
