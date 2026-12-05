"""Read-only operational status from pinned audit records."""

import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Literal

from libs.common.sqlite_audit import verify_audit
from libs.contracts.models import Frozen, LLMCallRecord, _UtcTimestamp
from libs.contracts.paper import PaperPortfolio


class ComponentHealth(Frozen):
    component: str
    status: Literal["healthy", "degraded", "down"]
    detail: str


class DecisionCost(Frozen):
    decision_at: datetime
    decision_ref: str | None
    research_mode: str | None
    price_version: str
    settled_microusd: int
    terminal_calls: int
    outstanding_calls: int


class AuditObservation(Frozen):
    ledger: ComponentHealth
    desk: ComponentHealth
    costs: tuple[DecisionCost, ...] = ()


class ResearchScope(Frozen):
    decision: _UtcTimestamp
    arm: str
    receipt: str


def observe_audit(path: Path, pinned_head: str) -> AuditObservation:
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as db, db:
            db.execute("BEGIN")
            verify_audit(db, pinned_head)
            portfolio = None
            started: dict[str, LLMCallRecord] = {}
            terminal: dict[str, LLMCallRecord] = {}
            scopes: dict[str, ResearchScope] = {}
            scope: ResearchScope | None = None
            for receipt, payload in db.execute("SELECT digest, payload FROM audit ORDER BY sequence"):
                value = json.loads(payload)
                if not isinstance(value, dict):
                    continue
                kind = value.get("kind")
                if kind == "paper_account":
                    portfolio = PaperPortfolio.model_validate(value.get("account"))
                elif kind == "research_authorization":
                    scope = ResearchScope.model_validate(
                        {"decision": value.get("decision"), "arm": value.get("arm"), "receipt": receipt}
                    )
                elif kind == "position":
                    scope = None
                if "call_id" in value and "price_version" in value:
                    # New audit entries omit timing. This projection only uses identity and costs.
                    call = LLMCallRecord.model_validate({"elapsed_ms": 0, **value})
                    events = started if call.status == "started" else terminal
                    if call.call_id in events:
                        raise ValueError("Audit contains a duplicate call state")
                    events[call.call_id] = call
                    if scope is not None and call.timestamp == scope.decision:
                        prior_scope = scopes.setdefault(call.call_id, scope)
                        if prior_scope != scope:
                            raise ValueError("A research call crossed audit decision scopes")
    except (OSError, ValueError, sqlite3.Error):
        return AuditObservation(
            ledger=ComponentHealth(component="audit", status="down", detail="snapshot_missing_or_unverified"),
            desk=ComponentHealth(component="paper", status="down", detail="verified_account_unavailable"),
        )

    totals: dict[tuple[datetime, str, str, str], list[int]] = defaultdict(lambda: [0, 0, 0])

    def counter(call: LLMCallRecord) -> list[int]:
        association = scopes.get(call.call_id)
        return totals[
            call.timestamp,
            call.price_version,
            association.receipt if association else "",
            association.arm if association else "",
        ]

    for call in terminal.values():
        group = counter(call)
        group[0] += call.cost_microusd
        group[1] += 1
    for call_id in started.keys() - terminal.keys():
        call = started[call_id]
        counter(call)[2] += 1
    return AuditObservation(
        ledger=ComponentHealth(component="audit", status="healthy", detail="verified_to_pinned_head"),
        desk=ComponentHealth(
            component="paper",
            status="down" if portfolio is None else "degraded" if portfolio.halted else "healthy",
            detail="account_unavailable"
            if portfolio is None
            else "operator_halt"
            if portfolio.halted
            else "active",
        ),
        costs=tuple(
            DecisionCost(
                decision_at=timestamp,
                decision_ref=receipt or None,
                research_mode=mode or None,
                price_version=pricing,
                settled_microusd=counts[0],
                terminal_calls=counts[1],
                outstanding_calls=counts[2],
            )
            for (timestamp, pricing, receipt, mode), counts in sorted(totals.items())
        ),
    )
