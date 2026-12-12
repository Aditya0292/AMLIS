"""Checksum-pinned, advisory-only System 1 predictions."""

import shutil
from collections.abc import Callable
from hashlib import sha256
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from pydantic import Field

from libs.contracts.models import Frozen, _Probability
from services.system1.dataset import LABELS, Digest, Task
from services.system1.laya_input import question_for
from services.system1.training import LAYA_VERSION, _checkpoint_hashes

_MINIMUM_PROBABILITY = 0.65


class Manifest(Frozen):
    schema_version: Literal[1]
    task: Task
    dataset_sha256: Digest
    partition_sha256: dict[Literal["train", "validation"], Digest]
    base: dict[str, str]
    runtime: dict[str, str]
    options: tuple[str, ...]
    optimizer: Literal["adamw-cpu-state", "adamw-device-state"]
    checkpoint_sha256: dict[str, Digest]
    training_log_sha256: Digest


class AdvisoryRequest(Frozen):
    state: str = Field(min_length=1, max_length=8192)


class AdvisoryResult(Frozen):
    task: Task
    version: Digest
    label: str | None
    probabilities: tuple[tuple[str, _Probability], ...]
    reason: Literal["prediction", "low_confidence", "invalid_input", "model_unavailable"]


class ModelAnswer(Frozen):
    probabilities: dict[str, _Probability]


class ModelAdvisory:
    def __init__(
        self,
        task: Task,
        digest: str,
        infer: Callable[[str], object],
        *,
        dataset_digest: str | None = None,
    ) -> None:
        self.task = task
        self.digest = digest
        self.dataset_digest = dataset_digest
        self._infer = infer
        self.ready = True

    def predict(self, request: AdvisoryRequest) -> AdvisoryResult:
        if not request.state.strip() or "\x00" in request.state:
            return self._abstain("invalid_input")
        try:
            # Ignore any backend annotations and accept only its numeric probabilities.
            raw = self._infer(request.state)
            if not isinstance(raw, dict):
                return self._abstain("model_unavailable")
            answer = ModelAnswer.model_validate({"probabilities": raw.get("probabilities")})
            labels = LABELS[self.task]
            keys = tuple(str(i) for i in range(len(labels))) if self.task == "event_severity" else labels
            if set(answer.probabilities) != set(keys) or abs(sum(answer.probabilities.values()) - 1) > 0.001:
                return self._abstain("model_unavailable")
        except Exception:
            return self._abstain("model_unavailable")
        probabilities = tuple(
            (label, answer.probabilities[key]) for label, key in zip(labels, keys, strict=True)
        )
        best, probability = max(probabilities, key=lambda item: item[1])
        self.ready = True
        eligible = probability >= _MINIMUM_PROBABILITY
        return AdvisoryResult(
            task=self.task,
            version=self.digest,
            label=best if eligible else None,
            probabilities=probabilities,
            reason="prediction" if eligible else "low_confidence",
        )

    def _abstain(self, reason: Literal["invalid_input", "model_unavailable"]) -> AdvisoryResult:
        if reason == "model_unavailable":
            self.ready = False
        return AdvisoryResult(
            task=self.task, version=self.digest, label=None, probabilities=(), reason=reason
        )


def load_advisory(run_dir: Path, expected_digest: str, device: Literal["cpu", "cuda"]) -> ModelAdvisory:
    payload = (run_dir / "manifest.json").read_bytes()
    if sha256(payload).hexdigest() != expected_digest:
        raise ValueError("System 1 manifest checksum mismatch")
    manifest = Manifest.model_validate_json(payload)
    checkpoint = run_dir / "checkpoint"
    if _checkpoint_hashes(checkpoint) != manifest.checkpoint_sha256:
        raise ValueError("System 1 checkpoint does not match the manifest")
    if version("laya") != LAYA_VERSION or manifest.runtime.get("laya") != LAYA_VERSION:
        raise ValueError(f"System 1 serving requires Laya {LAYA_VERSION}")
    laya = import_module("laya")
    with TemporaryDirectory(prefix="amlis-s1-serve-") as directory:
        staged = Path(directory) / "checkpoint"
        shutil.copytree(checkpoint, staged, symlinks=True)
        if _checkpoint_hashes(staged) != manifest.checkpoint_sha256:
            raise ValueError("Staged System 1 checkpoint does not match the manifest")
        model = laya.load(str(staged), device=device)
    question = {manifest.task: question_for(manifest.task)}

    def infer(state: str) -> object:
        return model.predict(state, question)["answers"][manifest.task]

    return ModelAdvisory(manifest.task, expected_digest, infer, dataset_digest=manifest.dataset_sha256)
