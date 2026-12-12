from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from apps.cli.research import append_research_call
from services.ledger.audit import AuditLedger
from services.llm_research.free_hosted import FREE_MODELS, FreeHostedProvider, HostedReply
from services.llm_research.provider import Completion, Limits, Meter, Provider
from services.llm_research.recording import RecordingProvider, ReplayProvider

GROQ_MODEL = "openai/gpt-oss-120b"


def test_unlisted_model_and_unconfirmed_account_are_rejected_before_dispatch() -> None:
    def transport(model: str, prompt: str, limit: int) -> HostedReply:
        pytest.fail("Rejected requests cannot reach the transport")

    with pytest.raises(ValueError, match="allowlist"):
        FreeHostedProvider("groq", "paid", transport, billing_disabled_confirmed=True)
    with pytest.raises(ValueError, match="cannot bill"):
        FreeHostedProvider("groq", GROQ_MODEL, transport, billing_disabled_confirmed=False)


@pytest.mark.parametrize(
    ("model", "cost"),
    [(GROQ_MODEL, Decimal("0.0000001")), (GROQ_MODEL, Decimal("NaN")), ("substitute", Decimal(0))],
)
def test_invalid_reported_cost_or_model_halts_adapter(model: str, cost: Decimal) -> None:
    attempts = 0

    def transport(requested_model: str, prompt: str, limit: int) -> HostedReply:
        nonlocal attempts
        attempts += 1
        return HostedReply(model, Completion("synthetic", 1, 1), cost)

    provider = FreeHostedProvider("groq", GROQ_MODEL, transport, billing_disabled_confirmed=True)
    with pytest.raises(ValueError, match="verification"):
        provider.complete("synthetic", 1)
    with pytest.raises(ValueError, match="halted"):
        provider.complete("synthetic", 1)
    assert attempts == 1


@pytest.mark.parametrize(("name", "model"), sorted(FREE_MODELS))
def test_free_completion_records_and_replays_without_transport(tmp_path: Path, name: str, model: str) -> None:
    expected = Completion(
        '{"role":"technical","stance":"neutral","rationale":"Synthetic","citations":[]}',
        1,
        1,
    )
    attempts = 0
    run_id = "free-tier-smoke"

    def run(provider: Provider, path: Path) -> str:
        ledger = AuditLedger(path)
        limits = Limits(0, 0, 0, 0, 0, "free-hosted-smoke", 128)
        meter = Meter(limits, lambda record: append_research_call(ledger, record), run_id=run_id)
        report = meter.call(provider, "technical", "synthetic", (), datetime(2026, 1, 1, tzinfo=UTC))
        assert report is not None
        assert meter.spent == 0
        return ledger.verify()

    def transport(requested_model: str, prompt: str, limit: int) -> HostedReply:
        nonlocal attempts
        attempts += 1
        assert requested_model == model
        assert '"instruction": "synthetic"' in prompt
        assert limit == 128
        return HostedReply(model, expected, Decimal(0) if name == "openrouter" else None)

    guarded = FreeHostedProvider(name, model, transport, billing_disabled_confirmed=True)
    recording = RecordingProvider(guarded, run_id=run_id)
    head = run(recording, tmp_path / "recorded.db")
    tape = tmp_path / "responses.json"
    digest = recording.save(tape)
    replay = ReplayProvider(tape, expected_hash=digest, run_id=run_id)
    assert run(replay, tmp_path / "replayed.db") == head
    replay.assert_consumed()
    assert attempts == 1


def test_openrouter_requires_reported_cost() -> None:
    model = "nvidia/nemotron-3-ultra-550b-a55b:free"

    def transport(requested_model: str, prompt: str, limit: int) -> HostedReply:
        return HostedReply(model, Completion("synthetic", 1, 1), None)

    provider = FreeHostedProvider("openrouter", model, transport, billing_disabled_confirmed=True)
    with pytest.raises(ValueError, match="verification"):
        provider.complete("synthetic", 1)
