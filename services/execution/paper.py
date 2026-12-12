"""Transactional offline paper execution with injected, trusted gate functions."""

import json
import sqlite3
from collections.abc import Callable
from contextlib import closing
from datetime import datetime
from pathlib import Path

from libs.common.sqlite_audit import append_audit, initialize_audit, verify_audit
from libs.contracts import Direction
from libs.contracts.assurance import AssuranceDecision
from libs.contracts.paper import (
    PaperComplianceApproval,
    PaperOrder,
    PaperOutcome,
    PaperPortfolio,
    PaperQuote,
    PaperRiskApproval,
    content_hash,
)

RiskGate = Callable[[PaperOrder, PaperQuote, PaperPortfolio, datetime], PaperRiskApproval]
ComplianceGate = Callable[[PaperOrder, PaperRiskApproval, datetime], PaperComplianceApproval]


class PaperDesk:
    def __init__(
        self,
        path: Path,
        risk: RiskGate,
        compliance: ComplianceGate,
        clock: Callable[[], datetime],
        initial_cash: int,
        fee: Callable[[int], int],
    ) -> None:
        self.path = path.resolve()
        self._risk = risk
        self._compliance = compliance
        self._clock = clock
        self._fee = fee
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            initialize_audit(db)
            db.execute("""CREATE TABLE IF NOT EXISTS paper_fills (
                id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT UNIQUE NOT NULL,
                decision_ref TEXT NOT NULL, price INTEGER NOT NULL, quantity INTEGER NOT NULL,
                side TEXT NOT NULL, fee INTEGER NOT NULL)""")
            verify_audit(db)
            _, portfolio = self._history(db, None)
            if portfolio is None:
                self._append_state(
                    db,
                    PaperPortfolio(
                        cash_cents=initial_cash, quantity=0, high_water_cents=initial_cash, halted=False
                    ),
                    "initialize",
                    self._now(),
                )

    def _now(self) -> datetime:
        now = self._clock()
        if now.utcoffset() is None:
            raise ValueError("Paper clock requires a timezone")
        return now

    @staticmethod
    def _history(db: sqlite3.Connection, request_id: str | None) -> tuple[bool, PaperPortfolio | None]:
        consumed = False
        portfolio = None
        for (payload,) in db.execute("SELECT payload FROM audit ORDER BY sequence DESC"):
            # Research and paper ledgers can share the same audit schema.
            try:
                entry = json.loads(payload)
            except ValueError:
                continue
            if not isinstance(entry, dict):
                continue
            if entry.get("kind") == "paper_account" and portfolio is None:
                portfolio = PaperPortfolio.model_validate(entry["account"])
            if request_id is not None and entry.get("kind") == "paper_decision":
                consumed |= entry["request_id"] == request_id
            if portfolio is not None and (consumed or request_id is None):
                break
        return consumed, portfolio

    @staticmethod
    def _append_state(db: sqlite3.Connection, state: PaperPortfolio, reason: str, now: datetime) -> None:
        append_audit(
            db,
            json.dumps(
                {
                    "kind": "paper_account",
                    "reason": reason,
                    "at": now.isoformat(),
                    "account": state.model_dump(mode="json"),
                },
                sort_keys=True,
            ),
        )

    def set_halt(self, halted: bool) -> str:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            verify_audit(db)
            _, state = self._history(db, None)
            if state is None:
                raise ValueError("Paper account is missing")
            self._append_state(
                db,
                state.model_copy(update={"halted": halted}),
                "operator halt" if halted else "operator resume",
                self._now(),
            )
            return verify_audit(db)

    @staticmethod
    def _check_assurance(
        db: sqlite3.Connection,
        reference: str,
        order: PaperOrder,
        order_hash: str,
        quote_hash: str,
    ) -> None:
        row = db.execute("SELECT payload FROM audit WHERE digest = ?", (reference,)).fetchone()
        if row is None:
            raise ValueError("Assurance receipt is missing")
        entry = json.loads(row[0])
        if not isinstance(entry, dict) or (
            entry.get("kind"),
            entry.get("submission_ref"),
            entry.get("quote_ref"),
            entry.get("request_id"),
        ) != ("paper_assurance", order_hash, quote_hash, order.request_id):
            raise ValueError("Assurance receipt does not match the submission")
        decision = AssuranceDecision.model_validate(entry.get("decision"))
        intended = Direction.LONG if order.side == "buy" else Direction.SHORT
        if (
            decision.abstain
            or decision.direction != intended
            or (decision.symbol, decision.timestamp, decision.probability_up)
            != (order.symbol, order.decided_at, order.probability_up)
        ):
            raise ValueError("Assurance decision does not permit this submission")

    def submit(
        self, order: PaperOrder, quote: PaperQuote, *, assurance_ref: str | None = None
    ) -> PaperOutcome:
        order = PaperOrder.model_validate(order.model_dump())
        quote = PaperQuote.model_validate(quote.model_dump())
        order_ref, quote_ref = content_hash(order), content_hash(quote)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            verify_audit(db)
            if assurance_ref is not None:
                self._check_assurance(db, assurance_ref, order, order_ref, quote_ref)
            consumed, state = self._history(db, order.request_id)
            if consumed:
                raise ValueError("Paper request ID has already been consumed")
            if state is None:
                raise ValueError("Paper account is missing")
            now = self._now()
            risk = self._risk(order, quote, state, now)
            compliance = None
            reason = risk.decision.reason
            if order.mode != "DEMO":
                reason = "LIVE execution is blocked"
            elif state.halted:
                reason = "Paper kill switch is active"
            elif risk.decision.approved:
                if (risk.order_ref, risk.quote_ref) != (order_ref, quote_ref) or (
                    risk.decision.position_size != order.quantity or not now <= risk.expires_at
                ):
                    reason = "Risk approval does not match the active order and quote"
                else:
                    compliance = self._compliance(order, risk, now)
                    reason = compliance.decision.reason
            execution_time = self._now()
            cleared = (
                compliance is not None
                and compliance.decision.cleared
                and compliance.order_ref == order_ref
                and compliance.risk_ref == content_hash(risk)
                and compliance.decision.risk_decision_ref == compliance.risk_ref
                and now <= execution_time <= risk.expires_at
            )
            if compliance is not None and compliance.decision.cleared and not cleared:
                reason = "Compliance approval mismatch or expiry"
            receipt = append_audit(
                db,
                json.dumps(
                    {
                        "kind": "paper_decision",
                        "assurance_ref": assurance_ref,
                        "request_id": order.request_id,
                        "order": order.model_dump(mode="json"),
                        "quote": quote.model_dump(mode="json"),
                        "at": now.isoformat(),
                        "order_ref": order_ref,
                        "cleared": cleared,
                        "risk": risk.model_dump(mode="json"),
                        "compliance": compliance.model_dump(mode="json") if compliance else None,
                        "reason": reason,
                    },
                    sort_keys=True,
                ),
            )
            if not cleared:
                return PaperOutcome(request_id=order.request_id, reason=reason, audit_head=receipt)

            notional = order.quantity * quote.price_cents
            fee = self._fee(notional)
            delta = order.quantity if order.side == "buy" else -order.quantity
            cash = state.cash_cents - delta * quote.price_cents - fee
            quantity = state.quantity + delta
            updated = PaperPortfolio(
                cash_cents=cash,
                quantity=quantity,
                halted=state.halted,
                high_water_cents=max(
                    state.high_water_cents, state.cash_cents + state.quantity * quote.price_cents
                ),
            )
            insert = db.execute(
                """INSERT INTO paper_fills(request_id,decision_ref,price,quantity,side,fee)
                VALUES(?,?,?,?,?,?)""",
                (order.request_id, receipt, quote.price_cents, order.quantity, order.side, fee),
            )
            fill = insert.lastrowid
            if fill is None:
                raise ValueError("Paper fill did not receive a database identifier")
            self._append_state(db, updated, "paper fill", execution_time)
            head = append_audit(
                db,
                json.dumps(
                    {
                        "kind": "paper_fill",
                        "rationale": "Filled after risk and compliance clearance",
                        "decision_ref": receipt,
                        "fill_id": fill,
                        "request_id": order.request_id,
                        "price_cents": quote.price_cents,
                        "quantity": order.quantity,
                        "side": order.side,
                        "fee_cents": fee,
                        "at": execution_time.isoformat(),
                    },
                    sort_keys=True,
                ),
            )
            return PaperOutcome(
                request_id=order.request_id,
                reason="Recorded paper fill",
                audit_head=head,
                fill_id=fill,
                price_cents=quote.price_cents,
                quantity=order.quantity,
                fee_cents=fee,
            )
