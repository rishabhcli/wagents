"""Paper execution: simulated fills against the order book observed at decision time.

An order consumes book levels up to its limit price (or the whole book for market orders). IOC
orders cancel any remainder; GTC orders leave the remainder resting in the ledger (it fills on a
later ``ledger mark`` only if the new book crosses its limit). Fees follow the venue fee model;
slippage cost is measured against the book mid.
"""

from __future__ import annotations

from datetime import datetime

from positionforge.costs import fee, mid_price, walk_book
from positionforge.schemas import (
    ExecutionModeLabel,
    FillRecord,
    InstrumentSnapshot,
    OrderBookView,
    PaperOrder,
    Side,
)


def book_for(snapshot: InstrumentSnapshot, side: Side) -> OrderBookView | None:
    label = {Side.LONG: "perp", Side.SHORT: "perp", Side.YES: "yes", Side.NO: "no"}[side]
    return next((b for b in snapshot.books if b.side_label == label), None)


def simulate_fill(order: PaperOrder, snapshot: InstrumentSnapshot, at: datetime) -> tuple[PaperOrder, list[FillRecord]]:
    book = book_for(snapshot, order.side)
    if book is None:
        return order.model_copy(update={"status": "rejected", "reject_reason": "no order book to simulate against"}), []
    buy = order.action == "buy"
    levels = book.asks if buy else book.bids
    mid = mid_price(book.bids, book.asks)
    limit = order.limit_price if order.order_type == "limit" else None
    walk = walk_book(levels, order.size, buy=buy, mid=mid, limit_price=limit)
    if walk.filled <= 0 or walk.avg_price is None:
        status = "cancelled" if order.time_in_force == "IOC" else "submitted"
        reason = "no liquidity at or inside the limit price" if order.time_in_force == "IOC" else None
        return order.model_copy(update={"status": status, "reject_reason": reason}), []
    payout = snapshot.terms.payout_per_contract if snapshot.terms else 1.0
    fill_fee = fee(snapshot.fee_model, price=walk.avg_price, size=walk.filled, payout=payout)
    slip = abs(walk.avg_price - (mid if mid is not None else walk.avg_price)) * walk.filled
    fill = FillRecord(
        fill_id=f"{order.client_order_id}-f1",
        client_order_id=order.client_order_id,
        instrument_id=order.instrument_id,
        venue=order.venue,
        side=order.side,
        price=round(walk.avg_price, 10),
        size=walk.filled,
        notional=round(walk.avg_price * walk.filled, 8),
        fee=round(fill_fee, 8),
        slippage_cost=round(slip, 8),
        liquidity="taker",
        execution_mode=ExecutionModeLabel.PAPER,
        filled_at=at,
        book_status=book.provenance.data_status,
        book_retrieved_at=book.provenance.retrieved_at,
    )
    complete = walk.filled >= order.size - 1e-9
    status = "filled" if complete else ("partially_filled" if order.time_in_force == "IOC" else "partially_filled")
    reason = None if complete else f"book depth/limit allowed {walk.filled:g} of {order.size:g}; remainder " + (
        "cancelled (IOC)" if order.time_in_force == "IOC" else "resting (GTC)"
    )
    return order.model_copy(update={"status": status, "reject_reason": reason}), [fill]
