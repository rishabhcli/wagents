"""Per-unit payoffs of every candidate leg over the joint scenario matrix.

A *leg* is one instrument traded on one side. Its per-unit P&L vector (one value per scenario) and
per-unit mark-to-market path include every cost: entry spread and slippage (book walk at the
liquidity-capped size, a conservative estimate), taker fees on entry and exit, funding accrued over
the holding period, and exit spread when a position is closed before settlement.

Perpetual (direction d = +1 long, -1 short), venue price V_t = S_t x (mark_0 / S_0):
    exit at the first grid point where d(V_t - E)/E <= -stop or >= take_profit, else at the time stop;
    PnL = d (V_exit (1 - d h) - E) - fee_in - fee_out - funding,  h = observed half-spread fraction,
    funding = d x rate x E x hours_held / interval.
Binary (payout P, side YES or NO, entry price c incl. fee):
    settles inside the horizon:   PnL = P 1[side wins] - c
    settles after the time stop:  PnL = P q_T - half_spread - exit_fee - c, q_T = model probability at T
    (q_T from a driftless log-normal for price contracts; the event probability for other events).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from positionforge.costs import BookWalk, fee, liquidity_cap, mid_price, walk_book
from positionforge.scenarios import HOURS_PER_YEAR, PriceCondition, ScenarioSet, digital_probability
from positionforge.schemas import ContractTerms, InstrumentKind, InstrumentSnapshot, OrderBookView, Side

PRICE_COMPARATORS = {"above", "above_or_equal", "below", "below_or_equal", "between"}


def source_key(terms: ContractTerms | None) -> str:
    """Canonical key for the index a contract settles on (shared keys share basis noise)."""
    if terms is None:
        return "unknown"
    text = " ".join(filter(None, [terms.reference_index, terms.settlement_source])).lower()
    if "binance" in text:
        return "binance"
    if "brti" in text or "cf benchmarks" in text or "cfbenchmarks" in text:
        return "cf_brti"
    if "chainlink" in text:
        return "chainlink"
    if "pyth" in text:
        return "pyth"
    for source in ("coinbase", "kraken", "yahoo", "hyperliquid", "deribit"):
        if source in text:
            return source
    if "riverbit" in text:
        return "riverbit_oracle"
    if "1024ex" in text:
        return "1024ex_index"
    slug = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    return slug[:40] or "unknown"


def price_condition(terms: ContractTerms | None) -> PriceCondition | None:
    """The simulated-price condition a binary settles on, or None for non-price events."""
    if (
        terms is None
        or terms.underlying is None
        or terms.comparator not in PRICE_COMPARATORS
        or terms.strike is None
        or terms.settlement_time is None
    ):
        return None
    if terms.comparator == "between" and terms.strike_upper is None:
        return None
    return PriceCondition(
        underlying=terms.underlying,
        when=terms.settlement_time,
        comparator=terms.comparator,
        strike=terms.strike,
        upper=terms.strike_upper,
        source_key=source_key(terms),
    )


@dataclass
class Leg:
    instrument_id: str
    side: Side
    kind: InstrumentKind
    unit: str
    entry_price: float
    touch: float
    mid: float
    entry_fee_per_unit: float
    exit_cost_per_unit: float
    funding_per_unit_expected: float
    spread_per_unit: float
    slippage_per_unit: float
    pnl: np.ndarray  # (N,) per unit at the evaluation horizon
    path: np.ndarray  # (N, K) per-unit mark-to-market up to the evaluation index
    max_loss_per_unit: float
    unit_notional: float  # capital consumed per unit: perp notional, binary premium
    margin_per_unit: float
    liquidity_cap_units: float
    liquidity_band_price: float | None
    holds_to_settlement: bool
    exit_reason_counts: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    walk: BookWalk | None = None


def _book(snapshot: InstrumentSnapshot, label: str) -> OrderBookView | None:
    return next((b for b in snapshot.books if b.side_label == label), None)


def perp_leg(
    snap: InstrumentSnapshot,
    side: Side,
    scen: ScenarioSet,
    *,
    ref_spot: float,
    eval_end: datetime,
    stop_loss_pct: float | None,
    take_profit_pct: float | None,
    funding_override: float | None,
    max_slippage_bps: float,
    participation: float,
    fixed_slippage_bps: float | None,
    gross_leverage_for_margin: float,
    walk_size: float | None = None,
    limit_price: float | None = None,
) -> Leg | None:
    book = _book(snap, "perp")
    if book is None or not book.bids or not book.asks or snap.reference_price is None or snap.underlying is None:
        return None
    if snap.underlying not in scen.prices:
        return None
    d = 1.0 if side is Side.LONG else -1.0
    buy = side is Side.LONG
    levels = book.asks if buy else book.bids
    mid = mid_price(book.bids, book.asks) or snap.reference_price.value
    cap_units, band = liquidity_cap(
        levels,
        buy=buy,
        max_slippage_bps=max_slippage_bps,
        participation=participation,
        tick=snap.tick_size,
        limit_price=limit_price,
    )
    walk = walk_book(levels, walk_size or max(cap_units, snap.min_size or 0.0), buy=buy, mid=mid)
    touch = levels[0].price
    entry = (
        touch * (1 + d * fixed_slippage_bps / 10_000) if fixed_slippage_bps is not None else (walk.avg_price or touch)
    )
    half_spread = (book.asks[0].price - book.bids[0].price) / (2 * mid)
    fee_in = fee(snap.fee_model, price=entry, size=1.0)
    k_eval = scen.eval_index
    s = scen.prices[snap.underlying][:, : k_eval + 1]
    venue = s * (snap.reference_price.value / ref_spot)
    move = d * (venue - entry) / entry
    n, k = venue.shape
    exit_idx = np.full(n, k - 1)
    reason = np.full(n, "time_stop", dtype=object)
    if stop_loss_pct is not None:
        hit = move <= -stop_loss_pct
        first = np.where(hit.any(axis=1), hit.argmax(axis=1), k)
        sel = first < exit_idx
        exit_idx = np.where(sel, first, exit_idx)
        reason = np.where(sel, "stop_loss", reason)
    if take_profit_pct is not None:
        hit = move >= take_profit_pct
        first = np.where(hit.any(axis=1), hit.argmax(axis=1), k)
        sel = first < exit_idx
        exit_idx = np.where(sel, first, exit_idx)
        reason = np.where(sel, "take_profit", reason)
    rows = np.arange(n)
    v_exit = venue[rows, exit_idx] * (1 - d * half_spread)
    fee_out = np.abs(v_exit) * ((snap.fee_model.taker_bps or 0.0) / 10_000.0)
    hours = np.array([(scen.stamps[i] - scen.stamps[0]).total_seconds() / 3600.0 for i in range(k)])
    rate = funding_override if funding_override is not None else (snap.funding_rate.value if snap.funding_rate else 0.0)
    interval = snap.funding_interval_hours or 8.0
    funding_path = d * rate * entry * hours / interval  # paid (positive = cost) by time index
    funding_exit = funding_path[exit_idx]
    pnl = d * (v_exit - entry) - fee_in - fee_out - funding_exit
    # mark-to-market path (frozen after exit)
    mtm = d * (venue * (1 - d * half_spread) - entry) - fee_in - funding_path[None, :]
    after = np.arange(k)[None, :] > exit_idx[:, None]
    mtm = np.where(after, pnl[:, None], mtm)
    years = (eval_end - scen.stamps[0]).total_seconds() / 3600.0 / HOURS_PER_YEAR
    sigma = scen.specs[snap.underlying].sigma
    if stop_loss_pct is not None:
        bound = entry * (stop_loss_pct + 2 * half_spread) + fee_in * 2
        note = "max loss bound = stop distance + spread + fees (gap risk beyond the stop is in the scenarios)"
    else:
        stress = min(1.0, 5 * sigma * math.sqrt(max(years, 1e-9)))
        bound = entry * (stress + 2 * half_spread) + fee_in * 2
        note = f"no stop: max loss bound uses a 5-sigma horizon move ({stress:.2%})"
    weights = scen.weights
    counts = {r: float(weights[reason == r].sum()) for r in ("stop_loss", "take_profit", "time_stop")}
    max_lev = snap.max_leverage or 1.0
    margin = entry / min(max_lev, max(gross_leverage_for_margin, 1.0))
    return Leg(
        instrument_id=snap.id,
        side=side,
        kind=InstrumentKind.PERPETUAL,
        unit=snap.underlying,
        entry_price=entry,
        touch=touch,
        mid=mid,
        entry_fee_per_unit=fee_in,
        exit_cost_per_unit=float(np.average(fee_out, weights=weights)) + mid * half_spread,
        funding_per_unit_expected=float(np.average(funding_exit, weights=weights)),
        spread_per_unit=abs(touch - mid),
        slippage_per_unit=abs(entry - touch),
        pnl=pnl,
        path=mtm,
        max_loss_per_unit=bound,
        unit_notional=entry,
        margin_per_unit=margin,
        liquidity_cap_units=cap_units,
        liquidity_band_price=band,
        holds_to_settlement=False,
        exit_reason_counts=counts,
        notes=[note],
        walk=walk,
    )


UNREALISABLE_EVENT_NOTE = (
    "event settles after the time stop and its repricing is not modelled: exit valued at today's mid, so the "
    "view's edge is not counted"
)


def binary_leg(
    snap: InstrumentSnapshot,
    side: Side,
    scen: ScenarioSet,
    *,
    eval_end: datetime,
    event_key: str,
    event_probability: float,
    max_slippage_bps: float,
    participation: float,
    walk_size: float | None = None,
    limit_price: float | None = None,
) -> Leg | None:
    label = "yes" if side is Side.YES else "no"
    book = _book(snap, label)
    if book is None or not book.asks:
        return None
    terms = snap.terms
    payout = terms.payout_per_contract if terms else 1.0
    mid = mid_price(book.bids, book.asks) or book.asks[0].price
    cap_units, band = liquidity_cap(
        book.asks,
        buy=True,
        max_slippage_bps=max_slippage_bps,
        participation=participation,
        tick=snap.tick_size,
        limit_price=limit_price,
    )
    walk = walk_book(book.asks, walk_size or max(cap_units, snap.min_size or 1.0), buy=True, mid=mid)
    touch = book.asks[0].price
    entry = walk.avg_price or touch
    # per-contract fee from the fee on the whole walked size (venue rounding applies per order, not per contract)
    walked = max(walk.filled, 1.0)
    fee_in = fee(snap.fee_model, price=entry, size=walked, payout=payout) / walked
    cond = price_condition(terms)
    k_eval = scen.eval_index
    n = scen.n
    notes: list[str] = []
    half_spread = (book.asks[0].price - book.bids[0].price) / 2 if book.bids else touch * 0.05
    settle = terms.settlement_time if terms else None
    sign_yes = side is Side.YES

    if cond is not None and cond.underlying in scen.prices:
        sigma = scen.specs[cond.underlying].sigma
        holds = settle is not None and settle <= eval_end
        yes_at_settle = scen.indicator(cond) if (settle is not None and settle <= scen.stamps[-1]) else None
        # model probability along the evaluation path
        k = k_eval + 1
        spot_path = scen.prices[cond.underlying][:, :k]
        yrs_left = np.array(
            [max((cond.when - scen.stamps[i]).total_seconds(), 0.0) / 3600.0 / HOURS_PER_YEAR for i in range(k)]
        )
        prob_path = np.column_stack(
            [
                digital_probability(
                    spot_path[:, i], cond.strike, sigma, float(yrs_left[i]), cond.comparator, cond.upper
                )
                for i in range(k)
            ]
        )
        if holds and yes_at_settle is not None:
            s_idx = scen.index_at(cond.when)
            prob_path[:, s_idx:] = yes_at_settle[:, None]
            win = yes_at_settle if sign_yes else 1.0 - yes_at_settle
            pnl = payout * win - entry - fee_in
            notes.append("held to settlement inside the horizon")
        else:
            p_t = prob_path[:, -1]
            side_val = payout * (p_t if sign_yes else 1.0 - p_t)
            exit_fee = np.array(
                [fee(snap.fee_model, price=float(v), size=1.0, payout=payout) for v in np.round(side_val, 3)]
            )
            pnl = side_val - half_spread - exit_fee - entry - fee_in
            holds = False
            notes.append("settles after the time stop: exited at the model value at the time stop")
        side_path = prob_path if sign_yes else 1.0 - prob_path
        mtm = payout * side_path - entry - fee_in
        if not holds:
            mtm[:, -1] = pnl
    else:
        draws = scen.events.get(event_key)
        if draws is None:
            draws = np.zeros(n, dtype=bool)
        k = k_eval + 1
        holds = settle is not None and settle <= eval_end
        if holds:
            win = draws.astype(float) if sign_yes else 1.0 - draws.astype(float)
            pnl = payout * win - entry - fee_in
            s_idx = scen.index_at(settle) if settle else k - 1
            mtm = np.tile(
                (payout * (event_probability if sign_yes else 1 - event_probability)) - entry - fee_in, (n, k)
            )
            mtm[:, s_idx:] = pnl[:, None]
            notes.append("event contract held to settlement inside the horizon")
        else:
            # Nothing models how an independent event reprices before it settles, so the exit is valued at
            # today's mid of the side held: the buyer's edge cannot be realised inside the horizon.
            value = mid
            exit_fee_unit = fee(snap.fee_model, price=value, size=1.0, payout=payout)
            pnl = np.full(n, value - half_spread - exit_fee_unit - entry - fee_in)
            mtm = np.tile(pnl, (k, 1)).T
            notes.append(UNREALISABLE_EVENT_NOTE)
    return Leg(
        instrument_id=snap.id,
        side=side,
        kind=InstrumentKind.BINARY,
        unit="contracts",
        entry_price=entry,
        touch=touch,
        mid=mid,
        entry_fee_per_unit=fee_in,
        exit_cost_per_unit=0.0 if holds else half_spread,
        funding_per_unit_expected=0.0,
        spread_per_unit=abs(touch - mid),
        slippage_per_unit=abs(entry - touch),
        pnl=np.asarray(pnl, dtype=float),
        path=np.asarray(mtm, dtype=float),
        max_loss_per_unit=entry + fee_in,
        unit_notional=entry + fee_in,
        margin_per_unit=entry + fee_in,
        liquidity_cap_units=math.floor(cap_units),
        liquidity_band_price=band,
        holds_to_settlement=bool(holds),
        notes=notes,
        walk=walk,
    )
