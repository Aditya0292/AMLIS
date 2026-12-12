"""Run pinned local System 1 training with an auditable output boundary."""

import json
import os
import shutil
import subprocess
import sys
from hashlib import file_digest, sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory

from services.system1.dataset import Task
from services.system1.laya_input import (
    CHECKPOINT_REPO,
    CHECKPOINT_REVISION,
    prepare_training,
    verify_checkpoint,
)

LAYA_VERSION = "0.5.6"
_TRAINER_ENTRY = (
    "from importlib.metadata import version; "
    f"assert version('laya') == {LAYA_VERSION!r}; "
    "from laya.train_cli import main; raise SystemExit(main())"
)
_OFFLOAD_TRAINER_ENTRY = (
    "from importlib.metadata import version; "
    f"assert version('laya') == {LAYA_VERSION!r}; "
    "import torch; "
    "from services.system1.optimizer import offload_adamw; "
    "from laya.train_cli import main; "
    "torch.optim.AdamW = offload_adamw(torch.optim.AdamW); "
    "raise SystemExit(main())"
)
_REQUIRED_OUTPUTS = {
    "encoder/config.json",
    "model.safetensors",
    "rl_agent_config.json",
    "tokenizer/tokenizer.json",
    "tokenizer/tokenizer_config.json",
}


def _checkpoint_hashes(checkpoint: Path) -> dict[str, str]:
    files = {}
    if checkpoint.is_symlink():
        raise ValueError("Trainer output checkpoint is a link")
    for path in sorted(checkpoint.rglob("*")):
        if path.is_symlink() or (not path.is_dir() and not path.is_file()):
            raise ValueError("Trainer output contains a link or special file")
        if path.is_file():
            if path.stat().st_size == 0:
                raise ValueError(f"Empty trainer output: {path.name}")
            with path.open("rb") as source:
                files[path.relative_to(checkpoint).as_posix()] = file_digest(source, "sha256").hexdigest()
    if not _REQUIRED_OUTPUTS <= files.keys():
        raise ValueError("Trainer did not produce a complete checkpoint")
    return files


def run_training(
    dataset: Path,
    dataset_hash: str,
    base: Path,
    run_dir: Path,
    task: Task,
    *,
    seed: int,
    epochs: int,
    cpu_optimizer: bool = False,
) -> str:
    if not 0 <= seed < 2**32 or epochs < 1:
        raise ValueError("Training requires an unsigned 32-bit seed and positive epoch count")
    try:
        installed = version("laya")
    except PackageNotFoundError as error:
        raise ValueError(f"Laya {LAYA_VERSION} must be installed in the training environment") from error
    if installed != LAYA_VERSION:
        raise ValueError(f"Expected Laya {LAYA_VERSION}, found {installed}")
    try:
        torch_version = version("torch")
    except PackageNotFoundError as error:
        raise ValueError("PyTorch must be installed in the training environment") from error
    inputs = prepare_training(dataset.read_bytes(), dataset_hash, task)
    verify_checkpoint(base)

    run_dir = run_dir.absolute()
    run_dir.mkdir()
    model_dir = run_dir / "checkpoint"
    with TemporaryDirectory(prefix="amlis-s1-", dir=run_dir) as workspace:
        staging = Path(workspace)
        training_file = staging / "train.jsonl"
        validation_file = staging / "validation.jsonl"
        training_file.write_bytes(inputs.train_jsonl)
        validation_file.write_bytes(inputs.validation_jsonl)
        staged_base = staging / "base"
        shutil.copytree(base, staged_base, symlinks=True)
        verify_checkpoint(staged_base)
        options = [
            "--device",
            "cuda",
            "--seed",
            str(seed),
            "--epochs",
            str(epochs),
            "--micro-batch",
            "1",
            "--grad-accum",
            "8",
            "--loss",
            "soft-ce",
            "--shuffle-options",
        ]
        command = [
            sys.executable,
            "-I",
            "-u",
            "-X",
            "utf8",
            "-c",
            _OFFLOAD_TRAINER_ENTRY if cpu_optimizer else _TRAINER_ENTRY,
            "--data",
            str(training_file),
            "--eval-data",
            str(validation_file),
            "--base",
            str(staged_base),
            "--out",
            str(model_dir),
            *options,
        ]
        environment = os.environ | {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
        }
        log = run_dir / "training.log"
        with log.open("wb") as output:
            output.write(
                f"AMLIS System 1 | task={task} | dataset={dataset_hash} | laya={installed}\n".encode()
            )
            output.flush()
            result = subprocess.run(
                command, cwd=staging, env=environment, stdout=output, stderr=subprocess.STDOUT, check=False
            )
        if result.returncode:
            raise ValueError(f"Laya exited with status {result.returncode}. See {log}")

    files = _checkpoint_hashes(model_dir)
    with log.open("rb") as recorded:
        log_digest = file_digest(recorded, "sha256").hexdigest()
    manifest = {
        "schema_version": 1,
        "task": task,
        "dataset_sha256": dataset_hash,
        "partition_sha256": {
            "train": sha256(inputs.train_jsonl).hexdigest(),
            "validation": sha256(inputs.validation_jsonl).hexdigest(),
        },
        "base": {"repo": CHECKPOINT_REPO, "revision": CHECKPOINT_REVISION},
        "runtime": {"laya": installed, "torch": torch_version, "python": sys.version.split()[0]},
        "options": options,
        "optimizer": "adamw-cpu-state" if cpu_optimizer else "adamw-device-state",
        "checkpoint_sha256": files,
        "training_log_sha256": log_digest,
    }
    payload = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    pending = run_dir / "manifest.tmp"
    pending.write_bytes(payload)
    pending.replace(run_dir / "manifest.json")
    return sha256(payload).hexdigest()
