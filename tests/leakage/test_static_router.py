from datetime import UTC, datetime, timedelta

import pytest

from libs.common.pit import LookAheadError
from libs.contracts import CoordinationMode, RegimeState
from libs.contracts.models import ResearchEvidence
from services.router.static import route_research


def test_all_four_routes_and_read_allowlist() -> None:
    t = datetime(2026, 11, 28, tzinfo=UTC)
    state = RegimeState(timestamp=t, regime_probs=(0.7, 0.2, 0.1), shock_flag=False, shock_magnitude=0)

    def read(role: str) -> tuple[ResearchEvidence, ...]:
        return (ResearchEvidence(evidence_id=role, source=role, knowable_at=t, text="fixture"),)

    for mode in CoordinationMode:
        route = route_research(state, tuple(CoordinationMode), read, requested=mode)
        assert route.action.coordination_mode == mode
        assert route.action.policy_version == "static-v1"
        assert len(route.prefetched) == dict(zip(CoordinationMode, (0, 1, 4, 5), strict=True))[mode]
    with pytest.raises(ValueError, match="approved"):
        route_research(state, (CoordinationMode.QUANT_ONLY,), read, requested=CoordinationMode.FULL_DEBATE)
    with pytest.raises(LookAheadError):
        route_research(
            state,
            tuple(CoordinationMode),
            lambda role: (read(role)[0].model_copy(update={"knowable_at": t + timedelta(seconds=1)}),),
            requested=CoordinationMode.QUANT_PLUS_ONE_LLM,
        )
