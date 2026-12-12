"""Long/cash ledger shared by Tier 1 baselines and model signals."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Performance:
    net_return: float
    max_drawdown: float
    exposure: float


def score_positions(prices: Sequence[float], positions: Sequence[bool], fee_bps: float) -> Performance:
    if len(prices) != len(positions) + 1 or not positions:
        raise ValueError("Expected one more execution mark than holding intervals")
    if not all(isfinite(p) and p > 0 for p in prices) or not 0 <= fee_bps < 10000:
        raise ValueError("Invalid prices or fee")
    fee = fee_bps / 10000
    wealth = peak = 1.0
    drawdown = 0.0
    held = False
    for i, long in enumerate(positions):
        if held != long:
            wealth = wealth / (1 + fee) if long else wealth * (1 - fee)
        drawdown = max(drawdown, 1 - wealth / peak)
        if long:
            wealth *= prices[i + 1] / prices[i]
        peak = max(peak, wealth)
        drawdown = max(drawdown, 1 - wealth / peak)
        held = long
    if held:
        wealth *= 1 - fee
        drawdown = max(drawdown, 1 - wealth / peak)
    return Performance(wealth - 1, drawdown, sum(positions) / len(positions))
