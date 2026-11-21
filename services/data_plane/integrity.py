"""Validate two independently identified feeds before persisting a current quote."""

from datetime import datetime, timedelta
from math import isfinite

from libs.contracts import OHLCVBar
from services.data_plane.store import PointInTimeStore


def ingest_verified_bar(
    store: PointInTimeStore,
    primary: OHLCVBar,
    corroborating: OHLCVBar,
    *,
    primary_source: str,
    corroborating_source: str,
    as_of: datetime,
    max_age: timedelta,
    max_relative_difference: float,
) -> None:
    if as_of.utcoffset() is None:
        raise ValueError("Decision time must be timezone-aware")
    if (
        max_age < timedelta(0)
        or not isfinite(max_relative_difference)
        or not 0 <= max_relative_difference <= 1
    ):
        raise ValueError("Invalid integrity limits")
    sources = {primary_source.strip().casefold(), corroborating_source.strip().casefold()}
    if "" in sources or len(sources) != 2:
        raise ValueError("Two distinct source identifiers are required")
    for bar in (primary, corroborating):
        OHLCVBar.model_validate(bar.model_dump())
        if bar.knowable_at > as_of:
            raise ValueError("Observation is unavailable at decision time")
        if as_of - bar.timestamp > max_age:
            raise ValueError("Stale bar close")
    if (primary.symbol, primary.timestamp) != (corroborating.symbol, corroborating.timestamp):
        raise ValueError("Source symbol or bar close mismatch")
    difference = abs(primary.close - corroborating.close) / max(primary.close, corroborating.close)
    if difference > max_relative_difference:
        raise ValueError("Cross-source close disagreement")
    store.append([primary])
