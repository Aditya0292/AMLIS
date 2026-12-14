"""Capture a private, read-only SPY snapshot without inventing historical vintages."""

import json
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from http.client import HTTPMessage
from io import StringIO
from math import isfinite
from pathlib import Path
from typing import IO
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

_MAX_RESPONSE = 262_144


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self,
        req: Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> Request | None:
        return None


def _key(path: Path) -> str:
    values = [
        value.strip().strip("\"'")
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        for name, sep, value in (line.partition("="),)
        if sep and name.strip() == "MASSIVE_API_KEY"
    ]
    if len(values) != 1 or not values[0] or any(c.isspace() for c in values[0]):
        raise ValueError("Set one MASSIVE_API_KEY in the ignored local .env file")
    return values[0]


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError("Expected finite aggregate prices and volume")
    return float(value)


def _validated_count(raw: bytes, start: date, end: date) -> int:
    payload = json.loads(raw)
    if (
        not isinstance(payload, dict)
        or payload.get("ticker") != "SPY"
        or payload.get("adjusted") is not False
        or payload.get("status") != "OK"
        or payload.get("next_url")
    ):
        raise ValueError("Expected a complete unadjusted SPY aggregate response")
    rows = payload.get("results")
    if not isinstance(rows, list) or not rows or payload.get("resultsCount") != len(rows):
        raise ValueError("Expected nonempty SPY aggregate rows and a matching count")
    last = -1
    earliest = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
    latest = datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    lower, upper = int(earliest.timestamp() * 1000), int(latest.timestamp() * 1000)
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid aggregate row")
        stamp = row.get("t")
        if type(stamp) is not int or stamp <= last or not lower <= stamp < upper:
            raise ValueError("Expected unique increasing aggregate timestamps")
        last = stamp
        opened, high, low, closed, volume = (_number(row.get(field)) for field in ("o", "h", "l", "c", "v"))
        if not (0 < low <= min(opened, closed) <= max(opened, closed) <= high and volume >= 0):
            raise ValueError("Inconsistent aggregate prices or volume")
    return len(rows)


def verified_snapshot(path: Path) -> tuple[StringIO, datetime]:
    """Bind a captured SPY file to its receipt before passing it to the store."""
    receipt = json.loads(path.with_name("evidence.json").read_bytes())
    raw = path.read_bytes()
    if not isinstance(receipt, dict) or receipt.get("response_sha256") != sha256(raw).hexdigest():
        raise ValueError("Snapshot and receipt checksum do not match")
    try:
        observed = datetime.fromisoformat(receipt["observed_at"])
        start = date.fromisoformat(receipt["requested_start"])
        end = date.fromisoformat(receipt["requested_end"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Invalid snapshot receipt timestamps") from None
    if observed.utcoffset() != timedelta(0) or end >= observed.date() or end < start:
        raise ValueError("Expected completed dates and a UTC receipt")
    if _validated_count(raw, start, end) != receipt.get("bar_count"):
        raise ValueError("Snapshot bar count differs from receipt")
    return StringIO(raw.decode()), observed


def capture(
    start: date,
    end: date,
    output: Path,
    *,
    clock: Callable[[], datetime],
    env: Path = Path(".env"),
) -> dict[str, object]:
    started_at = clock()
    if (
        started_at.utcoffset() != timedelta(0)
        or end < start
        or end >= started_at.date()
        or end - start > timedelta(days=30)
    ):
        raise ValueError("Use a completed sample date range of at most 31 days and a UTC capture time")
    if Path("artifacts").resolve() not in output.resolve().parents or output.exists():
        raise ValueError("Choose a new directory under the Git-ignored artifacts folder")
    request = Request(
        f"https://api.massive.com/v2/aggs/ticker/SPY/range/1/day/{start}/{end}"
        "?adjusted=false&sort=asc&limit=100",
        headers={"Authorization": f"Bearer {_key(env)}", "User-Agent": "AMLIS/0.1 private-snapshot"},
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=20) as response:
            raw = response.read(_MAX_RESPONSE + 1)
    except HTTPError as error:
        raise ValueError(f"Massive rejected the sample request with HTTP {error.code}") from None
    except (URLError, TimeoutError):
        raise ValueError("Massive sample request could not be completed") from None
    if len(raw) > _MAX_RESPONSE:
        raise ValueError("Massive sample response exceeded the size limit")
    captured_at = clock()
    if captured_at.utcoffset() != timedelta(0) or captured_at < started_at:
        raise ValueError("Expected a valid UTC response timestamp")
    rows = _validated_count(raw, start, end)
    output.mkdir()
    evidence = {
        "source": "Massive SPY unadjusted daily aggregates",
        "requested_start": start.isoformat(),
        "requested_end": end.isoformat(),
        "observed_at": captured_at.isoformat(),
        "bar_count": rows,
        "response_sha256": sha256(raw).hexdigest(),
        "scope": "private snapshot; historical availability and revisions unverified",
    }
    (output / "bars.json").write_bytes(raw)
    (output / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return evidence
