"""Tests for the box-drawn AMLIS CLI UI, inspect command, and bare `amlis` entrypoint."""

import io
from pathlib import Path

import pytest

from apps.cli.main import main
from apps.cli.tui import banner, format_halt_panel, panel


def test_tui_banner_panel_and_halt() -> None:
    art = banner(color=False)
    assert "ADAPTIVE MULTI-LLM INTELLIGENCE SYSTEM" in art
    box = panel("SYSTEM TELEMETRY", ["PAPER BALANCE : $100,000.00"], color=False)
    assert "┌── SYSTEM TELEMETRY" in box
    assert "│ PAPER BALANCE : $100,000.00" in box
    halt = format_halt_panel("Quota cap reached", "paper.db", color=False)
    assert "CRITICAL EVENT: EXECUTION HALTED" in halt
    assert "HALT STATE PROTOCOL" in halt


def test_run_and_inspect_agent_cli(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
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
