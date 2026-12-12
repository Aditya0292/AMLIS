import pytest

from services.evaluation.positions import score_positions


def test_unchanged_positions_pay_fees_only_at_entry_and_exit() -> None:
    report = score_positions([100, 110, 99, 120], [True, True, False], 100)
    assert report.net_return == pytest.approx(0.99 * 0.99 / 1.01 - 1)
    assert report.exposure == pytest.approx(2 / 3)
    assert score_positions([1, 2], [False], 100).net_return == 0
