"""Offline research arms composed with the same holds and costs as the quant replay."""

import json
import logging
from collections import deque
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from apps.cli.quant import Row, dataset, synthetic_bars
from libs.contracts.models import AnalystReport, LLMCallRecord, ResearchEvidence
from services.data_plane import PointInTimeStore
from services.evaluation.positions import score_positions
from services.ledger.audit import AuditLedger
from services.llm_research.analysts import (
    EVENT_ANALYSTS,
    ISSUER_ANALYSTS,
    TECHNICAL_FUNDAMENTAL,
    for_analyst,
    trace,
)
from services.llm_research.config import ResearchConfig, load_research_config
from services.llm_research.debate import DEBATE_ROLES, debate_evidence, decision_is_long
from services.llm_research.graph import compile_research
from services.llm_research.mock import MockProvider
from services.llm_research.provider import Meter
from services.llm_research.reflection import Outcome, Reflection
from services.risk_gate.research import authorize_research

ARMS = ("single", "vote", "debate")
_LOG = logging.getLogger(__name__)
_CALL_AUDIT_FIELDS = {
    "call_id",
    "timestamp",
    "provider",
    "model",
    "prompt_hash",
    "input_tokens",
    "output_tokens",
    "cost_microusd",
    "price_version",
    "status",
}


def append_research_call(audit: AuditLedger, record: LLMCallRecord) -> None:
    audit.append(record.model_dump_json(include=_CALL_AUDIT_FIELDS))
    _LOG.info(
        "Research call timing",
        extra={"call_id": record.call_id, "status": record.status, "elapsed_ms": record.elapsed_ms},
    )


def _evidence(row: Row) -> tuple[ResearchEvidence, ...]:
    # These are synthetic observable signals, with empty external-news and macro channels.
    return tuple(
        ResearchEvidence(
            evidence_id=f"SPY:{row.decision.isoformat()}:{role}",
            source=role,
            knowable_at=row.decision,
            text="signal=positive" if positive else "signal=negative",
        )
        for role, positive in (("technical", row.momentum), ("fundamental", row.features[2] > 0))
    )


def _decision(
    arm: str,
    row: Row,
    config: ResearchConfig,
    meter: Meter,
    memory: Reflection,
    audit: AuditLedger,
) -> bool:
    roles = {
        "single": ("technical",),
        "vote": ("technical", "fundamental", "sentiment"),
        "debate": TECHNICAL_FUNDAMENTAL + EVENT_ANALYSTS + ISSUER_ANALYSTS + DEBATE_ROLES,
    }[arm]
    evidence = _evidence(row)
    reflection = memory.summary(row.decision)

    def stage(role: str) -> Callable[[tuple[AnalystReport, ...]], AnalystReport | None]:
        def run(history: tuple[AnalystReport, ...]) -> AnalystReport | None:
            if role == "facilitator":
                arguments = tuple(r for r in history if r.role in DEBATE_ROLES[:3])
                inputs = debate_evidence(arguments, row.decision)
            elif role in DEBATE_ROLES:
                inputs = evidence + debate_evidence(history[:8], row.decision)
            else:
                inputs = for_analyst(evidence, role, row.decision)
            provider = MockProvider(f"mock-v1/{role}")
            prompt = f"{config.version}\n{config.prompts[role]}\n{reflection}"
            report = meter.call(provider, role, prompt, inputs, row.decision)
            audit.append(
                json.dumps(
                    {
                        "kind": "tool_trace",
                        "arm": arm,
                        "decision": row.decision.isoformat(),
                        "trace": trace(role, inputs, report).model_dump(mode="json"),
                        "report": report.model_dump(mode="json") if report else None,
                    },
                    sort_keys=True,
                )
            )
            return report

        return run

    invoke = compile_research(tuple((role, stage(role)) for role in roles))
    return decision_is_long(invoke({"history": ()})["history"], arm)


def research_benchmark(arm: str, audit_path: Path, *, enabled: bool = True) -> str:
    if arm not in (*ARMS, "all"):
        raise ValueError("Unknown research arm")
    config = load_research_config()
    audit = AuditLedger(audit_path)
    starting_head = audit.verify()
    bars = synthetic_bars()
    marks = [b.timestamp for b in bars]
    with TemporaryDirectory() as directory:
        store = PointInTimeStore(Path(directory) / "replay.db")
        store.append(bars)
        rows = dataset(store, marks, "SPY")
    indices = range(273, 358)
    prices = [rows[273].entry, *[rows[i].exit for i in indices]]
    baseline = score_positions(prices, [True] * len(indices), 5.0)
    lines = [
        "Synthetic SPY research benchmark | deterministic mock providers",
        f"OOS boundary {marks[273].isoformat()} | "
        f"execution {marks[274].isoformat()} to {marks[359].isoformat()}",
        "Long/cash | 5 bps per side on turnover | zero slippage, dividends and cash yield",
        "Arm                    Net return   Max drawdown   Exposure   Simulated micro-USD",
        f"{'buy-and-hold':20} {baseline.net_return:11.2%} "
        f"{baseline.max_drawdown:14.2%} {baseline.exposure:10.2%}",
    ]
    for name in ARMS if arm == "all" else (arm,):

        def log_call(record: LLMCallRecord) -> None:
            append_research_call(audit, record)

        meter = Meter(config.limits, log_call, run_id=f"research-v1:{starting_head}:{arm}:{name}")
        memory = Reflection()
        pending: deque[Outcome] = deque()
        positions: list[bool] = []
        for i in indices:
            row = rows[i]
            while pending and pending[0].knowable_at <= row.decision:
                memory.observe(pending.popleft(), row.decision)
            risk = authorize_research("SPY", row.decision, enabled=enabled)
            audit.append(
                json.dumps(
                    {
                        "kind": "research_authorization",
                        "arm": name,
                        "decision": row.decision.isoformat(),
                        "risk": risk.model_dump(mode="json"),
                    },
                    sort_keys=True,
                )
            )
            long = risk.approved and _decision(name, row, config, meter, memory, audit)
            audit.append(
                json.dumps(
                    {
                        "kind": "position",
                        "arm": name,
                        "decision": row.decision.isoformat(),
                        "research_long": long,
                        "reflection": memory.summary(row.decision),
                    },
                    sort_keys=True,
                )
            )
            positions.append(long)
            if risk.approved:
                pending.append(Outcome(row.decision, marks[i + 2], long == bool(row.label)))
        result = score_positions(prices, positions, 5.0)
        lines.append(
            f"{name:20} {result.net_return:11.2%} {result.max_drawdown:14.2%}"
            f" {result.exposure:10.2%} {meter.spent:18d}"
        )
    lines.append(f"Audit head {audit.verify()}")
    return "\n".join(lines)
