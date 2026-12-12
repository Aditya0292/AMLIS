from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from services.quant_ensemble.sequence import TemporalModel, fit_temporal
from services.quant_ensemble.stacking import Blender, Logistic, calibration_metrics
from services.quant_ensemble.trees import BoostedTrees, Stump


def test_temporal_artifact_and_training_validate_input_shapes() -> None:
    with pytest.raises(ValidationError, match="four filters"):
        TemporalModel(kernels=(), biases=(), weights=(), intercept=0)
    with pytest.raises(ValueError, match="eight finite trailing returns"):
        fit_temporal([(0.0,), (1.0,)], [0, 1], "cpu")

    model = TemporalModel(
        kernels=((0.0, 0.0, 0.0),) * 4,
        biases=(0.0,) * 4,
        weights=(0.0,) * 24,
        intercept=0,
    )
    assert model.probability((0.0,) * 8) == 0.5
    with pytest.raises(ValueError, match="eight finite trailing returns"):
        model.probability((float("nan"),) + (0.0,) * 7)


def test_calibration_and_abstention_boundaries() -> None:
    model = Blender(
        stack=Logistic(weights=(0.0, 0.0), intercept=0), calibration=Logistic(weights=(1.0,), intercept=0)
    )
    prediction = model.predict(0.1, 0.9, datetime(2025, 1, 1, tzinfo=UTC), "model")
    assert prediction.abstain and prediction.direction.value == "flat"
    assert calibration_metrics([0.25, 0.75], [0, 1]) == pytest.approx((0.0625, 0.25))


def test_exported_stump_selects_expected_direction() -> None:
    tree = BoostedTrees(intercept=0, stumps=(Stump(feature=0, threshold=0.5, left=-1, right=1),))
    assert tree.probability((0.5, 0, 0, 0, 0)) < 0.5
    assert tree.probability((0.51, 0, 0, 0, 0)) > 0.5
