"""Portable inference for fitted logistic gradient-boosted decision stumps."""

from datetime import datetime
from importlib import import_module
from math import exp, log
from struct import pack, unpack

from pydantic import BaseModel, ConfigDict, FiniteFloat

from libs.contracts import Direction, ModelPrediction

FEATURES = ("rsi_14", "close_over_sma20", "close_over_sma50", "macd_hist_over_close", "volatility_20")


class Artifact(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


def sigmoid(x: float) -> float:
    if x >= 0:
        return 1 / (1 + exp(-x))
    e = exp(x)
    return e / (1 + e)


class Stump(Artifact):
    feature: int
    threshold: FiniteFloat
    left: FiniteFloat
    right: FiniteFloat


class BoostedTrees(Artifact):
    intercept: FiniteFloat
    stumps: tuple[Stump, ...]

    def probability(self, features: tuple[float, ...]) -> float:
        if len(features) != len(FEATURES):
            raise ValueError("Unexpected technical feature width")
        # scikit-learn casts incoming features to float32 for tree comparisons.
        inputs = unpack(f"{len(features)}f", pack(f"{len(features)}f", *features))
        score = self.intercept
        for s in self.stumps:
            score += s.left if s.feature < 0 or inputs[s.feature] <= s.threshold else s.right
        return sigmoid(score)

    def predict(self, features: tuple[float, ...], timestamp: datetime, version: str) -> ModelPrediction:
        p = self.probability(features)
        return ModelPrediction(
            source=f"gbt:{version}",
            timestamp=timestamp,
            direction=Direction.LONG if p >= 0.5 else Direction.SHORT,
            confidence=max(p, 1 - p),
            features_used=FEATURES,
        )


def fit_trees(inputs: list[tuple[float, ...]], labels: list[int]) -> BoostedTrees:
    if set(labels) != {0, 1} or len(labels) != len(inputs):
        raise ValueError("Training requires aligned examples from both classes")
    clf = import_module("sklearn.ensemble").GradientBoostingClassifier(
        n_estimators=24, learning_rate=0.08, max_depth=1, min_samples_leaf=6, random_state=17
    )
    clf.fit(inputs, labels)
    prior = sum(labels) / len(labels)
    stumps = []
    for estimator in clf.estimators_[:, 0]:
        tree = estimator.tree_
        left = max(0, int(tree.children_left[0]))
        right = max(0, int(tree.children_right[0]))
        stumps.append(
            Stump(
                feature=int(tree.feature[0]),
                threshold=float(tree.threshold[0]),
                left=0.08 * float(tree.value[left, 0, 0]),
                right=0.08 * float(tree.value[right, 0, 0]),
            )
        )
    model = BoostedTrees(intercept=log(prior / (1 - prior)), stumps=tuple(stumps))
    reference = clf.predict_proba(inputs)[:, 1]
    if any(abs(model.probability(x) - float(p)) > 1e-8 for x, p in zip(inputs, reference, strict=True)):
        raise RuntimeError("Exported tree predictions disagree with the fitted estimator")
    return model
