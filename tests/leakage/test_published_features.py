from datetime import UTC, datetime, timedelta

from libs.contracts import PublishedIndicator
from services.feature_plane.published import published_features


def test_nav_revision_and_sentiment_availability() -> None:
    t = datetime(2026, 1, 5, tzinfo=UTC)
    d = timedelta(days=1)
    nav = PublishedIndicator(symbol="SPY", kind="nav_per_share", timestamp=t, knowable_at=t, value=100)
    score = PublishedIndicator(
        symbol="SPY", kind="sentiment_score", timestamp=t, knowable_at=t + d, value=-0.5
    )
    inputs = (score, nav.model_copy(update={"knowable_at": t + d, "value": 101.0}), nav)
    assert [f.value for f in published_features(inputs, "SPY", t, d)] == [100]
    assert [f.value for f in published_features(inputs, "SPY", t + d, d)] == [101, -0.5]
    assert published_features(inputs, "SPY", t + 2 * d, d) == ()
