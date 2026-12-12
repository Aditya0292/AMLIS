from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path

from services.data_plane.calendar import CalendarStore
from services.feature_plane.macro import macro_features


def test_consensus_frozen_before_release_and_shock_expires(tmp_path: Path) -> None:
    t = datetime(2026, 1, 5, 12, tzinfo=UTC)
    db = CalendarStore(tmp_path / "calendar.db")
    db.load_csv(
        StringIO(
            "event_id,kind,event_time,knowable_at,consensus,actual,scheduled\n"
            "jan,CPI,2026-01-05T12:00Z,2026-01-04T12:00Z,2,,true\n"
            "jan,CPI,2026-01-05T12:00Z,2026-01-05T12:00Z,6,5,true\n"
            "rate,RATE,2026-01-05T12:00Z,2026-01-05T12:00Z,,1,false\n"
        )
    )

    def values(start: datetime, end: datetime) -> dict[str, float | bool]:
        return {v.name: v.value for v in macro_features(db.as_of, "SPY", start, end)}

    delta = timedelta(seconds=1)
    assert values(t - 2 * delta, t - delta) == {"macro_shock_flag": False}
    assert values(t - delta, t) == {"macro_surprise_cpi": 3, "macro_shock_flag": True}
    assert values(t, t + delta) == {"macro_shock_flag": False}
