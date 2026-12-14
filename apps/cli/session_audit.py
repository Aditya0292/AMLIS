"""Read-only session reconciliation for the quarantined IEX development sample."""

import json
import os
from collections import Counter
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, build_opener

from apps.cli.market_sample import _NoRedirect

ROOT = Path("artifacts/data/raw/alpaca/iex/2016-01-01_2024-12-31")
URL = "https://paper-api.alpaca.markets/v2/calendar?start=2016-01-01&end=2024-12-31"


def calendar() -> bytes:
    path = ROOT / "calendar.json"
    if not path.exists():
        headers = {
            "APCA-API-KEY-ID": os.environ["ALPACA_API_KEY"],
            "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET_KEY"],
        }
        try:
            with build_opener(_NoRedirect()).open(Request(URL, headers=headers), timeout=30) as resp:
                data: bytes = resp.read(1500001)
        except OSError:
            raise ValueError("Calendar request failed") from None
        if (
            len(data) > 1500000
            or any(v.encode() in data for v in headers.values())
            or not isinstance(json.loads(data), list)
        ):
            raise ValueError("Invalid calendar")
        with path.open("x", encoding="utf8") as out:
            json.dump(
                dict(
                    source=URL,
                    received=datetime.now(UTC).isoformat(),
                    body=data.decode(),
                    sha256=sha256(data).hexdigest(),
                ),
                out,
            )
    entry = json.loads(path.read_bytes())
    raw: bytes = entry["body"].encode()
    if entry["source"] != URL or entry["sha256"] != sha256(raw).hexdigest():
        raise ValueError("Calendar digest mismatch")
    return raw


def compare(expected: list[str], actual: list[str]) -> dict[str, object]:
    for days in (expected, actual):
        if not days or days != sorted(set(days)):
            raise ValueError("Missing or unordered dates")
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    return dict(
        expected=len(expected),
        observed=len(actual),
        missing=missing,
        extra=extra,
        missing_by_year=Counter(d[:4] for d in missing),
        complete=not (missing or extra),
    )


def audit() -> dict[str, object]:
    manifest = (ROOT / "manifest.json").read_bytes()
    meta = json.loads(manifest)
    dates: list[str] = []
    for i, digest in enumerate(meta["pages"]):
        raw = (ROOT / f"{i}.json").read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Changed IEX page")
        rows = json.loads(json.loads(raw)["body"])["bars"]["SPY"]
        dates.extend(r["t"][:10] for r in rows)
    cal = calendar()
    expected = [r["date"] for r in json.loads(cal)]
    if expected[0] != "2016-01-04" or expected[-1] != "2024-12-31" or len(dates) != meta["rows"]:
        raise ValueError("Check coverage")
    return dict(
        compare(expected, dates),
        calendar_sha256=sha256(cal).hexdigest(),
        manifest_sha256=sha256(manifest).hexdigest(),
        status="quarantined",
    )


if __name__ == "__main__":
    result = audit()
    report = Path("artifacts/data/manifests/iex-calendar.json")
    report.parent.mkdir(parents=True, exist_ok=True)
    if report.exists():
        if json.loads(report.read_bytes()) != result:
            raise ValueError("Session manifest changed")
    else:
        with report.open("x") as stream:
            json.dump(result, stream)
    print({k: v for k, v in result.items() if k != "missing"})
