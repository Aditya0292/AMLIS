from datetime import datetime, timedelta

from libs.contracts import FeatureValue, PublishedIndicator


def published_features(
    observations: tuple[PublishedIndicator, ...], symbol: str, decision: datetime, max_age: timedelta
) -> tuple[FeatureValue, ...]:
    if decision.utcoffset() is None or max_age < timedelta(0):
        raise ValueError("Expected an aware decision time and nonnegative maximum age")
    result = []
    for kind in ("nav_per_share", "sentiment_score"):
        visible = [
            o
            for o in observations
            if o.symbol == symbol
            and o.kind == kind
            and o.knowable_at <= decision
            and decision - o.timestamp <= max_age
        ]
        if visible:
            newest = max(visible, key=lambda o: (o.timestamp, o.knowable_at))
            if any(
                (o.timestamp, o.knowable_at) == (newest.timestamp, newest.knowable_at)
                and o.value != newest.value
                for o in visible
            ):
                raise ValueError("Conflicting published indicator vintage")
            result.append(
                FeatureValue(symbol=symbol, name=kind, knowable_at=newest.knowable_at, value=newest.value)
            )
    return tuple(result)
