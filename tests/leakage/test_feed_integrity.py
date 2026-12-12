from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from libs.contracts import OHLCVBar
from services.data_plane.integrity import ingest_verified_bar
from services.data_plane.store import PointInTimeStore


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("future", "unavailable"),
        ("stale", "Stale"),
        ("mismatch", "mismatch"),
        ("range", "between"),
        ("disagreement", "disagreement"),
        ("duplicate", "distinct"),
        ("valid", None),
    ],
)
def test_ingestion_rejects_before_writing(tmp_path: Path, case: str, reason: str | None) -> None:
    t = datetime(2026, 1, 5, tzinfo=UTC)
    bar = OHLCVBar(symbol="SPY", timestamp=t, knowable_at=t, open=10, high=15, low=9, close=10, volume=2)
    changes = {
        "future": {"knowable_at": t + timedelta(seconds=1)},
        "mismatch": {"symbol": "OTHER"},
        "range": {"high": 8},
        "disagreement": {"close": 14},
    }
    other = bar.model_copy(update=changes.get(case, {}))
    store = PointInTimeStore(tmp_path / "prices.db")

    def ingest() -> None:
        ingest_verified_bar(
            store,
            bar,
            other,
            primary_source="a",
            corroborating_source="a" if case == "duplicate" else "b",
            max_age=timedelta(minutes=1),
            max_relative_difference=0.05,
            as_of=t + timedelta(days=1) if case == "stale" else t,
        )

    if reason:
        with pytest.raises(ValueError, match=reason):
            ingest()
        assert not store.as_of("SPY", t)
    else:
        ingest()
        assert store.as_of("SPY", t) == (bar,)
