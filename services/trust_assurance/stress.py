"""Deterministic stress scenarios applied to a stated directional view."""

from dataclasses import dataclass

from libs.contracts import Direction


@dataclass(frozen=True)
class Scenario:
    name: str
    adverse_probability_move: float
    required_edge: float


@dataclass(frozen=True)
class StressResult:
    scenario: str
    stressed_probability_up: float
    required_edge: float
    breaks_view: bool


SCENARIOS = (
    Scenario("wider_spread", 0.02, 0.04),
    Scenario("volatility_gap", 0.12, 0.02),
    Scenario("consensus_reversal", 0.18, 0.00),
)


def challenge(probability_up: float, direction: Direction) -> tuple[StressResult, ...]:
    if not 0 <= probability_up <= 1:
        raise ValueError("Stress input must be a probability")
    if direction == Direction.FLAT:
        return ()
    sign = 1 if direction == Direction.LONG else -1
    results = []
    for scenario in SCENARIOS:
        stressed = max(0.0, min(1.0, probability_up - sign * scenario.adverse_probability_move))
        results.append(
            StressResult(
                scenario.name,
                stressed,
                scenario.required_edge,
                sign * (stressed - 0.5) <= scenario.required_edge,
            )
        )
    return tuple(results)
