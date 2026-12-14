"""Run the private FRED macro-v1 pilot. No broker or LLM connections."""

import json
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from math import log
from pathlib import Path
from random import Random
from statistics import mean

from apps.cli.vintages import ROOT, SERIES, load, snapshot
from services.quant_ensemble.stacking import calibration_metrics, fit_logistic
from services.quant_ensemble.trees import fit_trees, sigmoid

EMBARGO = timedelta(days=31)
ARMS = ("frequency", "logistic", "stumps")


@dataclass(frozen=True)
class Example:
    at: datetime
    maturity: datetime
    x: tuple[float, ...]
    y: int
    sources: tuple[str, ...]


def dataset():
    archives = {s: load(s) for s in SERIES}
    first = {}
    for r in archives["UNRATE"]:
        if r.value is not None:
            first.setdefault(r.period, r)
    rows = []
    skipped = []
    for m in range(24, 299):
        period = date(2000 + m // 12, m % 12 + 1, 1)
        at = datetime(period.year, period.month, 27, 12, tzinfo=UTC)
        target = first.get(period)
        previous = period - timedelta(days=1)
        vintage = [snapshot(archives[s], at) for s in SERIES]
        pairs = [list(v.values())[-2:] for v in vintage]
        if (
            not target
            or target.knowable_at <= at
            or any(len(p) != 2 for p in pairs)
            or any(
                p[-1].period != previous.replace(day=1) or (p[-1].period - p[0].period).days > 31
                for p in pairs[:3]
            )
            or not 89 <= (pairs[3][1].period - pairs[3][0].period).days <= 92
        ):
            skipped.append(str(period))
            continue
        old, new = pairs[0]
        x = (new.value, new.value - old.value, *(100 * (b.value / a.value - 1) for a, b in pairs[1:]))
        refs = tuple(f"{o.series}/{o.period}/{o.knowable_at.isoformat()}" for pair in pairs for o in pair)
        rows.append(Example(at, target.knowable_at, x, int(target.value > new.value), refs))
    return rows, skipped


def training(rows, year):
    return [r for r in rows if r.at.year < year and r.maturity + EMBARGO <= datetime(year, 1, 1, tzinfo=UTC)]


def interval(values):
    rng = Random(17)
    means = []
    n = len(values)
    for _ in range(2000):
        sample = []
        while len(sample) < n:
            start = rng.randrange(n - 5)
            sample.extend(values[start : start + 6])
        means.append(mean(sample[:n]))
    means.sort()
    return [means[49], means[1949]]


def run():
    import numpy as np

    rows, skipped = dataset()
    matrices = [np.eye(3) for _ in ARMS]
    rewards = [np.zeros(3) for _ in ARMS]
    pending = []
    trace = []
    folds = {}
    for year in range(2016, 2025):
        past = training(rows, year)
        x = [r.x for r in past]
        y = [r.y for r in past]
        base = mean(y)
        lr = fit_logistic(x, y)
        trees = fit_trees(x, y)
        folds[year] = {
            "train": len(y),
            "last_label": max(r.maturity for r in past).isoformat(),
            "model_sha256": sha256(
                (str(base) + lr.model_dump_json() + trees.model_dump_json()).encode()
            ).hexdigest(),
        }
        for r in rows:
            if r.at.year != year:
                continue
            while pending and pending[0][0] <= r.at:
                _, arm, features, reward = pending.pop(0)
                matrices[arm] += np.outer(features, features)
                rewards[arm] += features * reward
            probs = [base, sigmoid(lr.score(r.x)), trees.probability(r.x)]
            ctx = np.array([1.0, max(probs) - min(probs), 1 - abs(2 * probs[1] - 1)])
            scores = []
            for a, b in zip(matrices, rewards, strict=True):
                v = np.linalg.solve(a, ctx)
                scores.append(v @ b + 0.2 * np.sqrt(ctx @ v))
            arm = int(np.argmax(scores))
            pending.append((r.maturity + EMBARGO, arm, ctx, -((probs[arm] - r.y) ** 2)))
            trace.append(
                dict(
                    at=r.at.isoformat(),
                    sources=r.sources,
                    maturity=r.maturity.isoformat(),
                    label=r.y,
                    chosen=ARMS[arm],
                    shadow=probs[arm],
                    **dict(zip(ARMS, probs, strict=True)),
                )
            )
    labels = [t["label"] for t in trace]
    metrics = {}
    for k in (*ARMS, "shadow"):
        ps = [t[k] for t in trace]
        brier, ece = calibration_metrics(ps, labels)
        metrics[k] = dict(
            brier=brier,
            ece=ece,
            accuracy=mean((t[k] >= 0.5) == t["label"] for t in trace),
            log_loss=-mean(log(max(1e-15, t[k] if t["label"] else 1 - t[k])) for t in trace),
            delta95=interval([(t[k] - t["label"]) ** 2 - (t["frequency"] - t["label"]) ** 2 for t in trace]),
        )
    pins = {s: sha256((ROOT / f"{s}.json").read_bytes()).hexdigest() for s in SERIES}
    return dict(
        protocol=sha256(Path("docs/benchmarks/macro-v1.md").read_bytes()).hexdigest(),
        inputs=pins,
        folds=folds,
        metrics=metrics,
        n=len(trace),
        skipped=skipped,
        choices=Counter(t["chosen"] for t in trace),
        trace=trace,
    )


if __name__ == "__main__":
    result = run()
    raw = json.dumps(result, sort_keys=True, allow_nan=False).encode()
    digest = sha256(raw).hexdigest()
    path = Path("artifacts/data/manifests") / f"macro-{digest}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("Corrupt run evidence")
    else:
        with path.open("xb") as stream:
            stream.write(raw)
    print(path)
    print({k: result[k] for k in ("n", "skipped", "choices", "metrics")})
