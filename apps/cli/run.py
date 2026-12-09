"""Terminal presentation for the verified synthetic paper pipeline."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from apps.cli.quant import SYNTHETIC_SOURCE, evaluate_benchmark, synthetic_bars
from apps.cli.replay import run_replay
from libs.common.model_registry import ModelRegistry
from libs.common.sqlite_audit import verify_audit
from libs.contracts.models import AnalystReport
from libs.contracts.paper import PaperOutcome


def run_sample(output: Path, run_id: str, device: str) -> dict[str, object]:
    if not run_id.strip():
        raise ValueError("Supply a non-empty run ID")
    output.mkdir(parents=True)
    registry = ModelRegistry(output / "models")
    benchmark = evaluate_benchmark(synthetic_bars(), registry, device, SYNTHETIC_SOURCE)
    (output / "quant.txt").write_text(benchmark.report + "\n", encoding="utf-8")
    return run_replay(
        output / "replay",
        run_id,
        quant_registry=registry.directory,
        quant_hash=benchmark.model_sha256,
        snapshot_hash=benchmark.snapshot_sha256,
    )


def terminal_summary(output: Path, run_id: str, ledger_head: str) -> str:
    replay = output / "replay"
    paper = replay / "paper.db"
    lines = [f"AMLIS | PAPER | SYNTHETIC SPY | {run_id}"]
    with closing(sqlite3.connect(paper.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        verify_audit(db, ledger_head)
        for (payload,) in db.execute("SELECT payload FROM audit ORDER BY sequence"):
            record = json.loads(payload)
            match record.get("kind"):
                case "replay_intent":
                    mode = record["route"]["coordination_mode"]
                    lines.extend(
                        (
                            "",
                            f"{record['decision_at']} | {record['request_id']}",
                            f"  Quant P(up) {record['quant_probability']:.4f} | Router {mode}",
                        )
                    )
                case "replay_research":
                    reports = tuple(AnalystReport.model_validate(report) for report in record["reports"])
                    roles = " -> ".join(f"{report.role} ({report.stance})" for report in reports)
                    lines.extend(
                        (
                            f"  LangGraph {roles}",
                            f"  Provider attempts {record['attempts']} | "
                            f"Simulated research cost {record['simulated_cost_microusd']} micro-USD",
                        )
                    )
                case "replay_outcome":
                    outcome = PaperOutcome.model_validate(record["outcome"])
                    disposition = f"FILL {outcome.quantity}" if outcome.fill_id is not None else "NO FILL"
                    lines.append(f"  Paper decision {disposition} | {outcome.reason}")
                case "replay_abstention":
                    lines.append(f"  Paper decision ABSTAIN | {record['reason']}")
    lines.extend(
        (
            "",
            f"Quant evaluation {output / 'quant.txt'}",
            f"Evidence {replay / 'evidence.json'}",
            f"Paper ledger {paper}",
            f"Verified ledger head {ledger_head}",
        )
    )
    return "\n".join(lines)
