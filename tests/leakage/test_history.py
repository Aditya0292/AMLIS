import json
from datetime import UTC, date, datetime

import pytest

from apps.cli.history import acquire


def test_iex_resume_and_quarantine(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []

    def transport(params):
        assert params["feed"] == "iex" and params["adjustment"] == "raw"
        calls.append(params.get("page_token"))
        if len(calls) == 2:
            raise OSError
        day = 3 if calls[-1] else 2
        return json.dumps(
            {
                "bars": {"SPY": [{"t": f"2025-01-0{day}T05:00:00Z", "o": 1, "c": 2, "l": 1, "h": 2, "v": 3}]},
                "next_page_token": "second" if day == 2 else None,
            }
        ).encode()

    def run(end=3):
        return acquire(
            date(2025, 1, 2),
            date(2025, 1, end),
            clock=lambda: datetime(2025, 1, 6, tzinfo=UTC),
            transport=transport,
        )

    with pytest.raises(ValueError):
        run(6)
    with pytest.raises(OSError):
        run()
    manifest = run()
    assert run() == manifest
    assert calls == [None, "second", "second"]
    result = json.loads(manifest.read_bytes())
    assert result["rows"] == 2 and result["status"] == "quarantined"
    assert result["knowable_at"] == "2025-01-06T00:00:00+00:00"
    page = manifest.with_name("0.json")
    entry = json.loads(page.read_bytes())
    entry["body"] += " "
    page.write_text(json.dumps(entry))
    with pytest.raises(ValueError, match="cached"):
        run()
