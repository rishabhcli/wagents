"""Exact order construction and pre-trade validation."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from positionforge.costs import round_down, round_to_tick
from positionforge.execution.testnet import perp_order_body, prediction_order_body
from positionforge.schemas import (
    ExecutionModeLabel,
    InstrumentKind,
    InstrumentSnapshot,
    PaperOrder,
    PositionForgeRequest,
    Side,
    Venue,
)


def client_order_id(portfolio_id: str, index: int, instrument_id: str) -> str:
    raw = f"pf-{portfolio_id[-10:]}-{index:02d}-{instrument_id}"
    return re.sub(r"[^A-Za-z0-9_-]", "-", raw)[:64]


def action_for(side: Side) -> str:
    return "sell" if side is Side.SHORT else "buy"


def limit_price_for(snapshot: InstrumentSnapshot, side: Side, offset_bps: float) -> float | None:
    label = {Side.LONG: "perp", Side.SHORT: "perp", Side.YES: "yes", Side.NO: "no"}[side]
    book = next((b for b in snapshot.books if b.side_label == label), None)
    if book is None:
        return None
    buy = side is not Side.SHORT
    levels = book.asks if buy else book.bids
    if not levels:
        return None
    touch = levels[0].price
    if snapshot.kind is InstrumentKind.BINARY:
        tick = snapshot.tick_size or 0.01
        payout = snapshot.terms.payout_per_contract if snapshot.terms else 1.0
        price = round_to_tick(touch + max(tick, touch * offset_bps / 10_000), tick, up=True)
        return min(max(price, tick), payout - tick)
    factor = 1 + offset_bps / 10_000 if buy else 1 - offset_bps / 10_000
    return round_to_tick(touch * factor, snapshot.tick_size, up=buy)


def wire_payload(order: PaperOrder, snapshot: InstrumentSnapshot, leverage: int) -> dict[str, Any]:
    """Venue-native request body (sent only for 1024EX testnet; recorded for every order)."""
    if snapshot.venue in (Venue.EX1024_TESTNET, Venue.EX1024_MAINNET):
        if snapshot.kind is InstrumentKind.PERPETUAL:
            return perp_order_body(
                market=snapshot.symbol,
                side=order.action,
                order_type=order.order_type,
                price=order.limit_price,
                size=order.size,
                leverage=leverage,
                client_order_id=order.client_order_id,
                time_in_force=order.time_in_force,
            )
        return prediction_order_body(
            market_id=snapshot.symbol,
            outcome_index=0 if order.side is Side.YES else 1,
            price=order.limit_price or 0.5,
            amount=int(order.size),
            client_order_id=order.client_order_id,
            time_in_force=order.time_in_force,
        )
    if snapshot.venue in (Venue.RIVERBIT_TESTNET, Venue.HYPERLIQUID):
        return {
            "simulated": True,
            "coin": snapshot.symbol,
            "is_buy": order.action == "buy",
            "sz": order.size,
            "limit_px": order.limit_price,
            "tif": "Ioc" if order.time_in_force == "IOC" else "Gtc",
            "note": "Hyperliquid public book, paper only"
            if snapshot.venue is Venue.HYPERLIQUID
            else "Riverbit /exchange needs an EIP-712 wallet signature; simulated against the testnet book",
        }
    if snapshot.venue is Venue.KALSHI:
        return {
            "simulated": True,
            "ticker": snapshot.symbol,
            "action": "buy",
            "side": order.side.value,
            "count": int(order.size),
            "type": order.order_type,
            f"{order.side.value}_price_dollars": order.limit_price,
            "note": "Kalshi is read-only for PositionForge; simulated against the public book",
        }
    return {
        "simulated": True,
        "market": snapshot.symbol,
        "outcome": order.side.value,
        "size": order.size,
        "price": order.limit_price,
        "note": "read-only venue; simulated against the public book",
    }


def build_order(
    *,
    portfolio_id: str,
    index: int,
    snapshot: InstrumentSnapshot,
    side: Side,
    size: float,
    request: PositionForgeRequest,
    mode: ExecutionModeLabel,
    created_at: datetime,
    leverage: int,
) -> PaperOrder:
    style = request.execution.order_style
    price = limit_price_for(snapshot, side, request.execution.limit_offset_bps) if style == "limit" else None
    lot = snapshot.lot_size if snapshot.kind is InstrumentKind.PERPETUAL else 1.0
    order = PaperOrder(
        client_order_id=client_order_id(portfolio_id, index, snapshot.id),
        instrument_id=snapshot.id,
        venue=snapshot.venue,
        venue_symbol=snapshot.symbol,
        side=side,
        action="sell" if side is Side.SHORT else "buy",
        order_type=style,
        limit_price=price,
        size=round_down(size, lot),
        time_in_force=request.execution.time_in_force,
        execution_mode=mode,
        status="planned",
        created_at=created_at,
    )
    return order.model_copy(update={"wire_payload": wire_payload(order, snapshot, leverage)})


def validate_order(
    order: PaperOrder,
    snapshot: InstrumentSnapshot,
    request: PositionForgeRequest,
    as_of: datetime,
    allowed_venues: set[Venue],
) -> str | None:
    """Return a rejection reason, or None when the order may be sent."""
    if snapshot.venue not in allowed_venues:
        return f"venue {snapshot.venue.value} is not in allowed_venues"
    if not snapshot.tradable:
        return f"instrument is not tradable (status {snapshot.status}; data {snapshot.data_status.value})"
    if request.horizon.decision_deadline is not None and as_of > request.horizon.decision_deadline:
        return f"decision deadline {request.horizon.decision_deadline.isoformat()} has passed"
    if order.size <= 0:
        return "size rounds to zero at the venue lot size"
    if snapshot.min_size and order.size < snapshot.min_size - 1e-12:
        return f"size {order.size:g} below venue minimum {snapshot.min_size:g}"
    if order.order_type == "limit":
        if order.limit_price is None or order.limit_price <= 0:
            return "no valid limit price could be derived from the book"
        if snapshot.kind is InstrumentKind.BINARY:
            payout = snapshot.terms.payout_per_contract if snapshot.terms else 1.0
            if not 0 < order.limit_price < payout:
                return f"binary limit price {order.limit_price} outside (0, {payout})"
        notional = order.limit_price * order.size
        if snapshot.min_notional and snapshot.kind is InstrumentKind.PERPETUAL and notional < snapshot.min_notional:
            return f"notional {notional:,.2f} below venue minimum {snapshot.min_notional:,.2f}"
    if snapshot.terms and snapshot.terms.settlement_time and snapshot.terms.settlement_time <= as_of:
        return "contract settlement time has passed"
    return None
