"""Tests for the box-drawn AMLIS CLI UI, inspect command, and bare `amlis` entrypoint."""

import io
from hashlib import sha256
from pathlib import Path

import pytest

from apps.cli import run
from apps.cli.main import main
from apps.cli.quant import BenchmarkResult, Bundle, bar_snapshot, synthetic_bars
from apps.cli.tui import banner, format_halt_panel, panel
from libs.common.model_registry import ModelRegistry
from services.quant_ensemble.sequence import TemporalModel
from services.quant_ensemble.stacking import Blender, Logistic
from services.quant_ensemble.trees import FEATURES, BoostedTrees


def test_tui_banner_panel_and_halt() -> None:
    art = banner(color=False)
    assert "ADAPTIVE MULTI-LLM INTELLIGENCE SYSTEM" in art
    box = panel("SYSTEM TELEMETRY", ["PAPER BALANCE : $100,000.00"], color=False)
    assert "┌── SYSTEM TELEMETRY" in box
    assert "│ PAPER BALANCE : $100,000.00" in box
    halt = format_halt_panel("Quota cap reached", "paper.db", color=False)
    assert "CRITICAL EVENT: EXECUTION HALTED" in halt
    assert "HALT STATE PROTOCOL" in halt


def test_run_and_inspect_agent_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:  # type: ignore[no-untyped-def]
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
    assert main(["run", "--output", str(out), "--run-id", "tui-v1"]) == 0
    run_out = capsys.readouterr().out
    assert "STAGE 2: LANGGRAPH RESEARCH & DEBATE" in run_out
    assert "STAGE 4: LOCAL PAPER LEDGER SETTLEMENT" in run_out
    assert "COST & TELEMETRY SUMMARY" in run_out

    assert main(["inspect", str(out), "--agent", "bull"]) == 0
    inspected = capsys.readouterr().out
    assert "ARGUMENT SUMMARY" in inspected
    assert "EVIDENCE SOURCE DOCUMENTS" in inspected
    assert "DECISION MATRIX" in inspected
    assert "STANCE: BULL" in inspected


def test_bare_amlis_launches_interactive_desk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO("aditya\n5\n"))
    assert main([]) == 0
    output = capsys.readouterr().out
    assert "SYSTEM TELEMETRY & BALANCES" in output
    assert "amlis>" in output
    assert "Session closed." in output
