import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from apps.cli.main import main
from libs.common.pit import LookAheadError
from libs.contracts import CalendarObservation
from services.router.calendar import scheduled_prefetch

_CUTOFF = datetime(2026, 1, 5, 12, tzinfo=UTC)


def test_route_cli_uses_only_the_visible_schedule_vintage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calendar = tmp_path / "calendar.csv"
    calendar.write_text(
        "event_id,kind,event_time,knowable_at,consensus,actual,scheduled\n"
        "revision,CPI,2026-01-05T12:30Z,2026-01-05T11:00Z,3,,true\n"
        "revision,CPI,2026-01-05T13:00Z,2026-01-05T12:10Z,3,,true\n"
        "revision,CPI,2026-01-05T13:00Z,2026-01-05T13:00Z,3,4,true\n"
        "already,RATE,2026-01-05T12:00Z,2026-01-05T11:00Z,,,true\n"
        "unannounced,NFP,2026-01-05T12:20Z,2026-01-05T12:05Z,,,true\n"
        "shock,RATE,2026-01-05T12:20Z,2026-01-05T11:00Z,,,false\n"
        "companion,RATE,2026-01-05T12:30Z,2026-01-05T11:00Z,,,true\n",
        encoding="utf-8",
    )
    args = ["paper", "route", "--coordination", "full_debate", "--calendar-csv", str(calendar), "--as-of"]
    assert main([*args, _CUTOFF.isoformat()]) == 0
    first = json.loads(capsys.readouterr().out)
    assert first["routing"]["coordination_mode"] == "full_debate"
    targets = first["scheduled_prefetch"]
    assert [event["event_id"] for event in targets] == ["companion", "revision"]
    assert targets[1]["event_time"] == "2026-01-05T12:30:00Z"
    assert all(set(item) == {"event_id", "kind", "event_time", "knowable_at"} for item in targets)

    assert main([*args, (_CUTOFF + timedelta(minutes=30)).isoformat()]) == 0
    second = json.loads(capsys.readouterr().out)["scheduled_prefetch"]
    assert [(item["event_id"], item["event_time"]) for item in second] == [
        ("revision", "2026-01-05T13:00:00Z")
    ]

    assert main([*args, (_CUTOFF + timedelta(hours=1)).isoformat()]) == 0
    assert json.loads(capsys.readouterr().out)["scheduled_prefetch"] == []


def test_schedule_planner_rejects_future_and_duplicate_snapshots() -> None:
    event = CalendarObservation(
        event_id="cpi",
        kind="CPI",
        event_time=_CUTOFF + timedelta(minutes=10),
        knowable_at=_CUTOFF + timedelta(minutes=1),
        scheduled=True,
    )
    lead = timedelta(minutes=15)
    with pytest.raises(LookAheadError):
        scheduled_prefetch((event,), _CUTOFF, lead)
    with pytest.raises(ValueError, match="one vintage"):
        scheduled_prefetch((event, event), event.knowable_at, lead)
    with pytest.raises(ValueError, match="positive lead"):
        scheduled_prefetch((), _CUTOFF, timedelta(0))
