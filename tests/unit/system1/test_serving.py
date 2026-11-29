import json
from hashlib import sha256
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import pytest

from apps.cli.system1_eval import evaluate
from apps.cli.system1_fixture import build_fixture
from apps.cli.system1_serve import advisory_server
from services.system1 import serving
from services.system1.training import _REQUIRED_OUTPUTS, _checkpoint_hashes

HASH = "a" * 64


def test_loopback_returns_advice_or_abstains() -> None:
    def infer(state: str) -> object:
        if state == "backend failure":
            raise RuntimeError("inference failed")
        return {"probabilities": {"grounded": 0.8, "ungrounded": 0.2}, "approved": True}

    model = serving.ModelAdvisory("verifier_grounding", HASH, infer)
    with advisory_server(model, 0) as server:
        assert server.server_address[0] == "127.0.0.1"
        worker = Thread(target=server.serve_forever)
        worker.start()
        client = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        try:
            client.request("GET", "/health")
            assert json.loads(client.getresponse().read())["version"] == HASH
            results = []
            for state in ("valid evidence", " ", "backend failure"):
                client.request(
                    "POST", "/advice", json.dumps({"state": state}), {"Content-Type": "application/json"}
                )
                reply = client.getresponse()
                assert reply.status == 200
                results.append(json.loads(reply.read()))
            assert results[0]["label"] == "grounded"
            assert "approved" not in results[0]
            assert [item["reason"] for item in results] == [
                "prediction",
                "invalid_input",
                "model_unavailable",
            ]
            assert all(item["label"] is None for item in results[1:])
            client.request("GET", "/health")
            reply = client.getresponse()
            assert reply.status == 503
            assert json.loads(reply.read())["status"] == "unavailable"
        finally:
            client.close()
            server.shutdown()
            worker.join(timeout=5)


def test_score_maps_ordinals_and_abstains_on_low_confidence() -> None:
    model = serving.ModelAdvisory(
        "event_severity", HASH, lambda _: {"probabilities": {"0": 0.3, "1": 0.4, "2": 0.3}}
    )
    result = model.predict(serving.AdvisoryRequest(state="event"))
    assert result.reason == "low_confidence" and result.label is None
    assert result.probabilities == (("low", 0.3), ("moderate", 0.4), ("severe", 0.3))


def test_loader_rejects_modified_or_incomplete_checkpoints(tmp_path: Path) -> None:
    payload = json.dumps(
        {
            "schema_version": 1,
            "task": "verifier_grounding",
            "dataset_sha256": HASH,
            "partition_sha256": {"train": HASH, "validation": HASH},
            "base": {},
            "runtime": {},
            "options": [],
            "optimizer": "adamw-cpu-state",
            "checkpoint_sha256": {},
            "training_log_sha256": HASH,
        }
    ).encode()
    (tmp_path / "manifest.json").write_bytes(payload)
    with pytest.raises(ValueError, match="manifest checksum mismatch"):
        serving.load_advisory(tmp_path, HASH, "cpu")
    with pytest.raises(ValueError, match="complete checkpoint"):
        serving.load_advisory(tmp_path, sha256(payload).hexdigest(), "cpu")


def test_loader_keeps_verified_checkpoint_immutable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "checkpoint"
    for name in _REQUIRED_OUTPUTS:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"published")
    files = _checkpoint_hashes(root)
    payload = json.dumps(
        {
            "schema_version": 1,
            "task": "verifier_grounding",
            "dataset_sha256": HASH,
            "partition_sha256": {"train": HASH, "validation": HASH},
            "base": {},
            "runtime": {"laya": "0.5.6"},
            "options": [],
            "optimizer": "adamw-cpu-state",
            "checkpoint_sha256": files,
            "training_log_sha256": HASH,
        }
    ).encode()
    (tmp_path / "manifest.json").write_bytes(payload)

    def load(path: str, *, device: str) -> SimpleNamespace:
        assert device == "cpu"
        (Path(path) / "tokenizer/tokenizer_config.json").write_bytes(b"runtime-only rewrite")
        return SimpleNamespace(
            predict=lambda *_: {
                "answers": {"verifier_grounding": {"probabilities": {"grounded": 0.9, "ungrounded": 0.1}}}
            }
        )

    monkeypatch.setattr(serving, "version", lambda _: "0.5.6")
    monkeypatch.setattr(serving, "import_module", lambda _: SimpleNamespace(load=load))
    model = serving.load_advisory(tmp_path, sha256(payload).hexdigest(), "cpu")
    assert model.predict(serving.AdvisoryRequest(state="Evidence")).label == "grounded"
    assert _checkpoint_hashes(root) == files


def test_evaluator_pins_bundle_and_counts_abstention_on_test(tmp_path: Path) -> None:
    dataset = build_fixture(tmp_path / "audit.db", "a" * 40)
    calls = []

    def infer(state: str) -> object:
        calls.append(state)
        return {"probabilities": {"grounded": 0.5, "ungrounded": 0.5}}

    model = serving.ModelAdvisory("verifier_grounding", HASH, infer, dataset_digest=dataset.digest())
    with pytest.raises(ValueError, match="does not match"):
        evaluate(model, b"changed bundle")
    assert not calls
    result = evaluate(model, dataset.canonical_bytes())
    expected = [
        example.observation.state
        for example in dataset.examples
        if example.partition == "test" and example.observation.task == model.task
    ]
    assert calls[1:] == expected
    assert result["accuracy_with_abstentions_in_denominator"] == 0
    assert result["abstentions"] == len(expected)
    assert result["majority_accuracy"] == 0.5
