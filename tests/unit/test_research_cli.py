import json
import sqlite3
from contextlib import closing
from pathlib import Path

from apps.cli.research import research_benchmark


def test_research_kill_switch_prevents_every_provider_call(tmp_path: Path) -> None:
    db = tmp_path / "denied.db"
    text = research_benchmark("single", db, enabled=False)
    assert "Audit head" in text
    with closing(sqlite3.connect(db)) as conn:
        entries = [json.loads(value) for (value,) in conn.execute("SELECT payload FROM audit")]
    assert {entry["kind"] for entry in entries} == {"research_authorization", "position"}
    positions = [entry for entry in entries if entry["kind"] == "position"]
    assert len(positions) == 85
    assert all(not entry["research_long"] for entry in positions)
