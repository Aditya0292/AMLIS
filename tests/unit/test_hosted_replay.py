"""Tests for opt-in free hosted synthetic replay, quota guards, and rationale visibility."""

import json
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import pytest

from apps.cli import run
from apps.cli.main import main
from apps.cli.quant import BenchmarkResult, Bundle, bar_snapshot, synthetic_bars
from apps.cli.replay import run_replay
from apps.cli.run import terminal_summary
from libs.common.model_registry import ModelRegistry
from services.llm_research.free_hosted import FreeHostedProvider, HostedReply, QuotaGuard
from services.llm_research.mock import MockProvider
from services.quant_ensemble.sequence import TemporalModel
from services.quant_ensemble.stacking import Blender, Logistic
from services.quant_ensemble.trees import FEATURES, BoostedTrees


def test_quota_guard_enforces_call_budget() -> None:
    guard = QuotaGuard(2)
    guard.reserve()
    guard.reserve()
    assert guard.remaining == 0
    with pytest.raises(ValueError, match="quota reservation exhausted"):
        guard.reserve()


def test_hosted_provider_full_graph_replay_matches_ledger_head(tmp_path: Path) -> None:
    from apps.cli.quant import Bundle

    bars = synthetic_bars()
    registry = ModelRegistry(tmp_path / "models")
    snapshot = registry.publish(bar_snapshot(bars))
    bundle = Bundle(
        protocol="ADR-0004/v1",
        symbol="SPY",
        train_through=bars[181].timestamp,
        calibration_through=bars[271].timestamp,
        training_data_sha256=sha256(bar_snapshot(bars[:272])).hexdigest(),
        device="cpu",
        features=FEATURES,
        tree=BoostedTrees(intercept=0.1, stumps=()),
        temporal=TemporalModel(
            kernels=((0.0, 0.0, 0.0),) * 4, biases=(0.0,) * 4, weights=(0.0,) * 24, intercept=0.0
        ),
        blender=Blender(
            stack=Logistic(weights=(1.0, 1.0), intercept=-1.0),
            calibration=Logistic(weights=(1.0,), intercept=0.0),
        ),
    )
    digest = registry.publish(bundle.model_dump_json().encode())

    mock = MockProvider("openai/gpt-oss-120b")
    guard = QuotaGuard(16)

    def fake_transport(model: str, prompt: str, max_output: int) -> HostedReply:
        return HostedReply(model, mock.complete(prompt, max_output), Decimal("0"))

    hosted = FreeHostedProvider(
        "groq",
        "openai/gpt-oss-120b",
        fake_transport,
        billing_disabled_confirmed=True,
        quota=guard,
    )
    capture = tmp_path / "capture"
    evidence = run_replay(
        capture,
        "hosted-syn-v1",
        quant_registry=registry.directory,
        quant_hash=digest,
        snapshot_hash=snapshot,
        provider=hosted,
    )
    assert guard.used == 16
    assert evidence["ledger_head"]

    replay_dir = tmp_path / "replay"
    replayed = run_replay(
        replay_dir,
        "hosted-syn-v1",
        tape=capture / "responses.json",
        tape_hash=str(evidence["tape_sha256"]),
        quant_registry=registry.directory,
        quant_hash=digest,
        snapshot_hash=snapshot,
    )
    assert replayed["ledger_head"] == evidence["ledger_head"]
    manifest = json.loads((capture / "evidence.json").read_text(encoding="utf-8"))
    assert manifest["model_sha256"]["research_provider"] == "groq:openai/gpt-oss-120b"


def test_cli_hosted_requires_billing_disabled_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("GROQ_API_KEY=dummy-test-key\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main(["replay", "--output", str(tmp_path / "out"), "--run-id", "x", "--hosted-provider", "groq"])
    assert exc.value.code == 2


def test_terminal_summary_prints_per_agent_rationales(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bars = synthetic_bars()
    bundle = Bundle(
        protocol="ADR-0004/v1",
        symbol="SPY",
        train_through=bars[181].timestamp,
        calibration_through=bars[271].timestamp,
        training_data_sha256=sha256(bar_snapshot(bars[:272])).hexdigest(),
        device="cpu",
        features=FEATURES,
        tree=BoostedTrees(intercept=0.1, stumps=()),
        temporal=TemporalModel(
            kernels=((0.0, 0.0, 0.0),) * 4, biases=(0.0,) * 4, weights=(0.0,) * 24, intercept=0.0
        ),
        blender=Blender(
            stack=Logistic(weights=(1.0, 1.0), intercept=-1.0),
            calibration=Logistic(weights=(1.0,), intercept=0.0),
        ),
    )

    def fake_benchmark(
        _bars: object, output_registry: ModelRegistry, _device: str, _source: str
    ) -> BenchmarkResult:
        return BenchmarkResult(
            "Test quant evaluation",
            output_registry.publish(bundle.model_dump_json().encode()),
            output_registry.publish(bar_snapshot(bars)),
        )

    monkeypatch.setattr(run, "evaluate_benchmark", fake_benchmark)
    out = tmp_path / "run"
    assert main(["run", "--output", str(out), "--run-id", "vis-v1"]) == 0
    ev = json.loads((out / "replay" / "evidence.json").read_text(encoding="utf-8"))
    summary = terminal_summary(out, "vis-v1", str(ev["ledger_head"]))
    assert "Unavailable 0" in summary
    assert "Offline fixture analysis" in summary
    assert "- facilitator [" in summary
