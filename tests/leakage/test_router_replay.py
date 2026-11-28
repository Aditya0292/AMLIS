from datetime import UTC, datetime, timedelta

import pytest

from libs.contracts import CoordinationMode
from services.risk_gate.research import research_mode_bounds
from services.rl_controller.replay import ArmOutcome, Replay, ReplayFrame
from services.rl_controller.reward import RewardTerms


def test_replay_blocks_modes_and_outcomes_outside_scope() -> None:
    t = datetime(2025, 7, 1, tzinfo=UTC)
    allowed = research_mode_bounds()
    outcomes = tuple(ArmOutcome(mode=mode, long=True, microusd=20) for mode in allowed)
    frame = ReplayFrame(
        decision=t,
        maturity=t + timedelta(days=2),
        regime=0,
        shock_onset=False,
        approved=False,
        entry=100,
        exit=110,
        outcomes=outcomes,
    )
    replay = Replay((frame,), allowed, RewardTerms(5, 1, 0.5, 10000))
    with pytest.raises(ValueError, match="allowlist"):
        replay.step(CoordinationMode.FRONTIER_REVIEW)
    with pytest.raises(ValueError, match="boundary"):
        replay.require_training_scope(frame.maturity)
    with pytest.raises(ValueError, match="counterfactual"):
        Replay((frame.model_copy(update={"outcomes": outcomes[:1]}),), allowed, replay.terms)
    state, result, done = replay.step(CoordinationMode.FULL_DEBATE)
    assert done and state is None and not result.long and result.microusd == 0 and result.reward == 0
