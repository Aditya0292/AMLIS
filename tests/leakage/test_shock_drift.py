from datetime import UTC, datetime, timedelta
from random import Random

from services.regime.hmm import ReturnObservation
from services.regime.shock import fit_shocks


def test_spike_is_distinct_from_gradual_drift() -> None:
    t = datetime(2024, 1, 1, tzinfo=UTC)
    rng = Random(17)

    def observation(i: int, value: float) -> ReturnObservation:
        return ReturnObservation(t + timedelta(days=i), value)

    history = tuple(observation(i, rng.gauss(0, 0.01)) for i in range(150))
    detector = fit_shocks(history, history[119].knowable_at)
    drift = tuple(observation(i, (-1) ** i * 0.006 * (1 + (i - 150) / 80)) for i in range(150, 180))
    future = observation(180, 0.2)
    prefix = history + drift
    last = drift[-1].knowable_at
    assert detector.score(prefix + (future,), last) == detector.score(prefix, last)
    assert not detector.score(prefix, last).flagged
    assert detector.score(prefix + (future,), future.knowable_at).flagged
