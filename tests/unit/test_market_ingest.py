"""Tests for NSE/global asset config and point-in-time market CSV ingestion."""

import json
from datetime import UTC, datetime
from pathlib import Path

from apps.cli.main import main
from libs.config import get_config
from libs.config.models import AssetClass
from services.data_plane import PointInTimeStore


def test_asset_config_includes_nse_and_global_instruments() -> None:
    cfg = get_config().assets
    assert cfg.enabled_symbols == ("SPY",)
    nifty = cfg.get_asset("NIFTYBEES")
    assert nifty.asset_class == AssetClass.EQUITY
    assert nifty.quote_currency == "INR"
    assert "Asia/Kolkata" in nifty.trading_hours
    assert not nifty.enabled

    eurusd = cfg.get_asset("EURUSD")
    assert eurusd.asset_class == AssetClass.FX
    assert not eurusd.enabled


def test_cli_data_ingest_normalizes_ist_to_utc(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    csv_path = tmp_path / "nse.csv"
    csv_path.write_text(
        "symbol,timestamp,knowable_at,open,high,low,close,volume\n"
        "NIFTYBEES,2026-12-01T15:30:00,2026-12-01T15:30:00,260.0,262.5,259.5,261.0,150000\n",
        encoding="utf-8",
    )
    db_path = tmp_path / "market.db"
    code = main(
        [
            "data",
            "ingest",
            str(csv_path),
            "--db",
            str(db_path),
            "--as-of",
            "2026-12-01T10:00:00+00:00",
            "--tz",
            "Asia/Kolkata",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ingested"] == 1
    assert payload["symbols"] == ["NIFTYBEES"]
    bars = PointInTimeStore(db_path).as_of("NIFTYBEES", datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
    assert len(bars) == 1
    assert bars[0].timestamp == datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def test_cli_data_ingest_massive_json(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    json_path = tmp_path / "bars.json"
    stamp_ms = int(datetime(2026, 12, 1, 5, 0, tzinfo=UTC).timestamp() * 1000)
    json_path.write_text(
        json.dumps(
            {
                "ticker": "SPY",
                "adjusted": False,
                "status": "OK",
                "resultsCount": 1,
                "results": [{"t": stamp_ms, "o": 600.0, "h": 605.0, "l": 599.0, "c": 604.0, "v": 1000}],
            }
        ),
        encoding="utf-8",
    )
    db_path = tmp_path / "massive.db"
    from hashlib import sha256

    receipt = {
        "response_sha256": sha256(json_path.read_bytes()).hexdigest(),
        "requested_start": "2026-12-01",
        "requested_end": "2026-12-01",
        "observed_at": "2026-12-02T12:00:00+00:00",
        "bar_count": 1,
    }
    (tmp_path / "evidence.json").write_text(json.dumps(receipt), encoding="utf-8")
    code = main(
        [
            "data",
            "ingest-massive",
            str(json_path),
            "--db",
            str(db_path),
            "--as-of",
            "2026-12-02T12:00:00+00:00",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ingested"] == 1
    assert payload["symbols"] == ["SPY"]
    store = PointInTimeStore(db_path)
    assert not store.as_of("SPY", datetime(2026, 12, 1, 21, 0, tzinfo=UTC))
    bars = store.as_of("SPY", datetime(2026, 12, 2, 12, 0, tzinfo=UTC))
    assert len(bars) == 1
    assert bars[0].close == 604.0
