import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from itertools import count
from pathlib import Path

import pytest

from apps.cli.research import research_benchmark
from libs.common.sqlite_audit import GENESIS
from services.ledger.audit import verify_existing
from services.llm_research import provider
from services.observability.status import observe_audit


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


def test_mock_research_replay_has_the_same_head_with_different_timings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    first, second = tmp_path / "first.db", tmp_path / "second.db"
    elapsed = []
    caplog.set_level("INFO", logger="apps.cli.research")
    for path, step in ((first, 1_000_000), (second, 7_000_000)):
        ticks = count(step=step)
        monkeypatch.setattr(provider, "monotonic_ns", lambda ticks=ticks: next(ticks))
        research_benchmark("single", path)
        elapsed.append([event.elapsed_ms for event in caplog.records if event.name == "apps.cli.research"])
        caplog.clear()

    assert verify_existing(first) == verify_existing(second)
    assert all(elapsed) and max(elapsed[0]) < max(elapsed[1])
    with closing(sqlite3.connect(first)) as conn:
        calls = [
            entry
            for (payload,) in conn.execute("SELECT payload FROM audit")
            if "call_id" in (entry := json.loads(payload))
        ]
    assert calls and all("elapsed_ms" not in entry for entry in calls)
    identity = json.dumps(
        [f"research-v1:{GENESIS}:single:single", 1, calls[0]["prompt_hash"]], separators=(",", ":")
    )
    assert calls[0]["call_id"] == calls[1]["call_id"] == sha256(identity.encode()).hexdigest()
    recorded = observe_audit(first, verify_existing(first))
    assert recorded.ledger.status == "healthy"
    assert sum(item.settled_microusd for item in recorded.costs) == sum(
        entry["cost_microusd"] for entry in calls if entry["status"] != "started"
    )
