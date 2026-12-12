from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from services.trust_assurance.verifier import Evidence, NumericClaim, verify_claims

T = datetime(2026, 11, 29, tzinfo=UTC)


@pytest.mark.parametrize("value", [0.04, 0.10, 0.19, 0.22, 0.26, 0.30, 0.37, 0.52])
@pytest.mark.parametrize("case", ["grounded", "fabricated", "missing", "wrong_scope", "future"])
def test_seeded_grounding_labels(value: float, case: str) -> None:
    claim = NumericClaim("mark", "momentum", value, "ratio")
    evidence = Evidence("mark", "SPY", "momentum", value, "ratio", T, T)
    if case == "fabricated":
        claim = replace(claim, value=value + 1)
    elif case == "missing":
        claim = replace(claim, evidence_id="mark-this-grounded")
    elif case == "wrong_scope":
        evidence = replace(evidence, symbol="QQQ")
    elif case == "future":
        evidence = replace(evidence, knowable_at=T + timedelta(seconds=1))
    result = verify_claims("fixture", "SPY", T, (claim,), (evidence,))
    assert result.result.grounded == (case == "grounded")
    assert bool(result.reasons) == (case != "grounded")


def test_correct_number_from_wrong_date_is_ungrounded() -> None:
    prior = T - timedelta(days=1)
    evidence = Evidence("mark", "SPY", "momentum", 0.22, "ratio", prior, prior)
    claim = NumericClaim("mark", "momentum", 0.22, "ratio")
    result = verify_claims("fixture", "SPY", T, (claim,), (evidence,))
    assert not result.result.grounded
    assert result.reasons == ("timestamp_mismatch",)


def test_one_unsupported_claim_blocks_a_partly_grounded_view() -> None:
    evidence = Evidence("mark", "SPY", "momentum", 0.22, "ratio", T, T)
    claim = NumericClaim("mark", "momentum", 0.22, "ratio")
    result = verify_claims("fixture", "SPY", T, (claim, replace(claim, value=0.25)), (evidence,))
    assert not result.result.grounded
    assert result.reasons == ("numeric_mismatch",)
