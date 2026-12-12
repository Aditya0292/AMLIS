from datetime import UTC, datetime, timedelta

import pytest

from libs.common.pit import LookAheadError
from services.llm_research.reflection import Outcome, Reflection


def test_reflection_excludes_unsettled_outcomes() -> None:
    memory = Reflection()
    t = datetime(2026, 1, 1, tzinfo=UTC)
    maturity = t + timedelta(days=2)
    outcome = Outcome(t, maturity, correct=False)
    with pytest.raises(LookAheadError):
        memory.observe(outcome, t)
    memory.observe(outcome, maturity)
    assert "short=0/0" in memory.summary(t)
    assert "short=1/1" in memory.summary(maturity)
