"""Trusted application composition for the offline SPY paper desk."""

from collections.abc import Callable
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

import yaml

from libs.contracts import CoordinationMode, RegimeState, RoutingAction
from libs.contracts.paper import PaperOrder, PaperOutcome, PaperQuote
from services.compliance_gate.paper import assess_compliance, load_demo_rules
from services.execution.paper import PaperDesk
from services.risk_gate.paper import Limits, assess_order
from services.router.static import route_research

_FIXTURE_MARK = datetime(2026, 11, 28, 14, 30, tzinfo=UTC)


def demo_route(mode: CoordinationMode) -> RoutingAction:
    state = RegimeState(
        timestamp=_FIXTURE_MARK,
        regime_probs=(1, 0, 0),
        shock_flag=False,
        shock_magnitude=0,
    )
    return route_research(state, tuple(CoordinationMode), lambda _role: (), requested=mode).action


def open_desk(path: Path, clock: Callable[[], datetime]) -> PaperDesk:
    raw = files("libs.config").joinpath("defaults", "paper.yaml").read_text(encoding="utf-8")
    limits = Limits.model_validate(yaml.safe_load(raw))
    rules = load_demo_rules()
    return PaperDesk(
        path,
        lambda order, quote, state, now: assess_order(order, quote, state, now, limits),
        lambda order, risk, now: assess_compliance(order, risk, now, rules),
        clock,
        limits.initial_cash_cents,
        limits.fee,
    )


def demo(path: Path, request_id: str, mode: str, case: str = "pass") -> PaperOutcome:
    from apps.cli.assurance import assured_fixture

    mark = _FIXTURE_MARK
    order = PaperOrder.model_validate(
        dict(
            request_id=request_id,
            symbol="SPY",
            mode=mode,
            side="buy",
            quantity=10,
            limit_cents=10000,
            probability_up=0.7,
            decided_at=mark,
        )
    )
    quote = PaperQuote(symbol="SPY", price_cents=10000, event_time=mark, knowable_at=mark)
    return assured_fixture(path, order, quote, case)
