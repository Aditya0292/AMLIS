from libs.contracts import Direction
from services.trust_assurance.escalation import escalate
from services.trust_assurance.stress import challenge


def test_escalation_triggers_are_ordered_and_bounded() -> None:
    for probability, level, cap in ((0.9, "clear", 10000), (0.67, "flag", 10000), (0.62, "reduce", 5000)):
        result = escalate(grounded=True, integrity_ok=True, stress=challenge(probability, Direction.LONG))
        assert (result.level, result.size_bps) == (level, cap)
        assert bool(result.triggers) == (level != "clear")
    halted = escalate(grounded=False, integrity_ok=False, stress=challenge(0.99, Direction.LONG))
    assert (halted.level, halted.size_bps, halted.triggers) == ("halt", 0, ("ungrounded", "integrity"))
