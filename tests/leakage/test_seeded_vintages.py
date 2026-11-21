from datetime import UTC, datetime, timedelta
from pathlib import Path
from random import Random

from libs.contracts import OHLCVBar
from services.data_plane import PointInTimeStore


def test_seeded_replays_match_independent_vintage_selection(tmp_path: Path) -> None:
    rng = Random(711)
    t = datetime(2026, 1, 1, tzinfo=UTC)
    observations = []
    for i in range(100):
        close = t + timedelta(minutes=i)
        for lag in sorted(rng.sample(range(15), 3)):
            value = 100 + i + lag / 100
            observations.append(
                OHLCVBar(
                    symbol="SPY",
                    timestamp=close,
                    knowable_at=close + timedelta(minutes=lag),
                    open=value,
                    high=value,
                    low=value,
                    close=value,
                    volume=1,
                )
            )
    rng.shuffle(observations)
    store = PointInTimeStore(tmp_path / "vintages.db")
    store.append(observations)
    for step in range(115):
        cutoff = t + timedelta(minutes=step)
        visible = {}
        for bar in sorted(observations, key=lambda b: b.knowable_at):
            if bar.knowable_at <= cutoff:
                visible[bar.timestamp] = bar
        assert store.as_of("SPY", cutoff) == tuple(visible[key] for key in sorted(visible))
