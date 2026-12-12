from datetime import UTC, datetime
from io import StringIO
from pathlib import Path

import pytest

from services.data_plane.calendar import CalendarStore


def test_calendar_vintages_are_atomic_and_point_in_time(tmp_path: Path) -> None:
    db = CalendarStore(tmp_path / "replay.db")
    header = "event_id,kind,event_time,knowable_at,consensus,actual,scheduled\n"

    def row(day: int, actual: str) -> str:
        return f"jan,CPI,2026-01-05T12:00Z,2026-01-{day:02}T12:00Z,3,{actual},true\n"

    def at(day: int) -> datetime:
        return datetime(2026, 1, day, 12, tzinfo=UTC)

    db.load_csv(StringIO(header + row(6, "4.2") + row(4, "") + row(5, "4")))
    assert db.as_of(at(3)) == ()
    assert db.as_of(at(4))[0].actual is None
    assert db.as_of(at(5))[0].actual == 4
    assert db.as_of(at(6))[0].actual == 4.2
    with pytest.raises(ValueError, match="Conflicting"):
        db.load_csv(StringIO(header + row(7, "5") + row(5, "8")))
    assert db.as_of(at(7)) == db.as_of(at(6))
