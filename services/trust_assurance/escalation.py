"""Advisory escalation. Risk and compliance retain execution authority."""

from dataclasses import dataclass
from typing import Literal

from services.trust_assurance.stress import StressResult


@dataclass(frozen=True)
class Escalation:
    level: Literal["clear", "flag", "reduce", "halt"]
    size_bps: int
    triggers: tuple[str, ...]


def escalate(*, grounded: bool, integrity_ok: bool, stress: tuple[StressResult, ...]) -> Escalation:
    vetoes = tuple(
        trigger for trigger, ok in (("ungrounded", grounded), ("integrity", integrity_ok)) if not ok
    )
    if vetoes:
        return Escalation("halt", 0, vetoes)
    breakers = tuple(result.scenario for result in stress if result.breaks_view)
    if len(breakers) >= 2:
        return Escalation("reduce", 5000, breakers)
    if breakers:
        return Escalation("flag", 10000, breakers)
    return Escalation("clear", 10000, ())
