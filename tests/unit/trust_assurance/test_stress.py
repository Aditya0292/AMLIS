import pytest

from libs.contracts import Direction
from services.trust_assurance.stress import challenge


def test_stress_records_scenario_that_breaks_each_direction() -> None:
    bullish = challenge(0.62, Direction.LONG)
    bearish = challenge(0.38, Direction.SHORT)
    assert [r.scenario for r in bullish if r.breaks_view] == ["volatility_gap", "consensus_reversal"]
    assert [r.breaks_view for r in bullish] == [r.breaks_view for r in bearish]
    assert bullish[-1].stressed_probability_up == pytest.approx(0.44)
    assert not any(r.breaks_view for r in challenge(0.90, Direction.LONG))
    assert challenge(0.5, Direction.FLAT) == ()
