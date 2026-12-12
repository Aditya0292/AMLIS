from datetime import timedelta
from pathlib import Path

from apps.cli.quant import dataset, synthetic_bars
from services.data_plane import PointInTimeStore


def test_labels_follow_execution_and_future_prices_cannot_change_inputs(tmp_path: Path) -> None:
    bars = synthetic_bars()
    marks = [b.timestamp for b in bars]
    store = PointInTimeStore(tmp_path / "bars.db")
    store.append(bars)
    first = dataset(store, marks, "SPY")
    r = first[179]
    assert r.label == int(bars[181].close > bars[180].close)
    # A correction published after the training label and before the stack window.
    corrected = bars[179].model_copy(
        update={"knowable_at": marks[181] + timedelta(seconds=1), "close": bars[179].high, "volume": 12345.0}
    )
    store.append([corrected])
    later = dataset(store, marks, "SPY")
    assert r == later[179]
    assert all(first[i] == later[i] for i in range(50, 180))
