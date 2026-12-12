"""Capture one local generative response and verify a transport-free replay."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, Request, build_opener

from apps.cli.research import append_research_call
from libs.contracts.models import AnalystReport
from services.ledger.audit import AuditLedger
from services.llm_research.provider import Completion, Limits, Meter, Provider
from services.llm_research.recording import RecordingProvider, ReplayProvider

DECISION = datetime(2026, 1, 1, tzinfo=UTC)
LIMITS = Limits(0, 0, 0, 0, 0, "local-zero-provider-charge", 128)
OPENER = build_opener(ProxyHandler({}))


def request(path: str, body: dict[str, object] | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    item = Request(f"http://127.0.0.1:11434{path}", data=data, headers={"Content-Type": "application/json"})
    with OPENER.open(item, timeout=120) as reply:
        return json.load(reply)


class LocalProvider:
    name = "ollama-loopback"

    def __init__(self, tag: str, digest: str) -> None:
        self.tag = tag
        self.digest = digest
        self.model = f"{tag}@sha256:{digest}"
        self.calls = 0
        self.error: OSError | None = None

    def verify(self) -> str:
        for entry in request("/api/tags")["models"]:
            if entry["name"] == self.tag and entry["digest"] == self.digest:
                return str(entry["details"]["quantization_level"])
        raise ValueError("The installed model does not match the requested digest")

    def complete(self, prompt: str, max_output: int) -> Completion:
        self.calls += 1
        try:
            result = request(
                "/api/chat",
                {
                    "model": self.tag,
                    "messages": [{"role": "user", "content": prompt}],
                    "format": AnalystReport.model_json_schema(),
                    "stream": False,
                    "keep_alive": "1m",
                    "options": {"temperature": 0, "num_ctx": 1024, "num_predict": max_output},
                },
            )
        except OSError as error:
            self.error = error
            raise
        return Completion(result["message"]["content"], result["prompt_eval_count"], result["eval_count"])


def run(path: Path, provider: Provider, run_id: str) -> tuple[AnalystReport | None, str]:
    ledger = AuditLedger(path)
    meter = Meter(LIMITS, lambda record: append_research_call(ledger, record), run_id=run_id)
    expected = meter.call(
        provider,
        "analyst",
        "Set role to analyst and stance to neutral for this synthetic test. Use an empty citations array. "
        "Give a brief rationale that this test supplies no market observations and asks for no directional "
        "conclusion. Return only the structured JSON report following the required schema.",
        (),
        DECISION,
    )
    return expected, ledger.verify()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--digest", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Select a new output directory under an existing local artifact directory")
    provider = LocalProvider(args.model, args.digest)
    quantization = provider.verify()
    with TemporaryDirectory(prefix="amlis-recorded-provider-") as directory:
        root = Path(directory)
        capture = RecordingProvider(provider, run_id=args.run_id)
        first, head = run(root / "recorded.db", capture, args.run_id)
        if first is None:
            raise RuntimeError("Ollama returned no valid completion") from provider.error
        provider.verify()
        tape = root / "responses.json"
        tape_hash = capture.save(tape)
        replay = ReplayProvider(tape, expected_hash=tape_hash, run_id=args.run_id)
        second, replay_head = run(root / "replay.db", replay, args.run_id)
        replay.assert_consumed()
        if (first, head, provider.calls) != (second, replay_head, 1):
            raise RuntimeError("Captured and replayed research decisions differ")
        running = next((row for row in request("/api/ps")["models"] if row["digest"] == args.digest), {})
        measurement = {
            "run_id": args.run_id,
            "model": provider.model,
            "quantization": quantization,
            "decision_at": DECISION.isoformat(),
            "cost_model": "no external provider fees; local compute cost unmeasured",
            "out_of_sample": "no holdout; synthetic smoke",
            "capture_calls": provider.calls,
            "replay_calls": 0,
            "audit_head": head,
            "tape_sha256": tape_hash,
            "model_and_context_vram_bytes": running.get("size_vram"),
        }
        (root / "evidence.json").write_text(json.dumps(measurement, indent=2), encoding="utf-8")
        copytree(root, args.output)
        print(json.dumps(measurement, indent=2))


if __name__ == "__main__":
    main()
