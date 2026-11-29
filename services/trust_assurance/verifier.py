"""Structured grounding checks with no dependency on reasoning text."""

from dataclasses import dataclass
from datetime import datetime
from math import isclose, isfinite

from libs.contracts import VerifierResult


@dataclass(frozen=True)
class NumericClaim:
    evidence_id: str
    metric: str
    value: float
    unit: str


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    symbol: str
    metric: str
    value: float
    unit: str
    observed_at: datetime
    knowable_at: datetime


@dataclass(frozen=True)
class Verification:
    result: VerifierResult
    reasons: tuple[str, ...]


def verify_claims(
    prediction_ref: str,
    symbol: str,
    decision: datetime,
    claims: tuple[NumericClaim, ...],
    trace: tuple[Evidence, ...],
) -> Verification:
    if decision.utcoffset() is None:
        raise ValueError("Verifier requires an aware decision timestamp")
    mapped = {record.evidence_id: record for record in trace}
    if len(mapped) != len(trace):
        return Verification(
            VerifierResult(prediction_ref=prediction_ref, grounded=False, confidence=0.0),
            ("duplicate_evidence",),
        )
    errors = []
    for claim in claims:
        record = mapped.get(claim.evidence_id)
        if record is None:
            errors.append("missing_trace")
        elif record.symbol != symbol or (record.metric, record.unit) != (claim.metric, claim.unit):
            errors.append("scope_mismatch")
        elif (
            record.observed_at.utcoffset() is None
            or record.knowable_at.utcoffset() is None
            or not record.observed_at <= record.knowable_at <= decision
            or record.observed_at != decision
        ):
            errors.append("timestamp_mismatch")
        elif (
            not isfinite(claim.value)
            or not isfinite(record.value)
            or not isclose(
                claim.value,
                record.value,
                rel_tol=1e-8,
                abs_tol=1e-10,
            )
        ):
            errors.append("numeric_mismatch")
    if not claims:
        errors.append("no_structured_claims")
    checked = (len(claims) - len(errors)) / len(claims) if claims else 0.0
    return Verification(
        VerifierResult(prediction_ref=prediction_ref, grounded=not errors, confidence=max(0.0, checked)),
        tuple(dict.fromkeys(errors)),
    )
