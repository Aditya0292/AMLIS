"""Terminal presentation for the verified synthetic paper pipeline."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from apps.cli.quant import SYNTHETIC_SOURCE, evaluate_benchmark, synthetic_bars
from apps.cli.replay import run_replay
from apps.cli.tui import badge, banner, format_agent_inspector, panel, supports_color
from libs.common.model_registry import ModelRegistry
from libs.common.sqlite_audit import verify_audit
from libs.contracts.models import AnalystReport
from libs.contracts.paper import PaperOutcome
from services.llm_research.provider import Provider


def run_sample(
    output: Path,
    run_id: str,
    device: str,
    *,
    provider: Provider | None = None,
) -> dict[str, object]:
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
        provider=provider,
    )


def load_recorded_reports(paper_db: Path) -> tuple[str, str, tuple[AnalystReport, ...]]:
    """Read the latest recorded research reports and run metadata from a paper SQLite ledger."""
    run_id = "unknown"
    decision_at = "unknown"
    latest: tuple[AnalystReport, ...] = ()
    with closing(sqlite3.connect(paper_db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for (payload,) in db.execute("SELECT payload FROM audit ORDER BY sequence"):
            record = json.loads(payload)
            if record.get("kind") == "replay_manifest":
                run_id = str(record.get("run_id", run_id))
            elif record.get("kind") == "replay_research" and record.get("reports"):
                decision_at = str(record.get("decision_at", decision_at))
                latest = tuple(AnalystReport.model_validate(item) for item in record["reports"])
    return run_id, decision_at, latest


def inspect_agent_view(target: Path, agent: str | None = None, *, color: bool = False) -> str:
    paper_db = target / "replay" / "paper.db" if (target / "replay" / "paper.db").is_file() else target
    if not paper_db.is_file():
        raise ValueError(f"Paper ledger not found at {paper_db}")
    run_id, decision_at, reports = load_recorded_reports(paper_db)
    if not reports:
        raise ValueError("No recorded research reports found in ledger")
    index = 0
    if agent is not None:
        matches = [i for i, report in enumerate(reports) if report.role.casefold() == agent.casefold()]
        if not matches:
            available = ", ".join(report.role for report in reports)
            raise ValueError(f"Agent '{agent}' not found (available: {available})")
        index = matches[0]
    return format_agent_inspector(
        reports[index],
        run_id=run_id,
        decision_at=decision_at,
        agent_index=index,
        total_agents=len(reports),
        color=color,
    )


def terminal_summary(output: Path, run_id: str, ledger_head: str, *, color: bool | None = None) -> str:
    use_color = supports_color() if color is None else color
    replay = output / "replay"
    paper = replay / "paper.db"
    lines = [
        banner(color=use_color),
        f"AMLIS | PAPER | SYNTHETIC SPY | {run_id}",
    ]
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
                    stage_lines = [f"LangGraph {roles}"]
                    for report in reports:
                        cites = ", ".join(report.citations) if report.citations else "none"
                        stage_lines.append(
                            f"  - {report.role} [{report.stance}] ({cites}): {report.rationale}"
                        )
                    lines.append(
                        panel(
                            "STAGE 2: LANGGRAPH RESEARCH & DEBATE",
                            stage_lines,
                            border_code="36",
                            color=use_color,
                        )
                    )
                    lines.append(
                        f"  Provider attempts {record['attempts']} | "
                        f"Unavailable {record['unavailable']} | "
                        f"Simulated research cost {record['simulated_cost_microusd']} micro-USD"
                    )
                case "replay_outcome":
                    outcome = PaperOutcome.model_validate(record["outcome"])
                    disposition = f"FILL {outcome.quantity}" if outcome.fill_id is not None else "NO FILL"
                    tag = badge("FILL" if outcome.fill_id is not None else "ABST", color=use_color)
                    lines.append(
                        panel(
                            "STAGE 4: LOCAL PAPER LEDGER SETTLEMENT",
                            [f"{tag} Paper decision {disposition} | {outcome.reason}"],
                            border_code="32" if outcome.fill_id is not None else "33",
                            color=use_color,
                        )
                    )
                case "replay_abstention":
                    lines.append(
                        panel(
                            "STAGE 4: LOCAL PAPER LEDGER SETTLEMENT",
                            [f"{badge('ABST', color=use_color)} Paper decision ABSTAIN | {record['reason']}"],
                            border_code="33",
                            color=use_color,
                        )
                    )
    lines.append(
        panel(
            "COST & TELEMETRY SUMMARY",
            [
                f"Quant evaluation : {output / 'quant.txt'}",
                f"Evidence         : {replay / 'evidence.json'}",
                f"Paper ledger     : {paper}",
                f"Verified ledger head {ledger_head}",
            ],
            color=use_color,
        )
    )
    return "\n".join(lines)
