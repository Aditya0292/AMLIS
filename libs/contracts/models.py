"""Published, versioned contracts between services (see docs/guides/contracts.md).

All models are frozen and reject unknown fields. Changing a field is a breaking
change: bump CONTRACT_VERSION and get both Vedant and Aditya to approve.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    PlainSerializer,
    StringConstraints,
    model_validator,
)

CONTRACT_VERSION = "0.7.0"


def _normalize_utc(timestamp: datetime) -> datetime:
    try:
        return timestamp.astimezone(UTC)
    except OverflowError as error:
        raise ValueError("timestamp is outside the supported UTC range") from error


_UtcTimestamp = Annotated[datetime, AwareDatetime(), AfterValidator(_normalize_utc)]
_Probability = Annotated[FiniteFloat, Field(ge=0.0, le=1.0)]


@dataclass(frozen=True, slots=True, eq=False)
class _FrozenRoutingValues(Mapping[str, float]):
    """Keep a snapshot of the supplied mapping without exposing mutable storage."""

    _entries: tuple[tuple[str, float], ...]

    def __getitem__(self, key: str) -> float:
        for name, value in self._entries:
            if name == key:
                return value
        raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        return (key for key, _ in self._entries)

    def __len__(self) -> int:
        return len(self._entries)


def _freeze_routing_values(values: Mapping[str, float]) -> Mapping[str, float]:
    return _FrozenRoutingValues(tuple(values.items()))


_RoutingValues = Annotated[
    Mapping[str, FiniteFloat],
    AfterValidator(_freeze_routing_values),
    PlainSerializer(dict, return_type=dict[str, float]),
]


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Direction(StrEnum):
    LONG = "long"
    SHORT = "short"
    FLAT = "flat"


class CoordinationMode(StrEnum):
    QUANT_ONLY = "quant_only"
    QUANT_PLUS_ONE_LLM = "quant_plus_one_llm"
    FULL_DEBATE = "full_debate"
    FRONTIER_REVIEW = "frontier_review"


class OHLCVBar(Frozen):
    """A completed market bar and the time it became available for decisions."""

    symbol: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    timestamp: _UtcTimestamp  # bar close time
    knowable_at: _UtcTimestamp
    open: FiniteFloat = Field(gt=0.0)
    high: FiniteFloat = Field(gt=0.0)
    low: FiniteFloat = Field(gt=0.0)
    close: FiniteFloat = Field(gt=0.0)
    volume: FiniteFloat = Field(ge=0.0)

    @model_validator(mode="after")
    def _validate_bar(self) -> OHLCVBar:
        if not self.low <= min(self.open, self.close) <= max(self.open, self.close) <= self.high:
            raise ValueError("open and close must be between low and high")
        if self.knowable_at < self.timestamp:
            raise ValueError("knowable_at must be at or after the bar close")
        return self


class RegimeState(Frozen):
    timestamp: _UtcTimestamp
    regime_probs: tuple[_Probability, _Probability, _Probability]  # low_vol, transitional, high_vol
    shock_flag: bool
    shock_magnitude: float = Field(ge=0.0)

    @model_validator(mode="after")
    def _probs_sum_to_one(self) -> RegimeState:
        if abs(sum(self.regime_probs) - 1.0) > 1e-6:
            raise ValueError("regime_probs must sum to 1")
        return self


class ModelPrediction(Frozen):
    source: str
    timestamp: _UtcTimestamp
    direction: Direction
    confidence: _Probability
    features_used: tuple[str, ...]
    abstain: bool = False


class RoutingAction(Frozen):
    regime_state_ref: str
    coordination_mode: CoordinationMode
    signal_weights: _RoutingValues
    threshold_adjustments: _RoutingValues
    policy_version: str


class KnowledgeRef(Frozen):
    bundle_id: str
    type: str
    version: str
    path: str


class VerifierResult(Frozen):
    prediction_ref: str
    grounded: bool
    confidence: _Probability


class RiskDecision(Frozen):
    prediction_ref: str
    routing_ref: str
    position_size: float = Field(ge=0.0)
    approved: bool
    reason: str
    limits_checked: tuple[str, ...]


class ComplianceDecision(Frozen):
    risk_decision_ref: str
    cleared: bool
    reason: str
    rules_checked: tuple[str, ...]


class LedgerEntry(Frozen):
    decision_hash: str
    inputs_hash: str
    timestamp: _UtcTimestamp
    rationale: str
    outcome: str | None = None  # nullable until resolved


class CalendarObservation(Frozen):
    """One published vintage of an event, including its pre-release schedule."""

    event_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    kind: Literal["CPI", "NFP", "RATE"]
    event_time: _UtcTimestamp
    knowable_at: _UtcTimestamp
    consensus: FiniteFloat | None = None
    actual: FiniteFloat | None = None
    scheduled: bool

    @model_validator(mode="after")
    def _validate_release(self) -> CalendarObservation:
        if self.actual is not None and self.knowable_at < self.event_time:
            raise ValueError("Actual value cannot precede the event")
        return self


class FeatureValue(Frozen):
    symbol: str = Field(min_length=1)
    name: str = Field(min_length=1)
    knowable_at: _UtcTimestamp
    value: FiniteFloat | bool


class PublishedIndicator(Frozen):
    """Externally supplied ETF NAV or scored sentiment, with publication vintage."""

    symbol: str = Field(min_length=1)
    kind: Literal["nav_per_share", "sentiment_score"]
    timestamp: _UtcTimestamp
    knowable_at: _UtcTimestamp
    value: FiniteFloat

    @model_validator(mode="after")
    def _validate_indicator(self) -> PublishedIndicator:
        if self.timestamp > self.knowable_at:
            raise ValueError("Indicator cannot precede its measurement")
        if self.kind == "nav_per_share" and self.value <= 0:
            raise ValueError("NAV must be positive")
        if self.kind == "sentiment_score" and abs(self.value) > 1:
            raise ValueError("Sentiment outside [-1,1]")
        return self


class ResearchEvidence(Frozen):
    evidence_id: str = Field(min_length=1, max_length=128)
    source: str = Field(min_length=1, max_length=256)
    knowable_at: _UtcTimestamp
    text: str = Field(min_length=1, max_length=2048)


class AnalystReport(Frozen):
    role: str = Field(min_length=1, max_length=64)
    stance: Literal["bull", "bear", "neutral"]
    rationale: str = Field(min_length=1, max_length=1024)
    citations: tuple[str, ...] = Field(max_length=16)


class LLMCallRecord(Frozen):
    call_id: str
    timestamp: _UtcTimestamp
    provider: str
    model: str
    prompt_hash: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cost_microusd: int = Field(ge=0)
    elapsed_ms: int = Field(ge=0)
    price_version: str
    status: Literal["started", "valid", "cached", "invalid", "unavailable", "over_limit", "denied"]
