import json
import socket
import sqlite3
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pytest

from apps.cli import assurance, paper, run
from apps.cli.main import main
from apps.cli.quant import SYNTHETIC_SOURCE, BenchmarkResult, Bundle, bar_snapshot, synthetic_bars
from libs.common.model_registry import ModelRegistry
from libs.contracts import OHLCVBar
from libs.contracts.paper import PaperOrder, PaperRiskApproval, content_hash
from services.ledger.audit import verify_existing
from services.quant_ensemble.sequence import TemporalModel
from services.quant_ensemble.stacking import Blender, Logistic
from services.quant_ensemble.trees import FEATURES, BoostedTrees


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("Synthetic replay attempted a network connection")

    monkeypatch.setattr(socket.socket, "connect", unexpected)
    monkeypatch.setattr(socket.socket, "connect_ex", unexpected)
    monkeypatch.setattr(socket, "create_connection", unexpected)


def entries(path: Path) -> list[dict]:
    with closing(sqlite3.connect(path)) as db:
        return [
            json.loads(payload) for (payload,) in db.execute("SELECT payload FROM audit ORDER BY sequence")
        ]


def test_pipeline_replays_retry_and_outage_with_bound_approvals(tmp_path: Path) -> None:
    capture, replay = tmp_path / "capture", tmp_path / "replay"
    args = ["replay", "--run-id", "integration-v1"]
    assert main([*args, "--output", str(capture)]) == 0
    first = json.loads((capture / "evidence.json").read_bytes())
    assert (
        main(
            [
                *args,
                "--output",
                str(replay),
                "--tape",
                str(capture / "responses.json"),
                "--tape-sha256",
                first["tape_sha256"],
            ]
        )
        == 0
    )
    assert (capture / "evidence.json").read_bytes() == (replay / "evidence.json").read_bytes()
    assert verify_existing(replay / "paper.db", first["ledger_head"]) == first["ledger_head"]
    tape = json.loads((capture / "responses.json").read_bytes())
    assert [attempt["completion"] is not None for attempt in tape["attempts"]] == [False, True, False, False]

    rows = entries(replay / "paper.db")
    kinds = [row.get("kind") for row in rows]
    assert kinds.count("replay_intent") == 2
    recorded = [row for row in rows if row.get("kind") == "replay_research"]
    assert [(row["attempts"], row["unavailable"]) for row in recorded] == [(2, 1), (2, 2)]
    assert all(row["simulated_cost_microusd"] > 0 for row in recorded)
    call_costs = [
        sum(
            c["cost_microusd"]
            for c in rows
            if "call_id" in c
            and datetime.fromisoformat(c["timestamp"]) == datetime.fromisoformat(row["decision_at"])
        )
        for row in recorded
    ]
    assert call_costs == [row["simulated_cost_microusd"] for row in recorded]
    assert [row["request_id"] for row in rows if row.get("kind") == "replay_abstention"] == [
        recorded[1]["request_id"],
    ]
    assert kinds.count("paper_fill") == 1
    assert kinds.index("replay_intent") < kinds.index("paper_assurance")
    assert kinds.index("paper_assurance") < kinds.index("paper_decision") < kinds.index("paper_fill")
    decision = rows[kinds.index("paper_decision")]
    order_hash = content_hash(PaperOrder.model_validate(decision["order"]))
    risk = PaperRiskApproval.model_validate(decision["risk"])
    assert risk.decision.approved and risk.order_ref == order_hash
    assert decision["compliance"]["decision"]["cleared"]
    assert decision["compliance"]["order_ref"] == order_hash
    assert decision["compliance"]["risk_ref"] == content_hash(risk)


def test_pinned_ensemble_replay_runs_full_debate_without_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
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
    capture, replay = tmp_path / "capture", tmp_path / "replay"
    args = [
        "replay",
        "--run-id",
        "ensemble-test",
        "--quant-registry",
        str(registry.directory),
        "--quant-sha256",
        digest,
        "--snapshot-sha256",
        snapshot,
    ]
    assert main([*args, "--output", str(capture)]) == 0
    evidence = json.loads((capture / "evidence.json").read_bytes())
    assert evidence["snapshot_sha256"] == snapshot
    assert evidence["model_sha256"]["trained_synthetic_quant"] == digest
    assert (
        main(
            [
                *args,
                "--output",
                str(replay),
                "--tape",
                str(capture / "responses.json"),
                "--tape-sha256",
                evidence["tape_sha256"],
            ]
        )
        == 0
    )
    assert (capture / "evidence.json").read_bytes() == (replay / "evidence.json").read_bytes()
    rows = entries(replay / "paper.db")
    intents = [row for row in rows if row.get("kind") == "replay_intent"]
    assert len(intents) == 2
    assert all(row["route"]["coordination_mode"] == "full_debate" for row in intents)
    assert all(len(row["regime"]["regime_probs"]) == 3 for row in intents)
    reports = [row for row in rows if row.get("kind") == "replay_research"]
    assert [row["attempts"] for row in reports] == [8, 8]
    assert all(row["reports"][-1]["role"] == "facilitator" for row in reports)

    def fixture_benchmark(
        input_bars: tuple[OHLCVBar, ...], output_registry: ModelRegistry, device: str, source: str
    ) -> BenchmarkResult:
        assert (input_bars, device, source) == (bars, "cpu", SYNTHETIC_SOURCE)
        return BenchmarkResult(
            "Test quant evaluation",
            output_registry.publish(registry.read(digest)),
            output_registry.publish(registry.read(snapshot)),
        )

    monkeypatch.setattr(run, "evaluate_benchmark", fixture_benchmark)
    capsys.readouterr()
    output = tmp_path / "terminal"
    assert main(["run", "--output", str(output), "--run-id", "ensemble-test"]) == 0
    summary = capsys.readouterr().out
    assert "PAPER | SYNTHETIC SPY" in summary
    assert "Router full_debate" in summary
    assert "facilitator" in summary
    assert "Paper decision NO FILL" in summary
    assert f"Verified ledger head {evidence['ledger_head']}" in summary
    assert (output / "quant.txt").read_text(encoding="utf-8").strip() == "Test quant evaluation"
    assert (output / "replay" / "evidence.json").read_bytes() == (replay / "evidence.json").read_bytes()


@pytest.mark.parametrize("gate", ["assess_order", "assess_compliance"])
def test_gate_exception_halts_without_a_fill(
    gate: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    capture = tmp_path / "capture"
    assert main(["replay", "--run-id", "gate-v1", "--output", str(capture)]) == 0
    expected = json.loads((capture / "evidence.json").read_bytes())

    def broken_gate(*args: object) -> None:
        raise RuntimeError("injected gate exception")

    monkeypatch.setattr(paper, gate, broken_gate)
    output = tmp_path / "halted"
    with pytest.raises(SystemExit) as failure:
        main(
            [
                "replay",
                "--run-id",
                "gate-v1",
                "--output",
                str(output),
                "--tape",
                str(capture / "responses.json"),
                "--tape-sha256",
                expected["tape_sha256"],
            ]
        )
    assert failure.value.code == 2
    assert "synthetic replay halted" in capsys.readouterr().err
    assert "paper_assurance" in [row.get("kind") for row in entries(output / "paper.db")]
    assert not (output / "evidence.json").exists()
    with closing(sqlite3.connect(output / "paper.db")) as db:
        assert db.execute("SELECT count(*) FROM paper_fills").fetchone() == (0,)


def test_ledger_write_failure_rolls_back_pending_fill(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    capture = tmp_path / "capture"
    assert main(["replay", "--run-id", "ledger-v1", "--output", str(capture)]) == 0
    expected = json.loads((capture / "evidence.json").read_bytes())
    open_desk = assurance.open_desk

    def faulted_desk(path, clock):
        desk = open_desk(path, clock)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TRIGGER reject_fill_audit BEFORE INSERT ON audit
                WHEN json_extract(NEW.payload, '$.kind') = 'paper_fill'
                BEGIN SELECT RAISE(ABORT, 'injected ledger write failure'); END""")
        return desk

    monkeypatch.setattr(assurance, "open_desk", faulted_desk)
    output = tmp_path / "halted"
    with pytest.raises(SystemExit) as failure:
        main(
            [
                "replay",
                "--run-id",
                "ledger-v1",
                "--output",
                str(output),
                "--tape",
                str(capture / "responses.json"),
                "--tape-sha256",
                expected["tape_sha256"],
            ]
        )
    assert failure.value.code == 2
    assert "injected ledger write failure" in capsys.readouterr().err
    kinds = [row.get("kind") for row in entries(output / "paper.db")]
    assert "paper_assurance" in kinds and "paper_decision" not in kinds and "paper_fill" not in kinds
    assert not (output / "evidence.json").exists()
    with closing(sqlite3.connect(output / "paper.db")) as db:
        assert db.execute("SELECT count(*) FROM paper_fills").fetchone() == (0,)
    assert verify_existing(output / "paper.db")
