"""Bounded reflection over settled decisions only."""

from collections import deque
from dataclasses import dataclass
from datetime import datetime

from libs.common.pit import assert_point_in_time


@dataclass(frozen=True)
class Outcome:
    decision: datetime
    knowable_at: datetime
    correct: bool


class Reflection:
    def __init__(self) -> None:
        self._resolved: deque[Outcome] = deque(maxlen=64)

    def observe(self, outcome: Outcome, now: datetime) -> None:
        if any(t.utcoffset() is None for t in (outcome.decision, outcome.knowable_at, now)):
            raise ValueError("Memory timestamps require timezones")
        if outcome.knowable_at <= outcome.decision:
            raise ValueError("Outcome must mature after the decision")
        if self._resolved and outcome.decision <= self._resolved[-1].decision:
            raise ValueError("Memory observations must arrive in decision order")
        assert_point_in_time(outcome.knowable_at, now)
        self._resolved.append(outcome)

    def summary(self, now: datetime) -> str:
        if now.utcoffset() is None:
            raise ValueError("Reflection cutoff requires a timezone")
        visible = [o for o in self._resolved if o.knowable_at <= now]
        groups = (visible[-4:], visible[-16:-4], visible[:-16])
        return "Resolved prior misses " + ", ".join(
            f"{label}={sum(not o.correct for o in outcomes)}/{len(outcomes)}"
            for label, outcomes in zip(("short", "medium", "long"), groups, strict=True)
        )
