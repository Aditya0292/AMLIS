"""Synthetic SPY fixtures verify availability, revisions, rollback and restart."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from libs.contracts import OHLCVBar
from services.data_plane.store import PointInTimeStore


def test_replay_preserves_vintages(tmp_path: Path) -> None:
    t = datetime(2026, 1, 5, 21, tzinfo=UTC)
    lag = timedelta(microseconds=1)
    original = OHLCVBar(
        symbol="SPY", timestamp=t, knowable_at=t + lag, open=10, low=9, high=12, close=10, volume=1
    )
    revision = OHLCVBar.model_validate(original.model_dump() | {"close": 11, "knowable_at": t + lag * 2})
    path = tmp_path / "bars.db"
    store = PointInTimeStore(path)
    store.append([revision, original, original])
    store = PointInTimeStore(path)
    assert store.as_of("SPY", t) == ()
    assert store.as_of("SPY", t + lag) == (original,)
    assert store.as_of("SPY", t + lag * 2) == (revision,)
    assert store.as_of("OTHER", t + lag * 2) == ()
    with pytest.raises(ValueError, match="timezone"):
        store.as_of("SPY", t.replace(tzinfo=None))
    with pytest.raises(ValueError, match="Conflicting"):
        store.append(
            [original.model_copy(update={"symbol": "OTHER"}), original.model_copy(update={"close": 11})]
        )
    assert store.as_of("OTHER", t + lag * 2) == ()
    assert store.as_of("SPY", t + lag) == (original,)
