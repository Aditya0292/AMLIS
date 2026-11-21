"""Durable as-of reads for completed market bars."""

import sqlite3
from collections.abc import Iterable
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from libs.common.pit import assert_point_in_time
from libs.contracts import OHLCVBar


def _utc_key(value: datetime) -> str:
    if value.utcoffset() is None:
        raise ValueError("as_of requires a timezone")
    return value.astimezone(UTC).isoformat(timespec="microseconds")


class PointInTimeStore:
    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS bars (
                    symbol TEXT NOT NULL, close_time TEXT NOT NULL, available TEXT NOT NULL,
                    payload TEXT NOT NULL, PRIMARY KEY(symbol, close_time, available)
                ) WITHOUT ROWID
            """)

    def append(self, bars: Iterable[OHLCVBar]) -> None:
        """Import a batch atomically. Duplicate vintages must agree on all fields."""
        with closing(sqlite3.connect(self.path)) as db, db:
            for bar in bars:
                key = (bar.symbol, _utc_key(bar.timestamp), _utc_key(bar.knowable_at))
                inserted = db.execute(
                    "INSERT INTO bars VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING",
                    (*key, bar.model_dump_json()),
                )
                if not inserted.rowcount:
                    row = db.execute(
                        "SELECT payload FROM bars WHERE symbol=? AND close_time=? AND available=?", key
                    ).fetchone()
                    if OHLCVBar.model_validate_json(row[0]) != bar:
                        raise ValueError(f"Conflicting bar vintage for {key}")

    def as_of(self, symbol: str, as_of: datetime) -> tuple[OHLCVBar, ...]:
        cutoff = _utc_key(as_of)
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                """
                SELECT payload FROM (
                    SELECT payload, close_time, row_number() OVER (
                        PARTITION BY close_time ORDER BY available DESC
                    ) AS vintage FROM bars WHERE symbol=? AND close_time<=? AND available<=?
                ) WHERE vintage=1 ORDER BY close_time
                """,
                (symbol, cutoff, cutoff),
            )
            bars = tuple(OHLCVBar.model_validate_json(row[0]) for row in rows)
        for bar in bars:
            assert_point_in_time(bar.knowable_at, as_of)
        return bars
