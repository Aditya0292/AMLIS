from dataclasses import dataclass
from math import isfinite, log, log1p


@dataclass(frozen=True)
class RewardTerms:
    fee_bps: float
    downside_weight: float
    differential_weight: float
    research_notional: float

    def __post_init__(self) -> None:
        values = (self.fee_bps, self.downside_weight, self.differential_weight, self.research_notional)
        if (
            not all(map(isfinite, values))
            or not 0 <= self.fee_bps < 10000
            or min(values[1:]) < 0
            or self.research_notional <= 0
        ):
            raise ValueError("Invalid reward settings")

    def net_log(self, was_long: bool, long: bool, entry: float, exit: float, final: bool) -> float:
        fee = self.fee_bps / 10000
        growth = (log(exit) - log(entry)) if long else 0.0
        if long and not was_long:
            growth -= log1p(fee)
        if (was_long and not long) or (long and final):
            growth += log1p(-fee)
        return growth

    def composite(self, growth: float, benchmark: float, microusd: int) -> float:
        return (
            growth
            + self.downside_weight * min(growth, 0.0)
            + self.differential_weight * (growth - benchmark)
            - microusd / (1_000_000 * self.research_notional)
        )
