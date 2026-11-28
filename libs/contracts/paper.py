"""Exact, immutable contracts for the offline paper execution boundary."""

import json
from hashlib import sha256
from typing import Literal

from pydantic import Field

from libs.contracts.models import ComplianceDecision, Frozen, RiskDecision, _Probability, _UtcTimestamp


def content_hash(model: Frozen) -> str:
    payload = json.dumps(
        model.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    return sha256(payload).hexdigest()


class PaperOrder(Frozen):
    request_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    symbol: str = Field(pattern=r"^[A-Z]{1,12}$")
    mode: Literal["DEMO", "LIVE"]
    side: Literal["buy", "sell"]
    quantity: int = Field(gt=0, le=100_000)
    limit_cents: int = Field(gt=0, le=100_000_000)
    probability_up: _Probability
    decided_at: _UtcTimestamp


class PaperQuote(Frozen):
    symbol: str = Field(pattern=r"^[A-Z]{1,12}$")
    price_cents: int = Field(gt=0, le=100_000_000)
    event_time: _UtcTimestamp
    knowable_at: _UtcTimestamp


class PaperPortfolio(Frozen):
    cash_cents: int = Field(ge=0, le=10**15)
    quantity: int = Field(ge=0, le=10**8)
    high_water_cents: int = Field(gt=0, le=10**15)
    halted: bool


class PaperRiskApproval(Frozen):
    order_ref: str
    quote_ref: str
    expires_at: _UtcTimestamp
    decision: RiskDecision


class PaperComplianceApproval(Frozen):
    order_ref: str
    risk_ref: str
    rules_version: str
    decision: ComplianceDecision


class PaperOutcome(Frozen):
    request_id: str
    reason: str
    audit_head: str
    fill_id: int | None = None
    price_cents: int | None = None
    quantity: int = 0
    fee_cents: int = 0
