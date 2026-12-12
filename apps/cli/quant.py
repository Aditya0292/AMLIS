"""Tier 1 orchestration. All service composition lives in apps."""

import csv
import hashlib
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import exp, log
from pathlib import Path
from random import Random

from libs.common.model_registry import ModelRegistry
from libs.contracts import Direction, OHLCVBar
from services.data_plane import PointInTimeStore
from services.evaluation.positions import score_positions
from services.feature_plane.technical import technical_features
from services.quant_ensemble.sequence import TemporalModel, fit_temporal
from services.quant_ensemble.stacking import Blender, calibration_metrics, fit_logistic
from services.quant_ensemble.trees import FEATURES, Artifact, BoostedTrees, fit_trees

SYNTHETIC_SOURCE = "synthetic seed 17"


class Bundle(Artifact):
    protocol: str
    symbol: str
    train_through: datetime
    calibration_through: datetime
    training_data_sha256: str
    device: str
    features: tuple[str, ...]
    tree: BoostedTrees
    temporal: TemporalModel
    blender: Blender


@dataclass(frozen=True)
class Row:
    decision: datetime
    features: tuple[float, ...]
    history: tuple[float, ...]
    momentum: bool
    label: int
    entry: float
    exit: float


def synthetic_bars(seed: int = 17, start: datetime | None = None) -> tuple[OHLCVBar, ...]:
    rng = Random(seed)
    ts = start if start is not None else datetime(2024, 1, 2, 21, tzinfo=UTC)
    bars: list[OHLCVBar] = []
    price = 100.0
    while len(bars) < 360:
        if ts.weekday() < 5:
            close = price * exp(rng.gauss(0.0001, 0.012))
            bars.append(
                OHLCVBar(
                    symbol="SPY",
                    timestamp=ts,
                    knowable_at=ts,
                    open=price,
                    high=max(price, close),
                    low=min(price, close),
                    close=close,
                    volume=1000,
                )
            )
            price = close
        ts += timedelta(days=1)
    return tuple(bars)


def read_bars(path: Path) -> tuple[OHLCVBar, ...]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        header = reader.fieldnames or []
        if len(header) != len(set(header)) or set(header) != set(OHLCVBar.model_fields):
            raise ValueError("CSV columns must match the OHLCVBar contract")
        return tuple(OHLCVBar.model_validate(row) for row in reader)


def bar_snapshot(bars: Iterable[OHLCVBar]) -> bytes:
    return b"\n".join(b.model_dump_json().encode() for b in bars)


def quant_inputs(
    bars: tuple[OHLCVBar, ...],
    symbol: str,
    cutoff: datetime,
) -> tuple[tuple[float, ...], tuple[float, ...], bool]:
    visible = tuple(b for b in bars if b.knowable_at <= cutoff and b.symbol == symbol)
    prices = [b.close for b in visible[-9:]]
    if len(visible) < 50:
        raise ValueError("Quant inference requires 50 visible closing bars")
    f = {v.name: float(v.value) for v in technical_features(visible, symbol, cutoff)}
    features = (
        f["rsi_14"] / 100,
        prices[-1] / f["sma_20"] - 1,
        prices[-1] / f["sma_50"] - 1,
        f["macd_hist"] / prices[-1],
        f["volatility_20"],
    )
    history = tuple(100 * (log(b) - log(a)) for a, b in zip(prices[:-1], prices[1:], strict=True))
    return features, history, prices[-1] > prices[-6]


def dataset(store: PointInTimeStore, marks: list[datetime], symbol: str) -> dict[int, Row]:
    snapshots = {}
    closes = []
    for i, t in enumerate(marks):
        bars = store.as_of(symbol, t)
        if not bars or bars[-1].timestamp != t:
            raise ValueError(f"Benchmark requires an available closing mark at {t.isoformat()}")
        closes.append(bars[-1].close)
        if 50 <= i <= 357:
            snapshots[i] = quant_inputs(bars, symbol, t)
    return {
        i: Row(marks[i], x, h, m, int(closes[i + 2] > closes[i + 1]), closes[i + 1], closes[i + 2])
        for i, (x, h, m) in snapshots.items()
    }


@dataclass(frozen=True)
class BenchmarkResult:
    report: str
    model_sha256: str
    snapshot_sha256: str | None


def benchmark(bars: Iterable[OHLCVBar], registry: ModelRegistry, device: str, source: str) -> str:
    return evaluate_benchmark(bars, registry, device, source).report


def evaluate_benchmark(
    bars: Iterable[OHLCVBar], registry: ModelRegistry, device: str, source: str
) -> BenchmarkResult:
    data = tuple(sorted(bars, key=lambda b: (b.timestamp, b.knowable_at)))
    marks = sorted({b.timestamp for b in data})
    if len(marks) != 360 or {b.symbol for b in data} != {"SPY"}:
        raise ValueError("Tier 1 protocol requires 360 SPY daily close timestamps")
    if len({t.date() for t in marks}) != 360:
        raise ValueError("Expected one closing mark per UTC date")
    with tempfile.TemporaryDirectory() as directory:
        store = PointInTimeStore(Path(directory) / "bars.db")
        store.append(data)
        rows = dataset(store, marks, "SPY")
    train = [rows[i] for i in range(50, 180)]
    tree = fit_trees([r.features for r in train], [r.label for r in train])
    seq = fit_temporal([r.history for r in train], [r.label for r in train], device)

    def base(r: Row) -> tuple[float, float]:
        return tree.probability(r.features), seq.probability(r.history)

    stack = fit_logistic([base(rows[i]) for i in range(183, 230)], [rows[i].label for i in range(183, 230)])
    calibration = fit_logistic(
        [(stack.score(base(rows[i])),) for i in range(233, 270)], [rows[i].label for i in range(233, 270)]
    )
    bundle = Bundle(
        protocol="ADR-0004/v1",
        symbol="SPY",
        train_through=marks[181],
        calibration_through=marks[271],
        device=device,
        features=FEATURES,
        tree=tree,
        temporal=seq,
        blender=Blender(stack=stack, calibration=calibration),
        training_data_sha256=hashlib.sha256(
            bar_snapshot(b for b in data if b.knowable_at <= marks[271])
        ).hexdigest(),
    )
    ref = registry.publish(bundle.model_dump_json().encode())
    fitted = Bundle.model_validate_json(registry.read(ref))
    test = [rows[i] for i in range(273, 358)]
    prices = [test[0].entry, *[r.exit for r in test]]
    flags: dict[str, list[bool]] = {
        name: [] for name in ("buy-and-hold", "momentum", "boosted trees", "temporal CNN", "calibrated stack")
    }
    probs: list[float] = []
    seq_probs: list[float] = []
    abstained = 0
    for r in test:
        pred = fitted.tree.predict(r.features, r.decision, ref)
        a = fitted.tree.probability(r.features)
        b = fitted.temporal.probability(r.history)
        blend = fitted.blender.predict(a, b, r.decision, ref)
        probs.append(fitted.blender.probability(a, b))
        seq_probs.append(b)
        abstained += int(blend.abstain)
        for name, long in zip(
            flags,
            (True, r.momentum, pred.direction == Direction.LONG, b >= 0.5, blend.direction == Direction.LONG),
            strict=True,
        ):
            flags[name].append(long)
    labels = [r.label for r in test]
    brier, ece = calibration_metrics(probs, labels)
    lines = [
        f"Source {source} | SPY | {device} | protocol ADR-0004/v1",
        f"OOS decision boundary {marks[273].isoformat()} | "
        f"execution {marks[274].isoformat()} to {marks[359].isoformat()}",
        "Long/cash | 5 bps per side on turnover | zero slippage, dividends and cash yield",
        f"Artifact SHA-256 {ref}",
        "Strategy             Net return   Max drawdown   Exposure",
    ]
    snapshot = registry.publish(bar_snapshot(data)) if source == SYNTHETIC_SOURCE else None
    if snapshot is not None:
        lines.append(f"Synthetic snapshot SHA-256 {snapshot}")
    for name, positions in flags.items():
        result = score_positions(prices, positions, 5.0)
        lines.append(
            f"{name:20} {result.net_return:9.2%} {result.max_drawdown:14.2%} {result.exposure:10.2%}"
        )
    lines.append(
        f"OOS decisions {len(test)} | stack Brier {brier:.4f} | ECE(10) {ece:.4f} | abstained {abstained}"
    )
    lines.append(f"Temporal CNN held-out Brier {calibration_metrics(seq_probs, labels)[0]:.4f}")
    return BenchmarkResult("\n".join(lines), ref, snapshot)
