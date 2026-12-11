"""Tests for scheduled-event prefetch, System 1 shadow mode, and interactive user desk."""

import io
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from apps.cli.desk import run_desk_session
from apps.cli.replay import run_replay
from services.system1.serving import ModelAdvisory


def test_replay_executes_scheduled_prefetch_and_system1_shadow(tmp_path: Path) -> None:
    calendar_csv = tmp_path / "calendar.csv"
    calendar_csv.write_text(
        "event_id,kind,event_time,knowable_at,consensus,actual,scheduled\n"
        "cpi-2026-01,CPI,2026-01-05T21:15:00+00:00,2026-01-01T00:00:00+00:00,3.0,,true\n",
        encoding="utf-8",
    )
    healthy = ModelAdvisory(
        "router_escalation",
        "a" * 64,
        lambda _state: {"probabilities": {"clear": 0.1, "flag": 0.7, "reduce": 0.1, "halt": 0.1}},
    )

    def broken(_state: str) -> object:
        raise RuntimeError("advisory offline")

    failing = ModelAdvisory("event_severity", "b" * 64, broken)

    out = tmp_path / "replay"
    ev = run_replay(
        out,
        "phase3-shadow-v1",
        calendar_csv=calendar_csv,
        lead_minutes=30,
        shadow_advisories=(healthy, failing),
    )
    assert ev["ledger_head"]
    with closing(sqlite3.connect(out / "paper.db")) as db:
        rows = [
            json.loads(payload) for (payload,) in db.execute("SELECT payload FROM audit ORDER BY sequence")
        ]

    intents = [row for row in rows if row.get("kind") == "replay_intent"]
    assert len(intents) == 2
    assert intents[0]["scheduled_prefetch"][0]["event_id"] == "cpi-2026-01"
    assert intents[1]["scheduled_prefetch"] == []

    shadows = [row for row in rows if row.get("kind") == "system1_shadow"]
    assert len(shadows) == 2
    assert shadows[0]["advisories"][0]["reason"] == "prediction"
    assert shadows[0]["advisories"][0]["label"] == "flag"
    assert shadows[0]["advisories"][1]["reason"] == "model_unavailable"


def test_interactive_desk_login_pnl_study_order_and_halt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    stdin = io.StringIO("aditya\n3\n2\n4\n5\n")
    stdout = io.StringIO()
    clock = lambda: datetime(2026, 12, 10, 12, 0, tzinfo=UTC)  # noqa: E731

    code = run_desk_session(tmp_path / "users", stdin=stdin, stdout=stdout, clock=clock)
    output = stdout.getvalue()
    assert code == 0
    assert "PnL & Portfolio Study (aditya)" in output
    assert "Paper Result [aditya-paper-" in output
    assert "FILL 10" in output
    assert "SPY Position: 10 shares | Total Fills: 1" in output
    assert "Kill switch is now HALTED." in output
    assert "Session closed." in output
    assert (tmp_path / "users" / "aditya" / "paper.db").is_file()
