"""Load pinned OKF rules and produce an independent paper compliance result."""

from datetime import datetime
from hashlib import sha256
from importlib.resources import files
from typing import Literal

import yaml
from pydantic import Field

from libs.contracts import ComplianceDecision
from libs.contracts.models import Frozen
from libs.contracts.paper import PaperComplianceApproval, PaperOrder, PaperRiskApproval, content_hash

_RULE_HASH = "c54348de08b6424696fcd6d38e40f0db715420196ff0c60a992ec48a57910fc0"


class Rules(Frozen):
    id: Literal["amlis-paper"]
    type: Literal["compliance"]
    version: Literal["demo-v1"]
    mode: Literal["DEMO"]
    symbols: tuple[str, ...]
    sides: tuple[Literal["buy", "sell"], ...]
    max_quantity: int = Field(gt=0, le=100_000)


def load_demo_rules() -> Rules:
    text = files("services.compliance_gate").joinpath("rules", "demo.md").read_text(encoding="utf-8")
    if sha256(text.encode()).hexdigest() != _RULE_HASH:
        raise ValueError("Compliance rule checksum mismatch")
    header, metadata, _ = text.split("---\n", maxsplit=2)
    if header:
        raise ValueError("Compliance bundle must begin with OKF frontmatter")
    return Rules.model_validate(yaml.safe_load(metadata))


def assess_compliance(
    order: PaperOrder, risk: PaperRiskApproval, now: datetime, rules: Rules
) -> PaperComplianceApproval:
    order_ref = content_hash(order)
    risk_ref = content_hash(risk)
    reason = None
    if not risk.decision.approved or risk.order_ref != order_ref:
        reason = "Matching risk approval is required"
    elif now.utcoffset() is None or not order.decided_at <= now <= risk.expires_at:
        reason = "Risk approval expired or decision clock is invalid"
    elif order.mode != rules.mode or order.symbol not in rules.symbols or order.side not in rules.sides:
        reason = "Order outside independent compliance rules"
    elif order.quantity > rules.max_quantity:
        reason = "Order quantity exceeds compliance limit"
    return PaperComplianceApproval(
        order_ref=order_ref,
        risk_ref=risk_ref,
        rules_version=rules.version,
        decision=ComplianceDecision(
            risk_decision_ref=risk_ref,
            cleared=reason is None,
            reason=reason or "Cleared by offline paper rules",
            rules_checked=("approved_risk", "expiry", "mode", "symbol", "side", "quantity"),
        ),
    )
