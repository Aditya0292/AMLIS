"""Conservative, deterministic SPY-only long/cash sizing and veto rules."""

from datetime import datetime, timedelta
from decimal import Decimal

from pydantic import Field

from libs.contracts import RiskDecision
from libs.contracts.models import Frozen
from libs.contracts.paper import PaperOrder, PaperPortfolio, PaperQuote, PaperRiskApproval, content_hash


class Limits(Frozen):
    initial_cash_cents: int = Field(gt=0, le=10**12)
    max_order_bps: int = Field(gt=0, le=10000)
    max_position_bps: int = Field(gt=0, le=10000)
    max_correlated_bps: int = Field(gt=0, le=10000)
    max_drawdown_bps: int = Field(gt=0, le=10000)
    kelly_fraction_bps: int = Field(gt=0, le=10000)
    fee_bps: int = Field(ge=0, lt=10000)
    quote_age_seconds: int = Field(gt=0, le=3600)
    approval_seconds: int = Field(gt=0, le=3600)

    def fee(self, notional: int) -> int:
        return (notional * self.fee_bps + 9999) // 10000


def quote_is_visible(quote: PaperQuote, now: datetime, limits: Limits) -> bool:
    return (
        now.utcoffset() is not None
        and quote.event_time <= quote.knowable_at <= now
        and now - quote.event_time <= timedelta(seconds=limits.quote_age_seconds)
    )


def assess_order(
    order: PaperOrder, quote: PaperQuote, portfolio: PaperPortfolio, now: datetime, limits: Limits
) -> PaperRiskApproval:
    draft = content_hash(order)
    notional = quote.price_cents * order.quantity
    equity = portfolio.cash_cents + portfolio.quantity * quote.price_cents
    peak = max(equity, portfolio.high_water_cents)
    expires = min(
        order.decided_at + timedelta(seconds=limits.approval_seconds),
        quote.event_time + timedelta(seconds=limits.quote_age_seconds),
    )
    reason: str | None = None
    if order.mode != "DEMO":
        reason = "LIVE execution is blocked"
    elif portfolio.halted:
        reason = "Paper kill switch is active"
    elif order.symbol != "SPY" or quote.symbol != order.symbol:
        reason = "Instrument outside paper scope"
    elif not quote_is_visible(quote, now, limits):
        reason = "Quote is stale or unavailable"
    elif not quote.knowable_at <= order.decided_at <= now <= expires:
        reason = "Order or quote is outside the approval interval"
    elif order.side == "sell":
        if order.quantity > portfolio.quantity or quote.price_cents < order.limit_cents:
            reason = "Sell exceeds holdings or limit"
        elif limits.fee(notional) >= notional:
            reason = "Sell proceeds do not cover fees"
    elif quote.price_cents > order.limit_cents or equity <= 0:
        reason = "Buy exceeds limit or account is insolvent"
    elif (peak - equity) * 10000 >= peak * limits.max_drawdown_bps:
        reason = "Maximum drawdown reached"
    elif notional + limits.fee(notional) > portfolio.cash_cents:
        reason = "Insufficient cash after fees"
    else:
        position = (portfolio.quantity + order.quantity) * quote.price_cents
        post_fee_equity = equity - limits.fee(notional)
        kelly = max(Decimal(0), 2 * Decimal(str(order.probability_up)) - 1)
        kelly_cap = int(equity * kelly * limits.kelly_fraction_bps / 10000)
        if notional > kelly_cap or notional * 10000 > equity * limits.max_order_bps:
            reason = "Order exceeds sizing cap"
        elif position * 10000 > post_fee_equity * min(limits.max_position_bps, limits.max_correlated_bps):
            reason = "Position exceeds single-name or correlated exposure cap"
    return PaperRiskApproval(
        order_ref=draft,
        quote_ref=content_hash(quote),
        expires_at=expires,
        decision=RiskDecision(
            prediction_ref=draft,
            routing_ref="paper-static-v1",
            position_size=order.quantity if reason is None else 0,
            approved=reason is None,
            reason=reason or "Approved within paper limits",
            limits_checked=(
                "mode",
                "kill_switch",
                "freshness",
                "expiry",
                "cash",
                "kelly",
                "exposure",
                "drawdown",
            ),
        ),
    )
