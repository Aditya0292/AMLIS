"""Read-only operational status from pinned audit records."""

import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Literal

from libs.common.sqlite_audit import verify_audit
from libs.contracts.models import Frozen, LLMCallRecord
from libs.contracts.paper import PaperPortfolio


class ComponentHealth(Frozen):
    component: str
    status: Literal["healthy", "degraded", "down"]
    detail: str


class DecisionCost(Frozen):
    decision_at: datetime
    price_version: str
    settled_microusd: int
    terminal_calls: int
    outstanding_calls: int


class AuditObservation(Frozen):
    ledger: ComponentHealth
    desk: ComponentHealth
    costs: tuple[DecisionCost, ...] = ()


def observe_audit(path: Path, pinned_head: str) -> AuditObservation:
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as db, db:
            db.execute("BEGIN")
            verify_audit(db, pinned_head)
            portfolio = None
            started: dict[str, LLMCallRecord] = {}
            terminal: dict[str, LLMCallRecord] = {}
            for (payload,) in db.execute("SELECT payload FROM audit ORDER BY sequence"):
                value = json.loads(payload)
                if not isinstance(value, dict):
                    continue
                if value.get("kind") == "paper_account":
                    portfolio = PaperPortfolio.model_validate(value.get("account"))
                if "call_id" in value and "price_version" in value:
                    call = LLMCallRecord.model_validate(value)
                    events = started if call.status == "started" else terminal
                    if call.call_id in events:
                        raise ValueError("Audit contains a duplicate call state")
                    events[call.call_id] = call
    except (OSError, ValueError, sqlite3.Error):
        return AuditObservation(
            ledger=ComponentHealth(component="audit", status="down", detail="snapshot_missing_or_unverified"),
            desk=ComponentHealth(component="paper", status="down", detail="verified_account_unavailable"),
        )

    totals: dict[tuple[datetime, str], list[int]] = defaultdict(lambda: [0, 0, 0])
    for call in terminal.values():
        group = totals[call.timestamp, call.price_version]
        group[0] += call.cost_microusd
        group[1] += 1
    for call_id in started.keys() - terminal.keys():
        call = started[call_id]
        totals[call.timestamp, call.price_version][2] += 1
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
                price_version=pricing,
                settled_microusd=counts[0],
                terminal_calls=counts[1],
                outstanding_calls=counts[2],
            )
            for (timestamp, pricing), counts in sorted(totals.items())
        ),
    )
