from math import log

import pytest

from services.rl_controller.reward import RewardTerms
from services.rl_controller.validation import overfit_probability, paired_interval


def test_post_cost_reward_and_bootstrap() -> None:
    terms = RewardTerms(5, 1, 0.5, 10000)
    growth = terms.net_log(False, True, 100, 90, True)
    assert growth == pytest.approx(log(0.9 * 0.9995 / 1.0005))
    assert terms.composite(growth, 0, 500) == pytest.approx(2.5 * growth - 500 / 10**10)
    assert paired_interval((0.01,) * 12) == pytest.approx((0.01, 0.01))


def test_planted_memorizers_are_rejected_by_complement() -> None:
    for seed in range(5):
        candidates = tuple(tuple(1.0 if (i + seed) % 6 == k else -1.0 for i in range(6)) for k in range(6))
        assert overfit_probability(candidates) >= 0.2
