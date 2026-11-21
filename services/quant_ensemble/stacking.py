"""Two-stage logistic stacking and calibration on distinct chronological windows."""

from datetime import datetime
from importlib import import_module
from math import fsum

from libs.contracts import Direction, ModelPrediction
from services.quant_ensemble.trees import Artifact, sigmoid


class Logistic(Artifact):
    weights: tuple[float, ...]
    intercept: float

    def score(self, x: tuple[float, ...]) -> float:
        return self.intercept + fsum(w * v for w, v in zip(self.weights, x, strict=True))


def fit_logistic(x: list[tuple[float, ...]], y: list[int]) -> Logistic:
    if set(y) != {0, 1} or len(y) != len(x):
        raise ValueError("Logistic fitting requires aligned rows of both classes")
    model = import_module("sklearn.linear_model").LogisticRegression(C=1.0, max_iter=200, random_state=17)
    model.fit(x, y)
    return Logistic(weights=tuple(model.coef_[0].tolist()), intercept=float(model.intercept_[0]))


class Blender(Artifact):
    stack: Logistic
    calibration: Logistic

    def probability(self, tree: float, sequence: float) -> float:
        return sigmoid(self.calibration.score((self.stack.score((tree, sequence)),)))

    def predict(self, tree: float, sequence: float, t: datetime, version: str) -> ModelPrediction:
        p = self.probability(tree, sequence)
        abstain = 0.45 < p < 0.55
        return ModelPrediction(
            source=f"stack:{version}",
            timestamp=t,
            direction=Direction.FLAT if abstain else (Direction.LONG if p >= 0.55 else Direction.SHORT),
            abstain=abstain,
            confidence=max(p, 1 - p),
            features_used=("gbt_up_probability", "tcn_up_probability"),
        )


def calibration_metrics(probs: list[float], labels: list[int]) -> tuple[float, float]:
    if not probs or len(labels) != len(probs) or any(y not in (0, 1) for y in labels):
        raise ValueError("Invalid evaluation rows")
    bins: list[list[float]] = [[] for _ in range(10)]
    errors = []
    for p, y in zip(probs, labels, strict=True):
        if not 0 <= p <= 1:
            raise ValueError("Probability outside [0,1]")
        bins[min(9, int(p * 10))].append(p - y)
        errors.append((p - y) ** 2)
    return fsum(errors) / len(probs), fsum(abs(fsum(bucket)) for bucket in bins) / len(probs)
