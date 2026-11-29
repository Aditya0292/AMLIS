import json
from hashlib import sha256
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

from apps.cli.main import main
from services.system1 import laya_input, training

_TRAINER_FIXTURE = """
import os
import sys
from pathlib import Path

def arg(name):
    return sys.argv[sys.argv.index(name) + 1]

assert os.environ["HF_HUB_OFFLINE"] == "1"
assert os.environ["TRANSFORMERS_OFFLINE"] == "1"
assert arg("--device") == "cuda"
assert arg("--seed") == "17"
assert Path(arg("--data")).read_bytes() == b"train"
assert Path(arg("--eval-data")).read_bytes() == b"validation"
staged = Path(arg("--base")) / "model.safetensors"
assert staged.read_bytes() == b"base weights"
staged.write_bytes(b"local runtime change")
out = Path(arg("--out"))
for name in OUTPUTS:
    path = out / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture output")
print("trainer fixture completed")
"""


def test_training_cli_versions_completed_run_and_cleans_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base = tmp_path / "base"
    base.mkdir()
    source = base / "model.safetensors"
    source.write_bytes(b"base weights")
    monkeypatch.setattr(
        laya_input, "CHECKPOINT_FILES", ((source.name, sha256(source.read_bytes()).hexdigest()),)
    )
    monkeypatch.setattr(
        training, "version", lambda name: training.LAYA_VERSION if name == "laya" else "fixture"
    )
    monkeypatch.setattr(
        training, "prepare_training", lambda *_: laya_input.TrainingInputs(b"train", b"validation")
    )
    monkeypatch.setattr(
        training, "_TRAINER_ENTRY", f"OUTPUTS = {sorted(training._REQUIRED_OUTPUTS)!r}\n{_TRAINER_FIXTURE}"
    )
    dataset = tmp_path / "dataset.json"
    dataset.write_bytes(b"fixture")
    run = tmp_path / "run"
    args = [
        "system1",
        "train",
        str(dataset),
        "--dataset-sha256",
        sha256(b"fixture").hexdigest(),
        "--task",
        "verifier_grounding",
        "--base",
        str(base),
        "--run-dir",
        str(run),
        "--seed",
        "17",
    ]
    assert main(args) == 0
    manifest = (run / "manifest.json").read_bytes()
    record = json.loads(manifest)
    assert sha256(manifest).hexdigest() in capsys.readouterr().out
    assert record["partition_sha256"] == {
        "train": sha256(b"train").hexdigest(),
        "validation": sha256(b"validation").hexdigest(),
    }
    assert record["checkpoint_sha256"]["model.safetensors"] == sha256(b"fixture output").hexdigest()
    assert record["training_log_sha256"] == sha256((run / "training.log").read_bytes()).hexdigest()
    assert source.read_bytes() == b"base weights"
    assert sorted(path.name for path in run.iterdir()) == ["checkpoint", "manifest.json", "training.log"]
    with pytest.raises(SystemExit):
        main(args)
    assert (run / "manifest.json").read_bytes() == manifest

    monkeypatch.setattr(training, "_TRAINER_ENTRY", "print('fixture failed'); raise SystemExit(3)")
    failed = tmp_path / "failed-run"
    with pytest.raises(ValueError, match="exited with status 3"):
        training.run_training(dataset, "hash", base, failed, "verifier_grounding", seed=17, epochs=1)
    assert b"fixture failed" in (failed / "training.log").read_bytes()
    assert not (failed / "manifest.json").exists()

    monkeypatch.setattr(training, "_TRAINER_ENTRY", "print('fixture omitted the checkpoint')")
    incomplete = tmp_path / "incomplete-run"
    with pytest.raises(ValueError, match="did not produce a complete checkpoint"):
        training.run_training(dataset, "hash", base, incomplete, "verifier_grounding", seed=17, epochs=1)
    assert (incomplete / "training.log").is_file()
    assert not (incomplete / "manifest.json").exists()


def test_training_dependency_failure_precedes_any_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(name: str) -> str:
        raise PackageNotFoundError(name)

    monkeypatch.setattr(training, "version", missing)
    run_dir = tmp_path / "run"
    with pytest.raises(ValueError, match="must be installed"):
        training.run_training(
            tmp_path / "missing.json",
            "hash",
            tmp_path / "missing-base",
            run_dir,
            "verifier_grounding",
            seed=17,
            epochs=1,
        )
    assert not run_dir.exists()
