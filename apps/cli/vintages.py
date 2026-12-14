"""Local, date-resolution FRED vintage archive for research only."""

import argparse
import json
import re
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from math import isfinite
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener

from apps.cli.market_sample import _NoRedirect
from libs.common.pit import assert_point_in_time

SERIES = ("UNRATE", "PAYEMS", "CPIAUCSL", "GDP")
ADDITIONAL_SERIES = ("FEDFUNDS", "INDPRO", "PCEPI")
ALLOWED_SERIES = SERIES + ADDITIONAL_SERIES
ROOT = Path("artifacts/data/raw/fred/2000-2024")
URL = "https://api.stlouisfed.org/fred/series/observations"
START = date(2000, 1, 1)
END = date(2024, 12, 31)


@dataclass(frozen=True)
class Vintage:
    series: str
    period: date
    start: date
    end: date
    value: float | None

    @property
    def knowable_at(self) -> datetime:
        # Wait until the entire vintage date has elapsed in US Central, including standard time.
        return datetime.combine(self.start, datetime.min.time(), UTC) + timedelta(hours=30)


def parse(series: str, raw: bytes) -> tuple[Vintage, ...]:
    data = json.loads(raw)
    rows = data["observations"]
    if (
        series not in ALLOWED_SERIES
        or data["count"] != len(rows)
        or not rows
        or data["offset"] != 0
        or data["realtime_start"] != str(START)
        or data["realtime_end"] != str(END)
        or data["units"] != "lin"
        or data["output_type"] != 1
    ):
        raise ValueError("Unexpected FRED coverage")
    result = []
    for row in rows:
        val = None if row["value"] == "." else float(row["value"])
        item = Vintage(
            series,
            date.fromisoformat(row["date"]),
            date.fromisoformat(row["realtime_start"]),
            date.fromisoformat(row["realtime_end"]),
            val,
        )
        if not START <= item.period <= item.start <= item.end <= END or (
            val is not None and not isfinite(val)
        ):
            raise ValueError("Invalid vintage")
        result.append(item)
    result.sort(key=lambda v: (v.period, v.start))
    for prev, cur in zip(result, result[1:], strict=False):
        if prev.period == cur.period and prev.end >= cur.start:
            raise ValueError("Overlapping vintages")
    return tuple(result)


@dataclass(frozen=True)
class Observation:
    series: str
    period: date
    knowable_at: datetime
    value: float


def snapshot(rows: tuple[Vintage, ...], at: datetime) -> dict[date, Observation]:
    if at.utcoffset() != timedelta(0) or not START <= (at - timedelta(hours=30)).date() <= END:
        raise ValueError("Outside archive or non-UTC cutoff")
    day = (at - timedelta(hours=30)).date()
    visible = {}
    for r in rows:
        if r.start <= day <= r.end and r.value is not None:
            assert_point_in_time(r.knowable_at, at)
            visible[r.period] = Observation(r.series, r.period, r.knowable_at, r.value)
    return visible


def load(series: str) -> tuple[Vintage, ...]:
    if series not in ALLOWED_SERIES:
        raise ValueError("Unknown series")
    entry = json.loads((ROOT / f"{series}.json").read_bytes())
    body = entry["body"].encode()
    if entry["series"] != series or sha256(body).hexdigest() != entry["sha256"]:
        raise ValueError("Invalid FRED receipt")
    return parse(series, body)


def capture(series: str) -> None:
    if series not in ALLOWED_SERIES:
        raise ValueError("Unknown series")
    path = ROOT / f"{series}.json"
    if path.exists():
        load(series)
        return
    keys = re.findall(r"(?m)^[ \t]*FRED_API_KEY[ \t]*=(.*)$", Path(".env").read_text(encoding="utf-8-sig"))
    if len(keys) != 1 or not re.fullmatch("[a-z0-9]{32}", key := keys[0].strip().strip("\"'")):
        raise ValueError("Check FRED configuration")
    query = urlencode(
        dict(
            series_id=series,
            api_key=key,
            file_type="json",
            realtime_start=START,
            realtime_end=END,
            observation_start=START,
            observation_end=END,
            limit=100000,
            output_type=1,
        )
    )
    try:
        with build_opener(_NoRedirect()).open(URL + "?" + query, timeout=45) as response:
            raw: bytes = response.read(16000001)
    except HTTPError as exc:
        raise ValueError(f"FRED HTTP {exc.code}") from None
    except OSError:
        raise ValueError("FRED offline") from None
    if len(raw) > 16000000 or key.encode() in raw:
        raise ValueError("Unsafe response")
    parse(series, raw)
    ROOT.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as stream:
        json.dump(
            dict(
                series=series,
                source=URL,
                received=datetime.now(UTC).isoformat(),
                sha256=sha256(raw).hexdigest(),
                body=raw.decode(),
            ),
            stream,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--additional", action="store_true", help="Capture policy rate, output and PCE")
    args = parser.parse_args()
    for name in ADDITIONAL_SERIES if args.additional else SERIES:
        try:
            capture(name)
            records = load(name)
            print(name, len(records), len({r.period for r in records}))
        except (ValueError, KeyError, TypeError, OSError) as exc:
            print(name, "rejected", type(exc).__name__)
            raise SystemExit(1) from None
        time.sleep(1)
