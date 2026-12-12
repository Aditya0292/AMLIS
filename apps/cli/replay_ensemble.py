"""Trained quant and regime inference for the synthetic replay."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from itertools import pairwise
from math import log

from apps.cli.quant import Bundle, bar_snapshot, quant_inputs, synthetic_bars
from libs.common.model_registry import ModelRegistry
from libs.common.pit import assert_point_in_time
from libs.contracts import KnowledgeRef, OHLCVBar, RegimeState
from libs.contracts.models import AnalystReport, ResearchEvidence
from services.llm_research.analysts import for_analyst
from services.llm_research.config import load_research_config
from services.llm_research.debate import (
    ADVISORY_ROLES,
    DEBATE_ROLES,
    build_role_prompt,
    debate_evidence,
)
from services.llm_research.graph import compile_research
from services.llm_research.provider import Meter, Provider
from services.quant_ensemble.trees import FEATURES
from services.regime.assessment import assess
from services.regime.hmm import ReturnObservation, VolatilityHMM, fit_regime
from services.regime.shock import ShockAutoencoder, fit_shocks

ANALYST_ROLES = ("technical", "fundamental", "calendar", "shock")


@dataclass(frozen=True)
class EnsembleReplay:
    bundle: Bundle
    bars: tuple[OHLCVBar, ...]
    snapshot_sha256: str
    marks: tuple[datetime, datetime]
    hmm: VolatilityHMM
    shock_detector: ShockAutoencoder

    def infer(self, bars: tuple[OHLCVBar, ...], cutoff: datetime) -> tuple[float, RegimeState]:
        assert_point_in_time(self.bundle.calibration_through, cutoff)
        features, history, _ = quant_inputs(bars, self.bundle.symbol, cutoff)
        tree = self.bundle.tree.probability(features)
        sequence = self.bundle.temporal.probability(history)
        regime = assess(
            self.hmm,
            self.shock_detector,
            _returns(bars),
            lambda _: (),
            bars[-2].knowable_at,
            cutoff,
        )
        return round(self.bundle.blender.probability(tree, sequence), 8), regime.state


def _returns(bars: tuple[OHLCVBar, ...]) -> tuple[ReturnObservation, ...]:
    return tuple(ReturnObservation(b.knowable_at, log(b.close / a.close)) for a, b in pairwise(bars))


def load_ensemble_replay(
    registry: ModelRegistry,
    digest: str,
    snapshot_digest: str | None,
) -> EnsembleReplay:
    bundle = Bundle.model_validate_json(registry.read(digest))
    bars = (
        tuple(OHLCVBar.model_validate_json(line) for line in registry.read(snapshot_digest).splitlines())
        if snapshot_digest is not None
        else synthetic_bars()
    )
    if len(bars) != 360 or any(b.symbol != "SPY" or b.timestamp != b.knowable_at for b in bars):
        raise ValueError("Expected the 360 synthetic SPY bars with fixture availability")
    if any(a.timestamp >= b.timestamp for a, b in pairwise(bars)):
        raise ValueError("Synthetic SPY bars must be in increasing timestamp order")
    marks = (bars[273].timestamp, bars[274].timestamp)
    if (bundle.protocol, bundle.symbol, bundle.features) != ("ADR-0004/v1", "SPY", FEATURES) or not bars[
        0
    ].timestamp <= bundle.train_through <= bundle.calibration_through < marks[0]:
        raise ValueError("Quant bundle is incompatible with the synthetic SPY replay")
    prefix = bar_snapshot(b for b in bars if b.knowable_at <= bundle.calibration_through)
    if sha256(prefix).hexdigest() != bundle.training_data_sha256:
        raise ValueError("Quant bundle was trained on a different synthetic input snapshot")
    returns = _returns(bars)
    cutoff = bundle.calibration_through
    return EnsembleReplay(
        bundle,
        bars,
        sha256(bar_snapshot(bars)).hexdigest(),
        marks,
        fit_regime(returns, cutoff),
        fit_shocks(returns, cutoff),
    )


def recorded_debate(
    meter: Meter,
    provider: Provider,
    mark: datetime,
    evidence: tuple[ResearchEvidence, ...],
    *,
    include_advisory: bool = False,
    reflection_summary: str = "",
    knowledge: tuple[tuple[KnowledgeRef, str], ...] = (),
) -> tuple[AnalystReport, ...]:
    config = load_research_config()

    def stage(role: str) -> Callable[[tuple[AnalystReport, ...]], AnalystReport | None]:
        def run(history: tuple[AnalystReport, ...]) -> AnalystReport | None:
            if role == "facilitator":
                inputs = debate_evidence(tuple(r for r in history if r.role in DEBATE_ROLES[:3]), mark)
            elif role == "trader":
                inputs = debate_evidence(
                    tuple(r for r in history if r.role in ("facilitator", *ADVISORY_ROLES[:3])),
                    mark,
                )
            elif role in (*DEBATE_ROLES, *ADVISORY_ROLES):
                inputs = evidence + debate_evidence(history, mark)
            else:
                inputs = for_analyst(evidence, role, mark)
            prompt = build_role_prompt(
                config.prompts[role],
                reflection=reflection_summary,
                knowledge=knowledge,
            )
            return meter.call(provider, role, prompt, inputs, mark)

        return run

    roles = ANALYST_ROLES + DEBATE_ROLES + (ADVISORY_ROLES if include_advisory else ())
    return compile_research(tuple((role, stage(role)) for role in roles))({"history": ()})["history"]
