"""Point-in-time CSV market bar ingest adapter with timezone normalization."""

import csv
import json
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from typing import TextIO
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from libs.common.pit import assert_point_in_time
from libs.contracts import OHLCVBar
from services.data_plane.store import PointInTimeStore

_REQUIRED_FIELDS = ("symbol", "timestamp", "knowable_at", "open", "high", "low", "close", "volume")
_FIXED_ZONES: dict[str, tzinfo] = {
    "UTC": UTC,
    "Asia/Kolkata": timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata"),
}


def _resolve_zone(name: str) -> tzinfo:
    if name in _FIXED_ZONES:
        return _FIXED_ZONES[name]
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(
            f"Unknown or unavailable timezone '{name}'; use UTC, Asia/Kolkata, or ISO offsets"
        ) from exc


def _parse_utc(raw: str, zone: tzinfo) -> datetime:
    parsed = datetime.fromisoformat(raw.strip())
    if parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=zone)
    return parsed.astimezone(UTC)


def load_market_csv(stream: TextIO, *, default_timezone: str = "UTC") -> tuple[OHLCVBar, ...]:
    """Parse market OHLCV CSV rows and normalize timestamps to UTC."""
    zone = _resolve_zone(default_timezone)
    reader = csv.DictReader(stream, strict=True)
    fields = reader.fieldnames or []
    if len(fields) != len(set(fields)) or set(fields) != set(_REQUIRED_FIELDS):
        raise ValueError("Unexpected market CSV header")
    bars: list[OHLCVBar] = []
    for row in reader:
        timestamp = _parse_utc(row["timestamp"], zone)
        knowable_at = _parse_utc(row["knowable_at"], zone)
        if knowable_at < timestamp:
            raise ValueError("Bar knowable_at cannot precede bar close timestamp")
        bars.append(
            OHLCVBar(
                symbol=row["symbol"].strip(),
                timestamp=timestamp,
                knowable_at=knowable_at,
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row["volume"]),
            )
        )
    return tuple(bars)


def ingest_market_csv(
    store: PointInTimeStore,
    stream: TextIO,
    *,
    as_of: datetime,
    default_timezone: str = "UTC",
) -> tuple[OHLCVBar, ...]:
    """Validate point-in-time availability and append CSV bars into PointInTimeStore."""
    if as_of.utcoffset() is None:
        raise ValueError("Ingest cutoff as_of requires a timezone")
    bars = load_market_csv(stream, default_timezone=default_timezone)
    for bar in bars:
        assert_point_in_time(bar.knowable_at, as_of)
    store.append(bars)
    return bars


def ingest_massive_json(
    store: PointInTimeStore,
    stream: TextIO,
    *,
    as_of: datetime,
    observed_at: datetime | None = None,
) -> tuple[OHLCVBar, ...]:
    """Ingest a private Massive unadjusted aggregate JSON snapshot into PointInTimeStore."""
    if as_of.utcoffset() is None:
        raise ValueError("Ingest cutoff as_of requires a timezone")
    available = observed_at if observed_at is not None else as_of
    assert_point_in_time(available, as_of)
    payload = json.load(stream)
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("ticker"), str)
        or payload.get("adjusted") is not False
        or payload.get("status") != "OK"
        or payload.get("next_url")
    ):
        raise ValueError("Expected an unadjusted Massive aggregate JSON payload")
    symbol = payload["ticker"].strip()
    rows = payload.get("results")
    if not isinstance(rows, list) or not rows or payload.get("resultsCount", len(rows)) != len(rows):
        raise ValueError("Expected nonempty Massive aggregate rows")
    bars: list[OHLCVBar] = []
    for row in rows:
        if not isinstance(row, dict) or type(row.get("t")) is not int:
            raise ValueError("Invalid daily aggregate timestamp")
        if any(type(row.get(k)) not in (int, float) for k in ("o", "h", "l", "c", "v")):
            raise ValueError("Invalid daily aggregate fields")
        stamp_ms = row["t"]
        # Conservative session label. Availability comes from the snapshot receipt.
        day = datetime.fromtimestamp(stamp_ms / 1000, tz=UTC).date()
        close_ts = datetime.combine(day, datetime.min.time(), tzinfo=UTC) + timedelta(hours=21)
        assert_point_in_time(close_ts, available)
        if bars and bars[-1].timestamp >= close_ts:
            raise ValueError("Expected unique increasing aggregate dates")
        bars.append(
            OHLCVBar(
                symbol=symbol,
                timestamp=close_ts,
                knowable_at=available,
                open=float(row["o"]),
                high=float(row["h"]),
                low=float(row["l"]),
                close=float(row["c"]),
                volume=float(row["v"]),
            )
        )
    store.append(bars)
    return tuple(bars)
