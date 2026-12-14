"""Purged nested walk-forward for the published macro development window."""

import json
from collections import defaultdict
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from statistics import mean

from apps.cli.vintages import ROOT, SERIES
from docs.benchmarks.macro import dataset, interval, training
from services.quant_ensemble.stacking import calibration_metrics, fit_logistic
from services.quant_ensemble.trees import fit_trees, sigmoid

NAMES = ("frequency", "logistic", "stumps", "balanced_logistic", "weighted_stumps")


def forecasts(past, target):
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    x = [r.x for r in past]
    y = [r.y for r in past]
    if set(y) != {0, 1}:
        raise ValueError("Training requires two classes")
    test = [r.x for r in target]
    lr, trees = fit_logistic(x, y), fit_trees(x, y)
    balanced = make_pipeline(
        StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=200, random_state=17)
    ).fit(x, y)
    weighted = GradientBoostingClassifier(
        n_estimators=24, learning_rate=0.08, max_depth=1, min_samples_leaf=6, random_state=17
    ).fit(x, y, sample_weight=[3 if value else 1 for value in y])
    return dict(
        zip(
            NAMES,
            (
                [mean(y)] * len(test),
                [sigmoid(lr.score(t)) for t in test],
                [trees.probability(t) for t in test],
                balanced.predict_proba(test)[:, 1].tolist(),
                weighted.predict_proba(test)[:, 1].tolist(),
            ),
            strict=True,
        )
    )


def threshold(probabilities, labels):
    if set(labels) != {0, 1}:
        raise ValueError("Validation requires both classes")

    def objective(cutoff):
        decisions = [p >= cutoff for p in probabilities]
        tp = sum(p and y for p, y in zip(decisions, labels, strict=True))
        fp = sum(decisions) - tp
        return 5 * tp / (4 * sum(labels) + tp + fp), tp / max(1, sum(decisions)), cutoff

    return max(set(probabilities) | {1.0}, key=objective)


def validation(rows, year):
    from datetime import UTC, datetime

    from docs.benchmarks.macro import EMBARGO

    boundary = datetime(year, 1, 1, tzinfo=UTC)
    labels = []
    predictions = defaultdict(list)
    for earlier in range(year - 3, year):
        target = [r for r in rows if r.at.year == earlier and r.maturity + EMBARGO <= boundary]
        labels.extend(r.y for r in target)
        for key, scores in forecasts(training(rows, earlier), target).items():
            predictions[key].extend(scores)
    return {key: threshold(scores, labels) for key, scores in predictions.items()}, len(labels)


def metrics(trace):
    from sklearn.metrics import average_precision_score, log_loss, precision_recall_fscore_support

    labels = [r["label"] for r in trace]
    positives = sum(labels)
    negatives = len(labels) - positives
    result = {}

    def contribution(predicted, actual):
        return int(predicted == actual) * len(labels) / (2 * (positives if actual else negatives))

    for key in trace[0]["scores"]:
        probabilities = [r["scores"][key] for r in trace]
        base_prob = [r["scores"]["frequency_tuned"] for r in trace]
        decisions = [r["calls"][key] for r in trace]
        base_calls = [r["calls"]["frequency_tuned"] for r in trace]
        precision, recall, f1, _ = precision_recall_fscore_support(
            labels, decisions, average="binary", zero_division=0
        )
        balanced = [contribution(call, y) for call, y in zip(decisions, labels, strict=True)]
        brier, ece = calibration_metrics(probabilities, labels)
        result[key] = dict(
            precision=float(precision),
            recall=float(recall),
            f1=float(f1),
            pr_average_precision=float(average_precision_score(labels, probabilities)),
            balanced_accuracy=mean(balanced),
            brier=brier,
            ece=ece,
            log_loss=float(log_loss(labels, probabilities)),
            alerts=sum(decisions),
            caught=sum(call and y for call, y in zip(decisions, labels, strict=True)),
            balanced_delta95=interval(
                [
                    score - contribution(call, y)
                    for score, call, y in zip(balanced, base_calls, labels, strict=True)
                ]
            ),
            brier_delta95=interval(
                [
                    (p - y) ** 2 - (q - y) ** 2
                    for p, q, y in zip(probabilities, base_prob, labels, strict=True)
                ]
            ),
        )
    return result


def run():
    from importlib.metadata import version

    rows, skipped = dataset()
    folds, trace = {}, []
    for year in range(2016, 2025):
        past = training(rows, year)
        target = [r for r in rows if r.at.year == year]
        cutoffs, n = validation(rows, year)
        predictions = forecasts(past, target)
        folds[year] = dict(
            training=len(past),
            selection=n,
            cutoffs=cutoffs,
            max_label_maturity=max(r.maturity.isoformat() for r in past),
        )
        for index, row in enumerate(target):
            scores = {key: values[index] for key, values in predictions.items()}
            scores.update({key + "_tuned": scores[key] for key in ("frequency", "logistic", "stumps")})
            calls = {}
            for key, score in scores.items():
                if key.endswith("_tuned") or key.startswith(("balanced_", "weighted_")):
                    cutoff = cutoffs[key.removesuffix("_tuned")]
                else:
                    cutoff = 0.5
                calls[key] = score >= cutoff
            trace.append(dict(at=row.at.isoformat(), label=row.y, scores=scores, calls=calls))
    return dict(
        protocol=sha256(Path("docs/benchmarks/macro-v2.md").read_bytes()).hexdigest(),
        dataset=sha256(
            json.dumps([asdict(row) for row in rows], default=str, sort_keys=True).encode()
        ).hexdigest(),
        input_sha256={name: sha256((ROOT / f"{name}.json").read_bytes()).hexdigest() for name in SERIES},
        sklearn=version("scikit-learn"),
        excluded=skipped,
        folds=folds,
        trace=trace,
        metrics=metrics(trace),
    )


if __name__ == "__main__":
    result = run()
    raw = json.dumps(result, sort_keys=True, allow_nan=False).encode()
    path = Path("artifacts/data/manifests") / f"macro-v2-{sha256(raw).hexdigest()}.json"
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(raw)
    if path.read_bytes() != raw:
        raise ValueError("Result checksum changed")
    print(path)
    for name, scores in result["metrics"].items():
        print(
            name,
            [
                round(scores[m], 4)
                for m in (
                    "precision",
                    "recall",
                    "f1",
                    "pr_average_precision",
                    "balanced_accuracy",
                    "brier",
                    "ece",
                    "log_loss",
                )
            ],
            scores["alerts"],
            scores["caught"],
            scores["balanced_delta95"],
            scores["brier_delta95"],
        )
