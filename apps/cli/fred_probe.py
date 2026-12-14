"""Check a single FRED GDP observation without saving URLs or market data."""

import argparse
import getpass
import json
import math
import os
import re
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener

from apps.cli.market_sample import _NoRedirect


def probe(key: str) -> date:
    if not re.fullmatch("[a-z0-9]{32}", key):
        raise ValueError("Missing or malformed FRED_API_KEY")
    params = urlencode(dict(series_id="GDP", limit=1, sort_order="desc", file_type="json", api_key=key))
    try:
        with build_opener(_NoRedirect()).open(
            "https://api.stlouisfed.org/fred/series/observations?" + params, timeout=15
        ) as response:
            rows = json.loads(response.read(65536))["observations"]
            if not isinstance(rows, list) or len(rows) != 1 or not math.isfinite(float(rows[0]["value"])):
                raise ValueError
            return date.fromisoformat(rows[0]["date"])
    except HTTPError as exc:
        raise ValueError(f"FRED returned HTTP {exc.code}") from None
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        raise ValueError("FRED connection or response validation failed") from None


def check(configure: bool) -> date:
    path = Path(".env")
    content = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    values = re.findall(r"(?m)^[ \t]*FRED_API_KEY[ \t]*=(.*)$", content)
    if len(values) > 1 or (configure and values):
        raise ValueError("Existing FRED_API_KEY entry. Edit it privately in .env and run without --setup.")
    if configure:
        key = getpass.getpass("New FRED key (hidden): ").strip()
    else:
        key = os.getenv("FRED_API_KEY") or (values[0].strip().strip("\"'") if values else "")
    observed = probe(key)
    if configure:
        with path.open("a", encoding="utf-8") as stream:
            stream.write(f"\nFRED_API_KEY={key}\n")
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", action="store_true")
    try:
        print("FRED GDP probe passed. Observation date", check(parser.parse_args().setup))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
