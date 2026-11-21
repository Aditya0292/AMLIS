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
