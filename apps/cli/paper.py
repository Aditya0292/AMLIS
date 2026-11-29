"""Trusted application composition for the offline SPY paper desk."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

import yaml

from libs.contracts import CoordinationMode, RegimeState, RoutingAction
from libs.contracts.paper import PaperOrder, PaperOutcome, PaperQuote
from services.compliance_gate.paper import assess_compliance, load_demo_rules
from services.data_plane.calendar import CalendarStore
from services.execution.paper import PaperDesk
from services.ledger.audit import verify_existing
from services.risk_gate.paper import Limits, assess_order
from services.router.calendar import PrefetchTarget, scheduled_prefetch
from services.router.static import route_research

_FIXTURE_MARK = datetime(2026, 11, 28, 14, 30, tzinfo=UTC)


def demo_route(mode: CoordinationMode, as_of: datetime = _FIXTURE_MARK) -> RoutingAction:
    state = RegimeState(
        timestamp=as_of,
        regime_probs=(1, 0, 0),
        shock_flag=False,
        shock_magnitude=0,
    )
    return route_research(state, tuple(CoordinationMode), lambda _role: (), requested=mode).action


def preview_calendar_route(
    mode: CoordinationMode, path: Path, as_of: datetime, lead: timedelta
) -> tuple[RoutingAction, tuple[PrefetchTarget, ...]]:
    with TemporaryDirectory(prefix="amlis-route-calendar-") as directory:
        store = CalendarStore(Path(directory) / "calendar.db")
        with path.open(encoding="utf-8", newline="") as source:
            store.load_csv(source)
        scheduled = scheduled_prefetch(store.as_of(as_of), as_of, lead)
    return demo_route(mode, as_of), scheduled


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


def full_demo(path: Path | None, mode: CoordinationMode) -> dict[str, object]:
    ledger = path if path is not None else Path(mkdtemp(prefix="amlis-demo-")) / "paper.db"
    with ledger.open("xb"):
        pass
    routing = demo_route(mode)
    first = demo(ledger, "demo-first", "DEMO")
    if first.fill_id is None:
        raise ValueError("Expected the initial synthetic paper fill")
    desk = open_desk(ledger, lambda: _FIXTURE_MARK)
    desk.set_halt(True)
    stopped = demo(ledger, "demo-stopped", "DEMO")
    if stopped.fill_id is not None or stopped.reason != "Paper kill switch is active":
        raise ValueError("Paper halt did not veto the synthetic proposal")
    desk.set_halt(False)
    resumed = demo(ledger, "demo-resumed", "DEMO", "reduce")
    if resumed.fill_id is None:
        raise ValueError("Paper execution did not resume")
    live = demo(ledger, "demo-live-veto", "LIVE")
    if live.fill_id is not None or "LIVE" not in live.reason:
        raise ValueError("LIVE execution was not vetoed")
    return {
        "ledger": str(ledger.resolve()),
        "audit_head": verify_existing(ledger, live.audit_head),
        "routing": routing.model_dump(mode="json"),
        "initial": first.model_dump(mode="json"),
        "halted": stopped.model_dump(mode="json"),
        "resumed": resumed.model_dump(mode="json"),
        "live_veto": live.model_dump(mode="json"),
    }
