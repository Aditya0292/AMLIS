"""Gym-style offline replay with risk-owned actions and frozen counterfactuals."""

from dataclasses import dataclass
from datetime import datetime
from math import isfinite

from pydantic import Field, FiniteFloat, model_validator

from libs.contracts import CoordinationMode
from libs.contracts.models import Frozen, _UtcTimestamp
from services.rl_controller.reward import RewardTerms


class ArmOutcome(Frozen):
    mode: CoordinationMode
    long: bool
    microusd: int = Field(ge=0)


class ReplayFrame(Frozen):
    decision: _UtcTimestamp
    maturity: _UtcTimestamp
    regime: int = Field(ge=0, le=2)
    shock_onset: bool
    approved: bool
    entry: FiniteFloat = Field(gt=0)
    exit: FiniteFloat = Field(gt=0)
    outcomes: tuple[ArmOutcome, ...]

    @model_validator(mode="after")
    def check_maturity(self) -> "ReplayFrame":
        if self.maturity <= self.decision:
            raise ValueError("A replay outcome must settle after its decision")
        if len({x.mode for x in self.outcomes}) != len(self.outcomes):
            raise ValueError("Duplicate counterfactual mode")
        return self


@dataclass(frozen=True)
class Result:
    growth: float
    reward: float
    long: bool
    microusd: int


def state_index(frame: ReplayFrame, held: bool) -> int:
    return (frame.regime * 2 + int(frame.shock_onset)) * 2 + int(held)


class Replay:
    def __init__(
        self, frames: tuple[ReplayFrame, ...], actions: tuple[CoordinationMode, ...], terms: RewardTerms
    ) -> None:
        if (
            not frames
            or not actions
            or len(set(actions)) != len(actions)
            or CoordinationMode.QUANT_ONLY not in actions
        ):
            raise ValueError("Replay requires data and a unique risk-owned allowlist including quant only")
        if any(a.decision >= b.decision for a, b in zip(frames[:-1], frames[1:], strict=True)):
            raise ValueError("Replay decisions must increase")
        for frame in frames:
            if {outcome.mode for outcome in frame.outcomes} != set(actions):
                raise ValueError("Missing or unexpected counterfactual mode")
        if any(not isfinite(f.exit / f.entry) or f.exit / f.entry == 0 for f in frames):
            raise ValueError("Price ratios must be positive and finite")
        self.frames = frames
        self.actions = actions
        self.terms = terms
        self.reset()

    def reset(self) -> int:
        self.index = 0
        self.held = False
        return state_index(self.frames[0], False)

    def transition(self, index: int, held: bool, action: CoordinationMode) -> Result:
        if type(action) is not CoordinationMode or action not in self.actions:
            raise ValueError("Action outside the risk-owned allowlist")
        frame = self.frames[index]
        current = {outcome.mode: outcome for outcome in frame.outcomes}
        quant = current[CoordinationMode.QUANT_ONLY].long and frame.approved
        previous = self.frames[index - 1] if index else None
        quant_held = bool(
            previous
            and previous.approved
            and any(o.mode == CoordinationMode.QUANT_ONLY and o.long for o in previous.outcomes)
        )
        selected = current[action]
        long = selected.long and frame.approved
        cost = selected.microusd if frame.approved else 0
        final = index == len(self.frames) - 1
        growth = self.terms.net_log(held, long, frame.entry, frame.exit, final)
        benchmark = self.terms.net_log(quant_held, quant, frame.entry, frame.exit, final)
        return Result(growth, self.terms.composite(growth, benchmark, cost), long, cost)

    def step(self, action: CoordinationMode) -> tuple[int | None, Result, bool]:
        if self.index >= len(self.frames):
            raise ValueError("Replay episode is finished")
        result = self.transition(self.index, self.held, action)
        self.index += 1
        self.held = result.long
        done = self.index == len(self.frames)
        return (None if done else state_index(self.frames[self.index], self.held)), result, done

    def require_training_scope(self, boundary: datetime) -> None:
        if boundary.utcoffset() is None or any(frame.maturity >= boundary for frame in self.frames):
            raise ValueError("Training received an outcome on or after its boundary")
