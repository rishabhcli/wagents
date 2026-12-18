"""Trading costs: spread and slippage by walking the observed book, liquidity caps, venue fee
formulas and funding over the holding period. Pure functions; no I/O.

Conventions
-----------
* Prices are per base unit (perps) or per contract (binaries, 0..payout).
* A *cost* is positive when it reduces P&L.
* Spread cost = (touch - mid) x size; slippage = (average fill - touch) x size. Both are measured
  against the book at decision time.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from positionforge.schemas import BookLevel, FeeModel


@dataclass(frozen=True)
class BookWalk:
    requested: float
    filled: float
    avg_price: float | None
    worst_price: float | None
    touch: float | None
    mid: float | None
    levels_used: int
    spread_cost: float
    slippage_cost: float
    depth_exhausted: bool

    @property
    def notional(self) -> float:
        return (self.avg_price or 0.0) * self.filled

    @property
    def fill_ratio(self) -> float:
        return self.filled / self.requested if self.requested > 0 else 0.0


def mid_price(bids: list[BookLevel], asks: list[BookLevel]) -> float | None:
    if bids and asks and asks[0].price > 0 and bids[0].price > 0:
        return (bids[0].price + asks[0].price) / 2
    return None


def walk_book(
    levels: list[BookLevel],
    size: float,
    *,
    buy: bool,
    mid: float | None,
    limit_price: float | None = None,
) -> BookWalk:
    """Fill ``size`` against ``levels`` (asks for buys, bids for sells, best first).

    Stops at ``limit_price`` (inclusive) or when depth runs out; the remainder is unfilled.
    """
    if size <= 0 or not levels:
        return BookWalk(size, 0.0, None, None, levels[0].price if levels else None, mid, 0, 0.0, 0.0, size > 0)
    touch = levels[0].price
    remaining = size
    cost = 0.0
    filled = 0.0
    worst = None
    used = 0
    for level in levels:
        if limit_price is not None and (
            (buy and level.price > limit_price + 1e-12) or (not buy and level.price < limit_price - 1e-12)
        ):
            break
        take = min(remaining, level.size)
        if take <= 0:
            continue
        cost += take * level.price
        filled += take
        remaining -= take
        worst = level.price
        used += 1
        if remaining <= 1e-12:
            break
    avg = cost / filled if filled > 0 else None
    ref_mid = mid if mid is not None else touch
    sign = 1.0 if buy else -1.0
    spread_cost = sign * (touch - ref_mid) * filled if filled > 0 else 0.0
    slippage_cost = sign * ((avg or touch) - touch) * filled if filled > 0 else 0.0
    return BookWalk(
        requested=size,
        filled=filled,
        avg_price=avg,
        worst_price=worst,
        touch=touch,
        mid=mid,
        levels_used=used,
        spread_cost=max(spread_cost, 0.0),
        slippage_cost=max(slippage_cost, 0.0),
        depth_exhausted=remaining > 1e-12,
    )


def liquidity_cap(
    levels: list[BookLevel],
    *,
    buy: bool,
    max_slippage_bps: float,
    participation: float,
    tick: float | None = None,
    limit_price: float | None = None,
) -> tuple[float, float | None]:
    """Largest size worth taking: ``participation`` x visible depth within the slippage band.

    The band is measured from the touch: price <= touch x (1 + bps) for buys (>= for sells), and is
    never narrower than one tick. A limit order cannot fill beyond its own limit, so ``limit_price``
    narrows the band further. Returns (size cap, band limit price).
    """
    if not levels:
        return 0.0, None
    touch = levels[0].price
    width = max(touch * max_slippage_bps / 10_000.0, tick or 0.0)
    limit = touch + width if buy else touch - width
    if limit_price is not None:
        limit = min(limit, limit_price) if buy else max(limit, limit_price)
    depth = sum(lv.size for lv in levels if (lv.price <= limit + 1e-12 if buy else lv.price >= limit - 1e-12))
    return depth * participation, limit


def _ceil_cent(value: float) -> float:
    return math.ceil(round(value * 100, 9)) / 100.0


def fee(model: FeeModel, *, price: float, size: float, payout: float = 1.0) -> float:
    """Taker fee for one fill under a venue fee model."""
    if size <= 0:
        return 0.0
    if model.kind == "bps_of_notional":
        return abs(price * size) * (model.taker_bps or 0.0) / 10_000.0
    p = min(max(price / payout, 0.0), 1.0)
    if model.kind == "kalshi_quadratic":
        return _ceil_cent((model.rate or 0.07) * size * p * (1 - p))
    if model.kind == "polymarket_schedule":
        return round(float(size * (model.rate or 0.0) * (p * (1 - p)) ** (model.exponent or 1.0)), 6)
    return 0.0


def funding_cost(
    *,
    rate_per_interval: float | None,
    interval_hours: float | None,
    notional: float,
    hours_held: float,
    long: bool,
) -> float:
    """Expected funding paid over ``hours_held`` (positive = paid). Longs pay when the rate is positive.

    The current rate is assumed to persist; payments accrue pro rata (hours_held / interval).
    """
    if rate_per_interval is None or not interval_hours or interval_hours <= 0 or hours_held <= 0:
        return 0.0
    periods = hours_held / interval_hours
    signed = rate_per_interval * abs(notional) * periods
    return signed if long else -signed


def round_down(value: float, step: float | None) -> float:
    if not step or step <= 0:
        return value
    units = math.floor(value / step + 1e-9)
    decimals = max(0, -math.floor(math.log10(step))) if step < 1 else 0
    return round(units * step, decimals + 2)


def round_to_tick(price: float, tick: float | None, *, up: bool) -> float:
    if not tick or tick <= 0:
        return price
    units = price / tick
    units = math.ceil(units - 1e-9) if up else math.floor(units + 1e-9)
    decimals = max(0, -math.floor(math.log10(tick))) if tick < 1 else 0
    return round(units * tick, decimals + 2)
