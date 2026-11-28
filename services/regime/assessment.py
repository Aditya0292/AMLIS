"""Combine the volatility filter with event context and reconstruction error."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from libs.common.pit import assert_point_in_time
from libs.contracts import RegimeState
from libs.contracts.models import CalendarObservation
from services.regime.hmm import ReturnObservation, VolatilityHMM
from services.regime.shock import ShockAutoencoder


@dataclass(frozen=True)
class RegimeReading:
    state: RegimeState
    scheduled_releases: tuple[str, ...]
    unscheduled_events: tuple[str, ...]
    market_anomaly: bool


def assess(
    hmm: VolatilityHMM,
    detector: ShockAutoencoder,
    returns: tuple[ReturnObservation, ...],
    calendar: Callable[[datetime], tuple[CalendarObservation, ...]],
    previous: datetime,
    cutoff: datetime,
) -> RegimeReading:
    if previous.utcoffset() is None or cutoff.utcoffset() is None or previous >= cutoff:
        raise ValueError("Expected increasing, timezone-aware decision times")
    prior = calendar(previous)
    current = calendar(cutoff)
    for item in prior:
        assert_point_in_time(item.knowable_at, previous)
    for item in current:
        assert_point_in_time(item.knowable_at, cutoff)
    settled = {item.event_id for item in prior if item.actual is not None}
    released = tuple(
        item
        for item in current
        if item.actual is not None and previous < item.knowable_at and item.event_id not in settled
    )
    scheduled = tuple(sorted(item.event_id for item in released if item.scheduled))
    unscheduled = tuple(sorted(item.event_id for item in released if not item.scheduled))
    anomaly = detector.score(returns, cutoff)
    return RegimeReading(
        state=RegimeState(
            timestamp=cutoff,
            regime_probs=hmm.filter(returns, cutoff),
            shock_flag=anomaly.flagged or bool(unscheduled),
            shock_magnitude=anomaly.magnitude,
        ),
        scheduled_releases=scheduled,
        unscheduled_events=unscheduled,
        market_anomaly=anomaly.flagged,
    )
