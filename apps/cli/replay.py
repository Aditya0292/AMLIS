"""Compose a deterministic synthetic SPY decision and paper execution replay."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from inspect import getsource
from pathlib import Path
from tempfile import TemporaryDirectory

from apps.cli.assurance import submit_assured
from apps.cli.replay_ensemble import EnsembleReplay, load_ensemble_replay, recorded_debate
from apps.cli.research import append_research_call
from libs.common.model_registry import ModelRegistry
from libs.contracts import CoordinationMode, OHLCVBar, RegimeState
from libs.contracts.models import AnalystReport, LLMCallRecord, ResearchEvidence
from libs.contracts.paper import PaperOrder, PaperQuote
from services.calibration.reliability import CalibrationSample, Signal, fit_reliability
from services.data_plane import PointInTimeStore
from services.data_plane.calendar import CalendarStore
from services.feature_plane.technical import technical_features
from services.ledger.audit import AuditLedger
from services.llm_research.debate import trace_original_citations
from services.llm_research.free_hosted import FREE_MODELS
from services.llm_research.mock import MockProvider
from services.llm_research.provider import Completion, Limits, Meter, Provider
from services.llm_research.recording import RecordingProvider, ReplayProvider
from services.quant_ensemble.trees import BoostedTrees, Stump
from services.router.calendar import scheduled_prefetch
from services.router.static import route_research
from services.system1.serving import AdvisoryRequest, ModelAdvisory
from services.trust_assurance.verifier import Evidence, NumericClaim

_FIRST = datetime(2026, 1, 5, 21, tzinfo=UTC)
_LIMITS = Limits(1, 2, 4096, 8192, 16384, "synthetic-replay-microusd-v1", 128, retry_attempts=1)
_HOSTED_LIMITS = Limits(0, 0, 0, 0, 0, "hosted-free-v1", 512, retry_attempts=1)
_MODE = CoordinationMode.QUANT_PLUS_ONE_LLM
_QUANT = BoostedTrees(intercept=0.0, stumps=(Stump(feature=0, threshold=0.5, left=-2.0, right=2.0),))


class ReplayFixtureProvider(MockProvider):
    """One transient error, one valid reply, then an outage for both attempts."""

    def __init__(self) -> None:
        super().__init__("synthetic-replay-v1")
        self.attempts = 0

    def complete(self, prompt: str, max_output: int) -> Completion:
        self.attempts += 1
        if self.attempts != 2:
            raise OSError("Synthetic provider unavailable")
        return super().complete(prompt, max_output)


def _write(ledger: AuditLedger, kind: str, **fields: object) -> None:
    ledger.append(json.dumps({"kind": kind, **fields}, sort_keys=True, allow_nan=False))


def _bars() -> tuple[OHLCVBar, ...]:
    start = _FIRST - timedelta(days=50)
    return tuple(
        OHLCVBar(
            symbol="SPY",
            timestamp=mark,
            knowable_at=mark,
            open=price,
            high=price,
            low=price,
            close=price,
            volume=1000,
        )
        for i in range(52)
        for mark, price in [(start + timedelta(days=i), 100 + i)]
    )


def _decide(
    ledger: AuditLedger,
    store: PointInTimeStore,
    meter: Meter,
    provider: Provider,
    mark: datetime,
    records: list[LLMCallRecord],
    ensemble: EnsembleReplay | None,
    *,
    calendar: CalendarStore | None = None,
    lead_minutes: int = 30,
    shadow_advisories: Sequence[ModelAdvisory] = (),
) -> None:
    bars = store.as_of("SPY", mark)
    last = bars[-1]
    features = {item.name: float(item.value) for item in technical_features(bars, "SPY", mark)}
    quant = round(
        _QUANT.probability(
            (
                features["rsi_14"] / 100,
                last.close / features["sma_20"] - 1,
                last.close / features["sma_50"] - 1,
                features["macd_hist"] / last.close,
                features["volatility_20"],
            )
        ),
        8,
    )
    request_id = f"synthetic-{mark.date().isoformat()}"
    mark_text = mark.isoformat()
    evidence_id = f"close:{mark_text}"
    close_cents = round(last.close * 100)
    momentum = "signal=positive" if last.close > bars[-6].close else "signal=negative"
    item = ResearchEvidence(
        evidence_id=evidence_id,
        source="technical",
        knowable_at=last.knowable_at,
        text=momentum,
    )
    state = RegimeState(timestamp=mark, regime_probs=(1, 0, 0), shock_flag=False, shock_magnitude=0)
    mode = _MODE
    context: tuple[ResearchEvidence, ...] = (item,)
    prefetch_targets = (
        scheduled_prefetch(calendar.as_of(mark), mark, timedelta(minutes=lead_minutes))
        if calendar is not None
        else ()
    )
    if ensemble is not None:
        quant, state = ensemble.infer(bars, mark)
        mode = CoordinationMode.FULL_DEBATE
        fundamental_signal = "signal=positive" if last.close > features["sma_50"] else "signal=negative"
        calendar_text = (
            "Scheduled: " + ", ".join(f"{t.event_id}@{t.event_time.isoformat()}" for t in prefetch_targets)
            if prefetch_targets
            else "No scheduled macro event in synthetic window"
        )
        context += (
            ResearchEvidence(
                evidence_id=f"fundamental:{mark_text}",
                source="fundamental",
                knowable_at=last.knowable_at,
                text=fundamental_signal,
            ),
            ResearchEvidence(
                evidence_id=f"calendar:{mark_text}",
                source="calendar",
                knowable_at=mark,
                text=calendar_text,
            ),
            ResearchEvidence(
                evidence_id=f"shock:{mark_text}",
                source="shock",
                knowable_at=mark,
                text="Market anomaly detected" if state.shock_flag else "No market anomaly detected",
            ),
        )
    route = route_research(
        state, (mode,), lambda role: tuple(e for e in context if e.source == role), requested=mode
    )
    _write(
        ledger,
        "replay_intent",
        request_id=request_id,
        decision_at=mark_text,
        quant_probability=quant,
        route=route.action.model_dump(mode="json"),
        evidence_ref=evidence_id,
        **(
            {"scheduled_prefetch": [t.model_dump(mode="json") for t in prefetch_targets]}
            if calendar is not None
            else {}
        ),
        **(
            {
                "regime": {
                    **state.model_dump(mode="json"),
                    "regime_probs": [round(value, 8) for value in state.regime_probs],
                    "shock_magnitude": round(state.shock_magnitude, 8),
                }
            }
            if ensemble is not None
            else {}
        ),
    )
    if shadow_advisories:
        shadow_state = f"symbol=SPY;mark={mark_text};quant={quant:.4f};shock={state.shock_flag}"
        shadow_results = [
            advisory.predict(AdvisoryRequest(state=shadow_state)).model_dump(mode="json")
            for advisory in shadow_advisories
        ]
        _write(
            ledger,
            "system1_shadow",
            request_id=request_id,
            decision_at=mark_text,
            advisories=shadow_results,
        )
    reports: tuple[AnalystReport, ...] = ()
    if ensemble is None:
        report = meter.call(
            provider,
            "technical",
            "Assess the supplied synthetic technical signal.",
            route.prefetched,
            mark,
        )
    else:
        reports = recorded_debate(meter, provider, mark, route.prefetched)
        report = reports[-1] if len(reports) == 8 and reports[-1].role == "facilitator" else None
    _write(
        ledger,
        "replay_research",
        request_id=request_id,
        decision_at=mark_text,
        report=report.model_dump(mode="json") if report else None,
        attempts=sum(record.status == "started" for record in records),
        unavailable=sum(record.status == "unavailable" for record in records),
        simulated_cost_microusd=meter.decision_spent,
        **({"reports": [r.model_dump(mode="json") for r in reports]} if ensemble is not None else {}),
    )
    if report is None:
        _write(
            ledger,
            "replay_abstention",
            request_id=request_id,
            decision_at=mark_text,
            reason="research unavailable",
        )
        return

    signal = {"bull": 0.85, "neutral": 0.5, "bear": 0.15}[report.stance]
    trace = Evidence(evidence_id, "SPY", "close", close_cents, "cents", mark, last.knowable_at)
    grounded = evidence_id in report.citations
    if ensemble is not None:
        grounded = report.stance == "bull" and evidence_id in trace_original_citations(report, reports)
    claims = (NumericClaim(evidence_id, "close", close_cents, "cents"),) if grounded else ()
    first_mark = ensemble.marks[0] if ensemble is not None else _FIRST
    earlier = first_mark - timedelta(days=210)
    calibration = fit_reliability(
        tuple(
            CalibrationSample(0.9, earlier + timedelta(days=i), earlier + timedelta(days=i + 2), i < 180)
            for i in range(200)
        ),
        first_mark - timedelta(days=1),
    )
    order = PaperOrder(
        request_id=request_id,
        symbol="SPY",
        mode="DEMO",
        side="buy",
        quantity=10,
        limit_cents=close_cents,
        probability_up=quant,
        decided_at=mark,
    )
    quote = PaperQuote(symbol="SPY", price_cents=close_cents, event_time=mark, knowable_at=last.knowable_at)
    outcome = submit_assured(
        ledger.path,
        order,
        quote,
        (Signal("quant", quant, mark), Signal("research", signal, mark)),
        calibration,
        claims,
        (trace,),
        lambda: mark,
    )
    _write(
        ledger,
        "replay_outcome",
        request_id=request_id,
        decision_at=mark_text,
        outcome=outcome.model_dump(mode="json"),
    )


def _run(
    path: Path,
    store: PointInTimeStore,
    provider: Provider,
    run_id: str,
    models: dict[str, str],
    ensemble: EnsembleReplay | None,
    *,
    calendar: CalendarStore | None = None,
    lead_minutes: int = 30,
    shadow_advisories: Sequence[ModelAdvisory] = (),
) -> str:
    ledger = AuditLedger(path)
    records: list[LLMCallRecord] = []
    snapshot = {"snapshot_sha256": ensemble.snapshot_sha256} if ensemble is not None else {}
    _write(ledger, "replay_manifest", run_id=run_id, model_sha256=models, synthetic=True, **snapshot)

    def audit(call: LLMCallRecord) -> None:
        append_research_call(ledger, call)
        records.append(call)

    limits = _HOSTED_LIMITS if (provider.name, provider.model) in FREE_MODELS else _LIMITS
    meter = Meter(limits, audit, run_id=run_id)
    marks = ensemble.marks if ensemble is not None else (_FIRST, _FIRST + timedelta(days=1))
    for mark in marks:
        records.clear()
        _decide(
            ledger,
            store,
            meter,
            provider,
            mark,
            records,
            ensemble,
            calendar=calendar,
            lead_minutes=lead_minutes,
            shadow_advisories=shadow_advisories,
        )
    return ledger.verify()


def run_replay(
    output: Path,
    run_id: str,
    *,
    tape: Path | None = None,
    tape_hash: str | None = None,
    quant_registry: Path | None = None,
    quant_hash: str | None = None,
    snapshot_hash: str | None = None,
    provider: Provider | None = None,
    calendar_csv: Path | None = None,
    lead_minutes: int = 30,
    shadow_advisories: Sequence[ModelAdvisory] = (),
) -> dict[str, object]:
    if not run_id.strip() or (tape is None) != (tape_hash is None):
        raise ValueError("Supply a run ID and either both tape inputs or neither")
    if provider is not None and tape is not None:
        raise ValueError("Cannot combine a live provider with a recorded tape")
    if (quant_registry is None) != (quant_hash is None):
        raise ValueError("Supply both the quant registry and pinned quant hash")
    if snapshot_hash is not None and quant_hash is None:
        raise ValueError("A synthetic snapshot requires a pinned quant bundle")
    ensemble = (
        load_ensemble_replay(ModelRegistry(quant_registry), quant_hash, snapshot_hash)
        if quant_registry is not None and quant_hash is not None
        else None
    )
    output.mkdir()
    models = {
        "synthetic_tree": sha256(_QUANT.model_dump_json().encode()).hexdigest(),
        "synthetic_research_fixture": sha256(
            (getsource(MockProvider) + getsource(ReplayFixtureProvider)).encode()
        ).hexdigest(),
    }
    if ensemble is not None and quant_hash is not None:
        models = {
            "trained_synthetic_quant": quant_hash,
            "synthetic_research_fixture": sha256(getsource(MockProvider).encode()).hexdigest(),
        }
    if provider is not None:
        models["research_provider"] = f"{provider.name}:{provider.model}"
    with TemporaryDirectory(prefix="amlis-pipeline-capture-") as directory:
        staging = Path(directory)
        store = PointInTimeStore(staging / "market.db")
        store.append(ensemble.bars if ensemble is not None else _bars())
        calendar: CalendarStore | None = None
        if calendar_csv is not None:
            calendar = CalendarStore(staging / "calendar.db")
            with calendar_csv.open(encoding="utf-8", newline="") as source:
                calendar.load_csv(source)
        if provider is not None:
            fixture: Provider = provider
        elif ensemble is not None:
            fixture = MockProvider("synthetic-ensemble-v1")
        else:
            fixture = ReplayFixtureProvider()
        captured_head = None
        if tape is None:
            capture = RecordingProvider(fixture, run_id=run_id)
            captured_head = _run(
                staging / "captured.db",
                store,
                capture,
                run_id,
                models,
                ensemble,
                calendar=calendar,
                lead_minutes=lead_minutes,
                shadow_advisories=shadow_advisories,
            )
            tape = output / "responses.json"
            tape_hash = capture.save(tape)
        assert tape_hash is not None
        replay = ReplayProvider(tape, expected_hash=tape_hash, run_id=run_id)
        if (replay.name, replay.model) != (fixture.name, fixture.model):
            if (replay.name, replay.model) not in FREE_MODELS:
                raise ValueError("The response tape must identify the synthetic replay fixture")
            models["research_provider"] = f"{replay.name}:{replay.model}"
        head = _run(
            output / "paper.db",
            store,
            replay,
            run_id,
            models,
            ensemble,
            calendar=calendar,
            lead_minutes=lead_minutes,
            shadow_advisories=shadow_advisories,
        )
        replay.assert_consumed()
        if captured_head is not None and captured_head != head:
            raise ValueError("Synthetic capture and replay heads differ")
    evidence = {
        "run_id": run_id,
        "synthetic": True,
        "model_sha256": models,
        "tape_sha256": tape_hash,
        "ledger_head": head,
    }
    if ensemble is not None:
        evidence["snapshot_sha256"] = ensemble.snapshot_sha256
    (output / "evidence.json").write_bytes((json.dumps(evidence, sort_keys=True, indent=2) + "\n").encode())
    return evidence
