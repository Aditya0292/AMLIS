"""Compose advisory controls before the paper gate evaluates a consideration."""

import json
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from apps.cli.paper import open_desk
from libs.contracts import Direction
from libs.contracts.assurance import AssuranceDecision
from libs.contracts.paper import PaperOrder, PaperOutcome, PaperQuote, content_hash
from services.calibration.advisory import classify
from services.calibration.reliability import CalibrationSample, Reliability, Signal, blend, fit_reliability
from services.ledger.audit import AuditLedger
from services.trust_assurance.escalation import escalate
from services.trust_assurance.rationale import rationale
from services.trust_assurance.stress import challenge
from services.trust_assurance.verifier import Evidence, NumericClaim, verify_claims


def submit_assured(
    path: Path,
    order: PaperOrder,
    quote: PaperQuote,
    signals: tuple[Signal, ...],
    calibration: Reliability,
    claims: tuple[NumericClaim, ...],
    trace: tuple[Evidence, ...],
    clock: Callable[[], datetime],
) -> PaperOutcome:
    order = PaperOrder.model_validate(order.model_dump())
    quote = PaperQuote.model_validate(quote.model_dump())
    cutoff = order.decided_at
    verification = verify_claims(content_hash(order), order.symbol, cutoff, claims, trace)
    score = blend(signals, cutoff)
    estimate = calibration.estimate(score, cutoff)
    spread = max(s.probability_up for s in signals) - min(s.probability_up for s in signals)
    integrity = quote.symbol == order.symbol and quote.event_time <= quote.knowable_at <= cutoff
    advisory = classify(
        estimate, grounded=verification.result.grounded, integrity_ok=integrity, disagreement=spread
    )
    stress = challenge(estimate.probability, advisory.direction)
    escalation = escalate(grounded=verification.result.grounded, integrity_ok=integrity, stress=stress)
    expected = Direction.LONG if order.side == "buy" else Direction.SHORT
    size = order.quantity * escalation.size_bps // 10000
    allowed = (
        not advisory.abstain and advisory.direction == expected and size > 0 and escalation.level != "halt"
    )
    direction = advisory.direction if allowed else Direction.FLAT
    reasons = advisory.reasons
    if not allowed and not advisory.abstain:
        reasons += ("order_direction_or_size",)
    try:
        explanation = rationale(direction, estimate.lower, estimate.upper, reasons, escalation)
    except ValueError:
        allowed = False
        direction = Direction.FLAT
        reasons += ("rationale_unavailable",)
        explanation = "Abstain | rationale unavailable"
    decision = AssuranceDecision(
        prediction_ref=content_hash(order),
        symbol=order.symbol,
        timestamp=cutoff,
        direction=direction,
        probability_up=estimate.probability,
        lower=estimate.lower,
        upper=estimate.upper,
        abstain=not allowed,
        reasons=reasons,
        level=escalation.level,
        size_bps=escalation.size_bps if allowed else 0,
        breaking_scenarios=tuple(s.scenario for s in stress if s.breaks_view),
        rationale=explanation,
    )
    submission = (
        PaperOrder.model_validate(
            order.model_dump() | {"quantity": size, "probability_up": estimate.probability}
        )
        if allowed
        else None
    )
    desk = open_desk(path, clock) if submission else None
    ledger = AuditLedger(path)
    ledger.verify()
    receipt = ledger.append(
        json.dumps(
            {
                "kind": "paper_assurance",
                "request_id": order.request_id,
                "quote_ref": content_hash(quote),
                "submission_ref": content_hash(submission) if submission else None,
                "decision": decision.model_dump(mode="json"),
                "verification": verification.result.model_dump(mode="json"),
                "verification_reasons": verification.reasons,
                "rationale": decision.rationale,
            },
            sort_keys=True,
        )
    )
    if desk is None or submission is None:
        return PaperOutcome(request_id=order.request_id, reason=decision.rationale, audit_head=receipt)
    return desk.submit(submission, quote, assurance_ref=receipt)


def assured_fixture(path: Path, order: PaperOrder, quote: PaperQuote, case: str) -> PaperOutcome:
    score, successes = {
        "pass": (0.90, 180),
        "flag": (0.67, 134),
        "reduce": (0.62, 124),
        "abstain": (0.50, 100),
        "halt": (0.90, 180),
    }[case]
    cutoff = order.decided_at
    then = cutoff - timedelta(days=210)
    training = tuple(
        CalibrationSample(score, then + timedelta(days=i), then + timedelta(days=i + 2), i < successes)
        for i in range(200)
    )
    signal = Signal("quant", score, cutoff)
    evidence = Evidence(
        "fixture-mark", order.symbol, "close", float(quote.price_cents), "cents", cutoff, quote.knowable_at
    )
    claim = NumericClaim(
        evidence.evidence_id, evidence.metric, evidence.value + (1 if case == "halt" else 0), evidence.unit
    )
    return submit_assured(
        path,
        order,
        quote,
        (signal,),
        fit_reliability(training, cutoff),
        (claim,),
        (evidence,),
        lambda: cutoff,
    )
