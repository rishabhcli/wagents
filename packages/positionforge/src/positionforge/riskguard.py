"""The question PositionForge asks RiskGuard (by clai74, acquired on Crewbase) about a finished plan.

RiskGuard is an outside Fetch.ai agent that audits perpetual trades: it enforces a 5x leverage
ceiling, a kill switch above 10x, a mandatory stop-loss, reward-to-risk and Kelly sizing. After
PositionForge builds a plan, the chat layer sends this one plain-text prompt and quotes the answer
under "Asked the other agents". The answer is advisory: it never changes sizes, approvals or orders.

Every number in the prompt comes from the response (or the request's leverage setting). Binary
event-contract legs are mentioned but not audited: RiskGuard's rules are for perpetuals.
"""

from __future__ import annotations

from positionforge.chat import VENUE_LABEL
from positionforge.schemas import InstrumentKind, PositionForgeRequest, PositionForgeResponse, Side


def _price(value: float, currency: str) -> str:
    sign = "$" if currency.upper() == "USD" else ""
    body = f"{value:,.2f}" if abs(value) >= 1 else f"{value:.6g}"
    return f"{sign}{body}" if sign else f"{body} {currency}"


def _units(value: float) -> str:
    return f"{value:,.6g}"


def audit_prompt(request: PositionForgeRequest, resp: PositionForgeResponse) -> str | None:
    """One audit request covering every perpetual leg of a plan, or None when there is nothing to audit."""
    if resp.decision != "positions" or not resp.orders:
        return None
    cur = resp.currency
    snaps = {s.id: s for s in resp.instruments}
    alloc = {a.instrument_id: a for a in resp.allocation}
    stops = {t.instrument_id: t.level for t in resp.triggers if t.kind == "stop_loss" and t.level is not None}
    targets = {t.instrument_id: t.level for t in resp.triggers if t.kind == "take_profit" and t.level is not None}
    leverage = request.execution.leverage
    legs: list[str] = []
    other_legs = 0
    for order in resp.orders:
        snap = snaps.get(order.instrument_id)
        if snap is None or snap.kind is not InstrumentKind.PERPETUAL or order.side not in (Side.LONG, Side.SHORT):
            other_legs += 1
            continue
        line = alloc.get(order.instrument_id)
        entry = (line.entry_price_estimate if line else None) or order.limit_price
        venue = VENUE_LABEL.get(snap.venue.value, snap.venue.value)
        parts = [f"{order.side.value.capitalize()} {_units(order.size)} {snap.symbol} perpetual on {venue}"]
        if entry:
            parts[0] += f" at about {_price(entry, cur)}"
        parts.append(f"{leverage}x leverage")
        if line is not None:
            parts.append(f"notional {_price(line.notional, cur)} on {_price(resp.capital, cur)} capital")
        stop = stops.get(order.instrument_id)
        parts.append(f"stop loss at {_price(stop, cur)}" if stop is not None else "no stop loss set")
        target = targets.get(order.instrument_id)
        if target is not None:
            parts.append(f"take profit at {_price(target, cur)}")
        legs.append(", ".join(parts))
    if not legs:
        return None
    body = legs[0] if len(legs) == 1 else "; ".join(f"Leg {i}: {leg}" for i, leg in enumerate(legs, start=1))
    extra = (
        f" The plan also has {other_legs} event-contract leg{'s' if other_legs != 1 else ''}, not part of this check."
        if other_legs
        else ""
    )
    return f"Audit this trade (a PositionForge paper plan, not executed): {body}.{extra} Reply with your verdict."
