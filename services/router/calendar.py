"""Plan read-only prefetch from a point-in-time calendar snapshot."""

from datetime import datetime, timedelta

from libs.common.pit import assert_point_in_time
from libs.contracts import CalendarObservation
from libs.contracts.models import Frozen, _UtcTimestamp


class PrefetchTarget(Frozen):
    event_id: str
    kind: str
    event_time: _UtcTimestamp
    knowable_at: _UtcTimestamp


def scheduled_prefetch(
    events: tuple[CalendarObservation, ...], cutoff: datetime, lead: timedelta
) -> tuple[PrefetchTarget, ...]:
    """Return already-announced schedules in (cutoff, cutoff + lead]."""
    if cutoff.utcoffset() is None or lead <= timedelta(0):
        raise ValueError("Prefetch requires an aware cutoff and positive lead time")
    end = cutoff + lead
    ids: set[str] = set()
    targets = []
    for event in events:
        assert_point_in_time(event.knowable_at, cutoff)
        if event.event_id in ids:
            raise ValueError("Calendar snapshot contains more than one vintage per event")
        ids.add(event.event_id)
        if event.scheduled and event.actual is None and cutoff < event.event_time <= end:
            targets.append(
                PrefetchTarget(
                    event_id=event.event_id,
                    kind=event.kind,
                    event_time=event.event_time,
                    knowable_at=event.knowable_at,
                )
            )
    return tuple(sorted(targets, key=lambda target: (target.event_time, target.event_id)))
