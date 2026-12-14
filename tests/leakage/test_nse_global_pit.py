"""Leakage regressions for NSE (IST) and global point-in-time market ingestion."""

import io
from datetime import UTC, datetime
from pathlib import Path

import pytest

from libs.common.pit import LookAheadError
from services.data_plane import PointInTimeStore
from services.data_plane.ingest import ingest_market_csv, ingest_massive_json


def test_nse_ist_bar_is_invisible_before_utc_market_close(tmp_path: Path) -> None:
    store = PointInTimeStore(tmp_path / "market.db")
    csv_data = io.StringIO(
        "symbol,timestamp,knowable_at,open,high,low,close,volume\n"
        "NIFTYBEES,2026-12-01T15:30:00,2026-12-01T15:30:00,260.0,262.5,259.5,261.0,150000\n"
    )
    # 15:30 IST == 10:00 UTC
    ingest_market_csv(
        store,
        csv_data,
        as_of=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        default_timezone="Asia/Kolkata",
    )
    assert store.as_of("NIFTYBEES", datetime(2026, 12, 1, 9, 59, tzinfo=UTC)) == ()
    assert len(store.as_of("NIFTYBEES", datetime(2026, 12, 1, 10, 0, tzinfo=UTC))) == 1


def test_future_knowable_at_is_rejected_on_ingest(tmp_path: Path) -> None:
    store = PointInTimeStore(tmp_path / "market.db")
    csv_data = io.StringIO(
        "symbol,timestamp,knowable_at,open,high,low,close,volume\n"
        "EURUSD,2026-12-01T12:00:00+00:00,2026-12-01T13:00:00+00:00,1.05,1.06,1.04,1.055,1000\n"
    )
    with pytest.raises(LookAheadError):
        ingest_market_csv(store, csv_data, as_of=datetime(2026, 12, 1, 12, 30, tzinfo=UTC))


def test_massive_bar_is_invisible_before_21_00_utc(tmp_path: Path) -> None:
    import json

    store = PointInTimeStore(tmp_path / "massive.db")
    stamp_ms = int(datetime(2026, 12, 1, 5, 0, tzinfo=UTC).timestamp() * 1000)
    payload = io.StringIO(
        json.dumps(
            {
                "ticker": "SPY",
                "adjusted": False,
                "status": "OK",
                "results": [{"t": stamp_ms, "o": 600.0, "h": 605.0, "l": 599.0, "c": 604.0, "v": 1000}],
            }
        )
    )
    with pytest.raises(LookAheadError):
        ingest_massive_json(store, payload, as_of=datetime(2026, 12, 1, 20, 59, tzinfo=UTC))
    payload.seek(0)
    observed = datetime(2026, 12, 3, 12, tzinfo=UTC)
    with pytest.raises(LookAheadError):
        ingest_massive_json(store, payload, as_of=datetime(2026, 12, 2, tzinfo=UTC), observed_at=observed)
    payload.seek(0)
    ingest_massive_json(store, payload, as_of=observed, observed_at=observed)
    assert not store.as_of("SPY", datetime(2026, 12, 3, 11, 59, tzinfo=UTC))
    assert store.as_of("SPY", observed)[0].knowable_at == observed
