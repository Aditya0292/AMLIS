from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from libs.contracts import OHLCVBar
from services.data_plane import PointInTimeStore
from services.evaluation.benchmark import buy_and_hold


def test_costed_replay_is_invariant_to_future_revisions(tmp_path: Path) -> None:
    start = datetime(2026, 1, 5, 21, tzinfo=UTC)
    end = start + timedelta(days=1)

    def bar(t: datetime, price: float, available: datetime) -> OHLCVBar:
        return OHLCVBar(
            symbol="SPY",
            timestamp=t,
            knowable_at=available,
            open=price,
            high=price,
            low=price,
            close=price,
            volume=1,
        )

    store = PointInTimeStore(tmp_path / "fixture.db")
    store.append([bar(start, 100, start), bar(end, 110, end)])
    report = buy_and_hold(store.as_of, "SPY", start, end, start, 100)
    # One unit costs 101 including entry fees and yields 108.9 after exit fees.
    assert report.net_return == pytest.approx(108.9 / 101 - 1)
    assert (report.start, report.end, report.oos_start, report.fee_bps_per_side) == (start, end, start, 100)
    store.append([bar(start, 80, end), bar(end, 150, end + timedelta(days=1))])
    assert buy_and_hold(store.as_of, "SPY", start, end, start, 100) == report


def test_rolling_windows_preserve_costs_and_measure_drawdown(tmp_path: Path) -> None:
    from services.evaluation.benchmark import rolling_buy_and_hold

    store = PointInTimeStore(tmp_path / "rolling.db")
    marks = tuple(datetime(2026, 1, i, 21, tzinfo=UTC) for i in range(5, 9))
    store.append(
        OHLCVBar(symbol="SPY", timestamp=t, knowable_at=t, open=p, high=p, low=p, close=p, volume=1)
        for t, p in zip(marks, (100, 110, 99, 99), strict=True)
    )
    reports = rolling_buy_and_hold(store.as_of, "SPY", marks, 2, 252, marks[0], 100)
    assert len(reports) == 2
    for i, report in enumerate(reports):
        expected = buy_and_hold(store.as_of, "SPY", marks[i], marks[i + 2], marks[0], 100)
        assert report.benchmark.net_return == pytest.approx(expected.net_return)
    assert reports[0].max_drawdown == pytest.approx(1 - (99 * 0.99) / 110)
    assert reports[0].sharpe is not None and reports[0].sortino is not None
