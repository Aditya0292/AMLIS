"""Deterministic research routing and a read-only prefetch interface."""

from collections.abc import Callable
from dataclasses import dataclass

from libs.common.pit import assert_point_in_time
from libs.contracts import CoordinationMode, RegimeState, RoutingAction
from libs.contracts.models import ResearchEvidence

_ROLES = {
    CoordinationMode.QUANT_ONLY: (),
    CoordinationMode.QUANT_PLUS_ONE_LLM: ("technical",),
    CoordinationMode.FULL_DEBATE: ("technical", "fundamental", "calendar", "shock"),
    CoordinationMode.FRONTIER_REVIEW: ("technical", "fundamental", "calendar", "shock", "cross_asset"),
}


@dataclass(frozen=True)
class Route:
    action: RoutingAction
    prefetched: tuple[ResearchEvidence, ...]


def route_research(
    state: RegimeState,
    allowed: tuple[CoordinationMode, ...],
    read: Callable[[str], tuple[ResearchEvidence, ...]],
    *,
    requested: CoordinationMode | None = None,
) -> Route:
    mode = requested if requested is not None else CoordinationMode.QUANT_ONLY
    if type(mode) is not CoordinationMode or mode not in allowed:
        raise ValueError("Routing mode outside the approved research scope")
    evidence = []
    seen = set()
    for role in _ROLES[mode]:
        selected = read(role)
        if len(selected) > 8:
            raise ValueError("Prefetch channel exceeds its evidence limit")
        for item in selected:
            assert_point_in_time(item.knowable_at, state.timestamp)
            if item.source != role or item.evidence_id in seen:
                raise ValueError("Prefetched evidence channel or identity mismatch")
            evidence.append(item)
            seen.add(item.evidence_id)
    return Route(
        RoutingAction(
            regime_state_ref=state.timestamp.isoformat(),
            coordination_mode=mode,
            signal_weights={},
            threshold_adjustments={},
            policy_version="static-v1",
        ),
        tuple(evidence),
    )
