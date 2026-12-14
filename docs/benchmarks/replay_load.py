"""Concurrent isolated synthetic replays with private, allowlisted telemetry."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter

from apps.cli.replay import run_replay
from services.ledger.audit import verify_existing


def summarize(folder, head):
    path = folder / "paper.db"
    verify_existing(path, head)
    decisions = []
    current = None
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for (payload,) in db.execute("select payload from audit order by sequence"):
            row = json.loads(payload)
            kind = row.get("kind")
            if kind == "replay_intent":
                if current is not None:
                    raise ValueError("Unfinished request")
                current = dict(
                    id=sha256(row["request_id"].encode()).hexdigest(),
                    route=row["route"],
                    input_tokens=0,
                    output_tokens=0,
                    attempts=0,
                    failures=0,
                    cost=0,
                    prompts=[],
                )
            elif current is not None and "call_id" in row:
                if row["status"] == "started":
                    current["attempts"] += 1
                    current["prompts"].append(row["prompt_hash"])
                else:
                    current["failures"] += int(row["status"] not in {"valid", "cached"})
                    current["cost"] += row["cost_microusd"]
                    for k in ("input_tokens", "output_tokens"):
                        current[k] += row[k]
            elif kind in {"replay_research", "replay_abstention", "replay_outcome"}:
                if current is None or current["id"] != sha256(row["request_id"].encode()).hexdigest():
                    raise ValueError("Request mismatch")
                if kind == "replay_research":
                    if (current["cost"], current["attempts"]) != (
                        row["simulated_cost_microusd"],
                        row["attempts"],
                    ):
                        raise ValueError("Meter mismatch")
                    current["meter_verified"] = True
                else:
                    if not current.get("meter_verified"):
                        raise ValueError("Missing meter")
                    current["outcome"] = (
                        "abstain"
                        if kind == "replay_abstention"
                        else ("filled" if row["outcome"]["fill_id"] else "rejected")
                    )
                    decisions.append(current)
                    current = None
    if current is not None or not decisions or len({d["id"] for d in decisions}) != len(decisions):
        raise ValueError("Incomplete or duplicated decisions")
    verify_existing(path, head)
    return decisions


def run(root, count=24):
    if count < 1 or count > 100:
        raise ValueError("Invalid load size")
    root.mkdir(parents=True, exist_ok=False)
    source = root / "control"
    reference = run_replay(source, "local-rc1")
    decisions = summarize(source, reference["ledger_head"])
    if [d["outcome"] for d in decisions] != ["filled", "abstain"]:
        raise ValueError("Unexpected fixture outcome")

    def one(i):
        start = perf_counter()
        dest = root / str(i)
        evidence = run_replay(
            dest, reference["run_id"], tape=source / "responses.json", tape_hash=reference["tape_sha256"]
        )
        if evidence != reference or summarize(dest, reference["ledger_head"]) != decisions:
            raise ValueError("Divergent replay")
        return (perf_counter() - start) * 1000

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        times = list(pool.map(one, range(count)))
    summary = dict(
        runs=count,
        workers=4,
        runs_per_second=count / (perf_counter() - start),
        median_ms=median(times),
        p95_ms=sorted(times)[int(0.95 * count)],
        cost_unit="simulated microUSD",
        evidence=reference,
        decisions=decisions,
        elapsed_ms=times,
    )
    (root / "telemetry.json").write_text(json.dumps(summary, indent=2))
    print({k: v for k, v in summary.items() if k not in {"elapsed_ms", "decisions", "evidence"}})
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
