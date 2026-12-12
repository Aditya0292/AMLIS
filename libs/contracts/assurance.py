"""Typed advisory record consumed by the trusted paper application."""

from typing import Literal

from pydantic import Field, model_validator

from libs.contracts.models import Direction, Frozen, _Probability, _UtcTimestamp


class AssuranceDecision(Frozen):
    prediction_ref: str = Field(pattern=r"^[0-9a-f]{64}$")
    symbol: str
    timestamp: _UtcTimestamp
    direction: Direction
    probability_up: _Probability
    lower: _Probability
    upper: _Probability
    abstain: bool
    reasons: tuple[str, ...]
    level: Literal["clear", "flag", "reduce", "halt"]
    size_bps: int = Field(ge=0, le=10000)
    breaking_scenarios: tuple[str, ...]
    rationale: str = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def validate_decision(self) -> "AssuranceDecision":
        if not self.lower <= self.probability_up <= self.upper:
            raise ValueError("Calibration interval must contain the estimate")
        if self.abstain != (self.direction == Direction.FLAT) or self.abstain != (self.size_bps == 0):
            raise ValueError("Abstention requires a flat direction and zero size")
        if self.level == "halt" and not self.abstain:
            raise ValueError("A halted decision must abstain")
        return self
