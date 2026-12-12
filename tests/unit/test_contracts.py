from datetime import UTC, datetime, timedelta, timezone
from operator import setitem

import pytest
from pydantic import ValidationError

from libs.contracts import (
    ComplianceDecision,
    CoordinationMode,
    Direction,
    KnowledgeRef,
    LedgerEntry,
    ModelPrediction,
    OHLCVBar,
    RegimeState,
    RiskDecision,
    RoutingAction,
    VerifierResult,
)

NOW = datetime(2026, 1, 5, tzinfo=UTC)


def test_regime_probs_must_sum_to_one() -> None:
    RegimeState(timestamp=NOW, regime_probs=(0.5, 0.3, 0.2), shock_flag=False, shock_magnitude=0.0)
    with pytest.raises(ValidationError):
        RegimeState(timestamp=NOW, regime_probs=(0.5, 0.5, 0.5), shock_flag=False, shock_magnitude=0.0)


def test_prediction_is_frozen_and_rejects_unknown_fields() -> None:
    p = ModelPrediction(
        source="gbt", timestamp=NOW, direction=Direction.LONG, confidence=0.6, features_used=("rsi",)
    )
    with pytest.raises(ValidationError):
        p.confidence = 0.9  # type: ignore[misc]
    with pytest.raises(ValidationError):
        ModelPrediction(
            source="x", timestamp=NOW, direction=Direction.FLAT, confidence=0.5, features_used=(), surprise=1
        )  # type: ignore[call-arg]


@pytest.mark.parametrize("invalid_probability", [float("nan"), float("inf"), -0.1, 1.1])
def test_regime_probabilities_are_finite_and_bounded(invalid_probability: float) -> None:
    with pytest.raises(ValidationError, match="regime_probs"):
        RegimeState(
            timestamp=NOW,
            regime_probs=(0.6, invalid_probability, 0.4 - invalid_probability),
            shock_flag=False,
            shock_magnitude=0.0,
        )


def test_prediction_timestamp_requires_timezone_and_normalizes_to_utc() -> None:
    offset = timezone(timedelta(hours=5, minutes=30))
    local_time = NOW.astimezone(offset)

    def prediction(timestamp: datetime) -> ModelPrediction:
        return ModelPrediction(
            source="gbt", timestamp=timestamp, direction=Direction.FLAT, confidence=0.5, features_used=()
        )

    result = prediction(local_time)
    assert result.timestamp == NOW
    assert result.timestamp.tzinfo is UTC
    with pytest.raises(ValidationError, match="timezone"):
        prediction(local_time.replace(tzinfo=None))


def test_routing_values_are_immutable_and_preserve_the_json_object_shape() -> None:
    weights = {"quant": 0.75, "research": 0.25}
    routing = RoutingAction(
        regime_state_ref="regime",
        coordination_mode=CoordinationMode.QUANT_PLUS_ONE_LLM,
        signal_weights=weights,
        threshold_adjustments={"confidence": -0.05},
        policy_version="static",
    )
    weights["quant"] = 0.0

    with pytest.raises(TypeError):
        setitem(routing.signal_weights, "quant", 0.0)
    with pytest.raises(TypeError):
        setitem(routing.threshold_adjustments, "confidence", 0.0)

    assert routing.signal_weights["quant"] == 0.75
    assert routing.model_dump(mode="json")["signal_weights"] == {"quant": 0.75, "research": 0.25}
    assert RoutingAction.model_validate_json(routing.model_dump_json()) == routing
    assert routing.model_copy(deep=True) == routing


@pytest.fixture
def bar_payload() -> dict[str, object]:
    return {
        "symbol": "SPY",
        "timestamp": NOW,
        "knowable_at": NOW + timedelta(minutes=1),
        "open": 100.0,
        "high": 102.0,
        "low": 99.0,
        "close": 101.0,
        "volume": 250.0,
    }


def test_market_bar_distinguishes_close_from_availability(bar_payload: dict[str, object]) -> None:
    bar = OHLCVBar.model_validate(bar_payload)

    assert bar.timestamp == NOW
    assert bar.knowable_at == NOW + timedelta(minutes=1)
    assert OHLCVBar.model_validate_json(bar.model_dump_json()) == bar
    assert OHLCVBar.model_validate(bar_payload | {"knowable_at": NOW}).knowable_at == NOW


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"knowable_at": NOW - timedelta(microseconds=1)}, "at or after the bar close"),
        ({"timestamp": NOW.replace(tzinfo=None)}, "timezone"),
        ({"knowable_at": NOW.replace(tzinfo=None)}, "timezone"),
        ({"high": 100.0}, "between low and high"),
        ({"low": 101.5}, "between low and high"),
        ({"open": float("inf")}, "finite"),
        ({"close": 0.0}, "greater than 0"),
        ({"volume": -1.0}, "greater than or equal to 0"),
    ],
)
def test_market_bar_rejects_invalid_input(
    bar_payload: dict[str, object], changes: dict[str, object], error: str
) -> None:
    with pytest.raises(ValidationError, match=error):
        OHLCVBar.model_validate(bar_payload | changes)


@pytest.mark.parametrize(
    ("contract", "field"),
    [
        (KnowledgeRef(bundle_id="bundle", type="entity", version="1", path="entity.md"), "version"),
        (VerifierResult(prediction_ref="prediction", grounded=True, confidence=0.8), "grounded"),
        (
            RiskDecision(
                prediction_ref="prediction",
                routing_ref="routing",
                position_size=0.0,
                approved=False,
                reason="Exposure limit",
                limits_checked=("exposure",),
            ),
            "approved",
        ),
        (
            ComplianceDecision(
                risk_decision_ref="risk", cleared=False, reason="Risk rejected", rules_checked=("approval",)
            ),
            "cleared",
        ),
        (
            LedgerEntry(decision_hash="decision", inputs_hash="inputs", timestamp=NOW, rationale="Abstain"),
            "rationale",
        ),
    ],
)
def test_shared_contracts_round_trip_and_reject_mutation_or_unknown_fields(
    contract: KnowledgeRef | VerifierResult | RiskDecision | ComplianceDecision | LedgerEntry,
    field: str,
) -> None:
    model = type(contract)
    assert model.model_validate_json(contract.model_dump_json()) == contract
    with pytest.raises(ValidationError, match="frozen"):
        setattr(contract, field, getattr(contract, field))
    with pytest.raises(ValidationError, match="Extra inputs"):
        model.model_validate(contract.model_dump() | {"unexpected": True})
