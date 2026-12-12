from datetime import UTC, datetime, timedelta
from random import Random

import pytest

from services.regime.hmm import ReturnObservation, fit_regime


def test_filter_and_fit_are_prefix_invariant() -> None:
    rng = Random(17)
    start = datetime(2024, 1, 1, tzinfo=UTC)
    history = tuple(ReturnObservation(start + timedelta(days=i), rng.gauss(0, 0.01)) for i in range(100))
    fit = fit_regime(history, history[59].knowable_at)
    assert fit == fit_regime(history[:60], history[59].knowable_at)
    assert fit.sigma[0] < fit.sigma[1] < fit.sigma[2]
    decision = history[79].knowable_at
    assert fit.predict(history, decision) == fit.predict(history[:80], decision)
    assert sum(fit.predict(history, decision).regime_probs) == pytest.approx(1)
    with pytest.raises(ValueError, match="postdates"):
        fit.predict(history, history[20].knowable_at)


def test_degenerate_history_falls_back_to_high_volatility() -> None:
    start = datetime(2024, 1, 1, tzinfo=UTC)
    history = tuple(ReturnObservation(start + timedelta(days=i), 0.0) for i in range(40))
    fit = fit_regime(history, history[-1].knowable_at)
    assert fit.status == "conservative"
    assert fit.predict(history, history[-1].knowable_at).regime_probs == (0, 0, 1)
