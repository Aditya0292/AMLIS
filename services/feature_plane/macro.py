"""Macro surprises use forecasts published strictly before the scheduled release."""

from collections.abc import Callable
from datetime import datetime, timedelta

from libs.contracts import CalendarObservation, FeatureValue


def macro_features(
    calendar_as_of: Callable[[datetime], tuple[CalendarObservation, ...]],
    symbol: str,
    previous_decision: datetime,
    decision: datetime,
) -> tuple[FeatureValue, ...]:
    if previous_decision.utcoffset() is None or decision.utcoffset() is None or previous_decision >= decision:
        raise ValueError("Expected an increasing timezone-aware decision interval")
    events = calendar_as_of(decision)
    released = [e for e in events if previous_decision < e.knowable_at <= decision and e.actual is not None]
    result = [
        FeatureValue(
            symbol=symbol,
            name="macro_shock_flag",
            knowable_at=decision,
            value=any(not e.scheduled for e in released),
        )
    ]
    cpi = sorted(
        (e for e in released if e.kind == "CPI"), key=lambda e: (e.event_time, e.knowable_at, e.event_id)
    )
    if cpi:
        event = cpi[-1]
        cutoff = event.event_time - timedelta(microseconds=1)
        forecasts = calendar_as_of(cutoff)
        forecast = next(
            (e.consensus for e in forecasts if e.event_id == event.event_id and e.knowable_at <= cutoff), None
        )
        if forecast is not None and event.actual is not None:
            result.append(
                FeatureValue(
                    symbol=symbol,
                    name="macro_surprise_cpi",
                    knowable_at=decision,
                    value=event.actual - forecast,
                )
            )
    return tuple(result)
