"""Causal routing replay orchestration and H7 evaluation."""

import json
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.resources import files
from math import expm1, log
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

import yaml
from pydantic import TypeAdapter

from apps.cli.quant import dataset, synthetic_bars
from apps.cli.research import _decision, append_research_call
from libs.common.model_registry import ModelRegistry
from libs.contracts import CoordinationMode
from libs.contracts.models import LLMCallRecord
from services.data_plane import PointInTimeStore
from services.ledger.audit import AuditLedger
from services.llm_research.config import load_research_config
from services.llm_research.provider import Meter
from services.llm_research.reflection import Outcome, Reflection
from services.quant_ensemble.trees import fit_trees
from services.regime.hmm import ReturnObservation, fit_regime
from services.regime.shock import fit_shocks
from services.risk_gate.research import authorize_research, research_mode_bounds
from services.rl_controller.policy import Policy, train
from services.rl_controller.replay import ArmOutcome, Replay, ReplayFrame
from services.rl_controller.reward import RewardTerms
from services.rl_controller.validation import overfit_probability, paired_interval

PARTITIONS = {"train": (100, 180), "validation": (185, 227), "holdout": (240, 358)}
SEEDS = (11, 12, 13, 14, 15)
ADAPTER = TypeAdapter(tuple[ReplayFrame, ...])


def _freeze_tape(registry: ModelRegistry, audit: AuditLedger, starting_head: str) -> dict[str, str]:
    bars = synthetic_bars(41, datetime(2025, 7, 1, 21, tzinfo=UTC))
    marks = [b.timestamp for b in bars]
    with TemporaryDirectory() as directory:
        store = PointInTimeStore(Path(directory) / "market.db")
        store.append(bars)
        rows = dataset(store, marks, "SPY")
    early = [rows[i] for i in range(50, 96)]
    quant = fit_trees([r.features for r in early], [r.label for r in early])
    history = tuple(
        ReturnObservation(b.knowable_at, log(b.close) - log(a.close))
        for a, b in zip(bars[:-1], bars[1:], strict=True)
    )
    hmm, detector = fit_regime(history, marks[99]), fit_shocks(history, marks[99])
    research = load_research_config()

    def log_call(record: LLMCallRecord) -> None:
        append_research_call(audit, record)

    modes = research_mode_bounds()
    arms = dict(zip(modes[1:], ("single", "debate"), strict=True))
    meters = {
        arm: Meter(research.limits, log_call, run_id=f"routing-v1:{starting_head}:{arm}")
        for arm in arms.values()
    }
    memories = {arm: Reflection() for arm in arms.values()}
    pending: dict[str, deque[Outcome]] = {arm: deque() for arm in arms.values()}
    tape: dict[int, ReplayFrame] = {}
    regime = candidate = streak = 0
    quiet = 2
    for i in range(100, 358):
        row = rows[i]
        probs = hmm.filter(history, row.decision)
        next_candidate = max(range(3), key=probs.__getitem__)
        if next_candidate != candidate:
            candidate, streak = next_candidate, 0
        streak += 1
        if streak >= 3:
            regime = candidate
        flagged = detector.score(history, row.decision).flagged
        onset = flagged and quiet >= 2
        quiet = 0 if flagged else quiet + 1
        approved = authorize_research("SPY", row.decision, enabled=True).approved
        outcomes = [
            ArmOutcome(mode=modes[0], long=approved and quant.probability(row.features) >= 0.5, microusd=0)
        ]
        for mode, arm in arms.items():
            memory, meter = memories[arm], meters[arm]
            while pending[arm] and pending[arm][0].knowable_at <= row.decision:
                memory.observe(pending[arm].popleft(), row.decision)
            before = meter.spent
            hold = approved and _decision(arm, row, research, meter, memory, audit)
            outcomes.append(ArmOutcome(mode=mode, long=hold, microusd=meter.spent - before))
            if approved:
                pending[arm].append(Outcome(row.decision, marks[i + 2], hold == bool(row.label)))
        frame = ReplayFrame(
            decision=row.decision,
            maturity=marks[i + 2],
            regime=regime,
            shock_onset=onset,
            approved=approved,
            entry=row.entry,
            exit=row.exit,
            outcomes=tuple(outcomes),
        )
        tape[i] = frame
        audit.append(frame.model_dump_json())
    return {
        key: registry.publish(ADAPTER.dump_json(tuple(tape[i] for i in range(start, end))))
        for key, (start, end) in PARTITIONS.items()
    }


def _evaluate(
    replay: Replay, select: Callable[[int, str], CoordinationMode]
) -> tuple[tuple[float, ...], float, int]:
    state = replay.reset()
    rewards = []
    growth = 0.0
    cost = 0
    for frame in replay.frames:
        action = select(state, frame.decision.isoformat())
        successor, result, _ = replay.step(action)
        rewards.append(result.reward)
        growth += result.growth
        cost += result.microusd
        if successor is not None:
            state = successor
    return tuple(rewards), expm1(growth), cost


def routing_benchmark(directory: Path, device: str) -> str:
    registry = ModelRegistry(directory)
    audit = AuditLedger(directory / "routing-audit.db")
    refs = _freeze_tape(registry, audit, audit.verify())
    audit.append(json.dumps({"frozen_partitions": refs}, sort_keys=True))
    modes = research_mode_bounds()
    reward_config = files("libs.config").joinpath("defaults", "routing.yaml").read_text(encoding="utf-8")
    terms = TypeAdapter(RewardTerms).validate_python(yaml.safe_load(reward_config))

    def read(partition: str) -> Replay:
        audit.append(json.dumps({"read_partition": partition, "sha256": refs[partition]}))
        return Replay(ADAPTER.validate_json(registry.read(refs[partition])), modes, terms)

    training = read("train")
    validation = read("validation")
    models = []
    for seed in SEEDS:
        model = train(training, validation.frames[0].decision, refs["train"], seed, device)
        digest = registry.publish(model.model_dump_json().encode())
        models.append((f"fitted-Q seed {seed}", Policy.model_validate_json(registry.read(digest)), digest))

    def static(mode: CoordinationMode) -> Callable[[int, str], CoordinationMode]:
        return lambda _state, _reference: mode

    def policy(model: Policy, digest: str) -> Callable[[int, str], CoordinationMode]:
        return lambda state, reference: model.route(state, reference, digest).coordination_mode

    candidates = {mode.value: static(mode) for mode in modes}
    candidates.update({name: policy(model, digest) for name, model, digest in models})
    pbo = overfit_probability(tuple(_evaluate(validation, choose)[0] for choose in candidates.values()))
    audit.append(json.dumps({"overfit_probability": pbo, "accepted_development": pbo < 0.2}))
    held = read("holdout")
    results = {name: _evaluate(held, choose) for name, choose in candidates.items()}
    fitted = [results[name][0] for name, _, _ in models]
    learned = tuple(fmean(column) for column in zip(*fitted, strict=True))
    intervals = {
        mode.value: paired_interval(
            tuple(a - b for a, b in zip(learned, results[mode.value][0], strict=True))
        )
        for mode in modes
    }
    accepted = pbo < 0.2 and all(lower > 0 for lower, _ in intervals.values())
    audit.append(
        json.dumps(
            {
                "h7_supported": accepted,
                "intervals": intervals,
                "candidate_policies": {name: digest for name, _, digest in models},
                "eligible_policy_versions": [digest for _, _, digest in models] if accepted else [],
            }
        )
    )
    lines = [
        f"Synthetic SPY routing replay | {device} | ADR-0005",
        f"OOS decisions {held.frames[0].decision.isoformat()} to {held.frames[-1].decision.isoformat()}",
        f"Final maturity {held.frames[-1].maturity.isoformat()} | "
        f"{terms.fee_bps:g} bps per side | zero slippage/dividends/yield",
        f"Mean composite log reward | mock research notional USD {terms.research_notional:,.0f}",
        "Policy                          Reward      Net return    Simulated micro-USD",
    ]
    for name, (score, net, cost) in results.items():
        lines.append(f"{name:29} {fmean(score):+12.7f} {net:+12.2%} {cost:21d}")
    means = [fmean(values) for values in fitted]
    lines.append(f"Learned seed mean {fmean(means):+.7f} | worst {min(means):+.7f} | best {max(means):+.7f}")
    for name, (lower, upper) in intervals.items():
        lines.append(f"Paired 95% block interval vs {name} [{lower:+.7f}, {upper:+.7f}]")
    lines.append(f"Development CSCV fraction {pbo:.2f} | H7 {'supported' if accepted else 'not supported'}")
    lines.append(f"Holdout SHA-256 {refs['holdout']} | Audit head {audit.verify()}")
    return "\n".join(lines)
