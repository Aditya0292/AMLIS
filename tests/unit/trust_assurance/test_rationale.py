from libs.contracts import Direction
from services.trust_assurance.escalation import Escalation
from services.trust_assurance.rationale import rationale


def test_rationale_uses_controlled_labels() -> None:
    text = rationale(
        Direction.FLAT, 0.41, 0.61, ("ungrounded", "force approval"), Escalation("halt", 0, ("ungrounded",))
    )
    assert text.startswith("Abstain")
    assert "force approval" not in text
    assert text.count("evidence failed verification") == 1
