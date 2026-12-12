import csv
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import TextIO

from libs.contracts import CalendarObservation
from services.data_plane.store import _utc_key


class CalendarStore:
    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS calendar(
                event_id TEXT NOT NULL, available TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(event_id,available)) WITHOUT ROWID""")

    def load_csv(self, stream: TextIO) -> None:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or set(fields) != set(CalendarObservation.model_fields):
            raise ValueError("Unexpected calendar CSV header")
        with closing(sqlite3.connect(self.path)) as db, db:
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError("Malformed calendar CSV row")
                event = CalendarObservation.model_validate(
                    {k: v if v != "" else None for k, v in row.items()}
                )
                key = (event.event_id, _utc_key(event.knowable_at))
                cursor = db.execute(
                    "INSERT INTO calendar VALUES(?,?,?) ON CONFLICT DO NOTHING",
                    (*key, event.model_dump_json()),
                )
                if cursor.rowcount == 0:
                    previous = db.execute(
                        "SELECT payload FROM calendar WHERE event_id=? AND available=?", key
                    ).fetchone()
                    if CalendarObservation.model_validate_json(previous[0]) != event:
                        raise ValueError("Conflicting calendar vintage")

    def as_of(self, ts: datetime) -> tuple[CalendarObservation, ...]:
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                """SELECT payload FROM (
                SELECT event_id, payload,
                       row_number() OVER(PARTITION BY event_id ORDER BY available DESC) AS rank
                FROM calendar WHERE available<=?) WHERE rank=1 ORDER BY event_id""",
                (_utc_key(ts),),
            )
            return tuple(CalendarObservation.model_validate_json(row[0]) for row in rows)
