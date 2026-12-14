"""Quarantined, receipt-dated IEX history. Never connects to a broker endpoint."""

import argparse
import json
import os
import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from apps.cli.market_sample import _NoRedirect, _number

URL = "https://data.alpaca.markets/v2/stocks/bars"


def fetch(params: dict[str, str]) -> bytes:
    keys = {
        header: os.environ.get(name, "")
        for header, name in [
            ("APCA-API-KEY-ID", "ALPACA_API_KEY"),
            ("APCA-API-SECRET-KEY", "ALPACA_SECRET_KEY"),
        ]
    }
    if not all(keys.values()):
        raise ValueError("Set both Alpaca environment variables")
    request = Request(URL + "?" + urlencode(params), headers=keys)
    for attempt in range(3):
        time.sleep(1 << attempt)
        try:
            with build_opener(_NoRedirect()).open(request, timeout=20) as response:
                raw: bytes = response.read(2_000_001)
                if len(raw) > 2_000_000 or any(k.encode() in raw for k in keys.values()):
                    raise ValueError("Unsafe response")
                return raw
        except HTTPError as exc:
            if exc.code not in {502, 503, 504}:
                raise ValueError(f"History request stopped: HTTP {exc.code}") from None
        except OSError:
            pass
    raise ValueError("History request failed after three attempts")


def acquire(
    start: date,
    end: date,
    *,
    clock: Callable[[], datetime],
    transport: Callable[[dict[str, str]], bytes] = fetch,
) -> Path:
    now = clock()
    if now.utcoffset() != timedelta(0) or not start <= end < now.date():
        raise ValueError("Completed dates and UTC clock required")
    root = Path("artifacts/data/raw/alpaca/iex") / f"{start}_{end}"
    root.mkdir(parents=True, exist_ok=True)
    params = {
        "symbols": "SPY",
        "adjustment": "raw",
        "feed": "iex",
        "timeframe": "1Day",
        "start": str(start),
        "end": str(end),
        "sort": "asc",
        "limit": "1000",
    }
    seen: set[str] = set()
    last: date | None = None
    total = 0
    pages = []
    for index in range(32):
        path = root / f"{index}.json"
        cached = path.exists()
        if cached:
            entry = json.loads(path.read_bytes())
            raw = entry["body"].encode()
            received = datetime.fromisoformat(entry["received"])
            if entry["params"] != params or entry["sha256"] != sha256(raw).hexdigest():
                raise ValueError("Invalid cached page")
        else:
            raw = transport(params.copy())
            received = clock()
            entry = {
                "params": params.copy(),
                "received": received.isoformat(),
                "body": raw.decode(),
                "sha256": sha256(raw).hexdigest(),
            }
        if received.utcoffset() != timedelta(0) or received.date() <= end or received > clock():
            raise ValueError("Invalid capture time")
        data = json.loads(raw)
        bars = data["bars"]
        if set(bars) != {"SPY"} or not isinstance(bars["SPY"], list) or not bars["SPY"]:
            raise ValueError("Missing SPY rows")
        for row in bars["SPY"]:
            stamp = datetime.fromisoformat(row["t"])
            day = stamp.date()
            if stamp.utcoffset() != timedelta(0) or not start <= day <= end or (last and day <= last):
                raise ValueError("Invalid or duplicate daily timestamp")
            opened, high, low, close, volume = (_number(row[k]) for k in "ohlcv")
            if not 0 < low <= min(opened, close) <= max(opened, close) <= high or volume < 0:
                raise ValueError("Invalid daily bar")
            last = day
            total += 1
        token = data["next_page_token"]
        if token is not None and (not isinstance(token, str) or not token or token in seen):
            raise ValueError("Invalid pagination")
        if not cached:
            with path.open("x", encoding="utf8") as out:
                json.dump(entry, out)
        pages.append(sha256(path.read_bytes()).hexdigest())
        if token is None:
            manifest = root / "manifest.json"
            summary = json.dumps(
                {
                    "source": URL,
                    "feed": "iex",
                    "symbol": "SPY",
                    "adjustment": "raw",
                    "rows": total,
                    "pages": pages,
                    "status": "quarantined",
                    "knowable_at": max(
                        datetime.fromisoformat(json.loads((root / f"{i}.json").read_bytes())["received"])
                        for i in range(len(pages))
                    ).isoformat(),
                },
                sort_keys=True,
            ).encode()
            if manifest.exists():
                if manifest.read_bytes() != summary:
                    raise ValueError("Manifest mismatch")
            else:
                with manifest.open("xb") as stream:
                    stream.write(summary)
            return manifest
        seen.add(token)
        params["page_token"] = token
    raise ValueError("Page limit exceeded")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("start", type=date.fromisoformat)
    parser.add_argument("end", type=date.fromisoformat)
    parser.add_argument("--confirm-free-iex", action="store_true", required=True)
    args = parser.parse_args()
    print(acquire(args.start, args.end, clock=lambda: datetime.now(UTC)))
