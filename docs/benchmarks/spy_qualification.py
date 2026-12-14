"""Verify private IEX/provisional corporate-action evidence without promoting it."""

import json
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from apps.cli.session_audit import ROOT, audit

ACTIONS = ROOT.parent.parent / "spy-actions-2021-24.json"


def reconcile(entry, sessions):
    payload = entry["body"].encode()
    observed = datetime.fromisoformat(entry["received"])
    if (
        sha256(payload).hexdigest() != entry["sha256"]
        or observed.utcoffset() != timedelta(0)
        or not entry["url"].startswith("https://data.alpaca.markets/v1/corporate-actions?symbols=SPY&")
    ):
        raise ValueError("Unverified corporate-action receipt")
    data = json.loads(payload)
    if data.get("next_page_token") or set(data["corporate_actions"]) != {"cash_dividends"}:
        raise ValueError("Review incomplete or unsupported corporate actions")
    dividends = {}
    for row in data["corporate_actions"]["cash_dividends"]:
        ex = date.fromisoformat(row["ex_date"])
        if not 2021 <= ex.year <= 2024:
            continue
        rate = Decimal(str(row["rate"]))
        if (
            row["symbol"] != "SPY"
            or row["cusip"] != "78462F103"
            or row["special"]
            or row["foreign"]
            or not rate.is_finite()
            or rate <= 0
            or ex in dividends
            or str(ex) not in sessions
            or date.fromisoformat(row["payable_date"]) < ex
        ):
            raise ValueError("Unreconciled distribution")
        dividends[ex] = rate
    quarters = Counter((d.year, (d.month - 1) // 3 + 1) for d in dividends)
    if quarters != {(y, q): 1 for y in range(2021, 2025) for q in range(1, 5)}:
        raise ValueError("Quarterly cadence needs source verification")
    return {
        "in_window_dividends": len(dividends),
        "cash_dividend_rows": len(data["corporate_actions"]["cash_dividends"]),
        "actions_sha256": entry["sha256"],
        "historical_availability": "unverified",
    }


def run():
    if not (ROOT / "calendar.json").is_file():
        raise ValueError("Load pinned calendar before qualification")
    prices = audit()
    missing = prices["missing"]
    if any(d >= "2021-01-01" for d in [*missing, *prices["extra"]]):
        raise ValueError("Missing or extra session in research window")
    calendar = json.loads(json.loads((ROOT / "calendar.json").read_bytes())["body"])
    sessions = {r["date"] for r in calendar if r["date"] >= "2021-01-01"}
    result = dict(
        reconcile(json.loads(ACTIONS.read_bytes()), sessions),
        sessions=len(sessions),
        feed="iex",
        adjustment="raw",
        start="2021-01-01",
        end="2024-12-31",
        calendar_sha256=prices["calendar_sha256"],
        bars_manifest_sha256=prices["manifest_sha256"],
        status="exploratory",
    )
    raw = json.dumps(result, sort_keys=True).encode()
    path = Path("artifacts/data/manifests") / f"spy-exploratory-{sha256(raw).hexdigest()}.json"
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(raw)
    if path.read_bytes() != raw:
        raise ValueError("Changed manifest")
    print(path)
    print(result)


if __name__ == "__main__":
    run()
