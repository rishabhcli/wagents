"""Deterministic market math. Pure functions, no I/O, no model calls.

Conventions: prices are positive floats; probabilities are in [0, 1]; basis points are
1/10,000; rates are per funding interval unless the name says otherwise.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise

SECONDS_PER_YEAR = 365.0 * 24 * 3600
HOURS_PER_YEAR = 365.0 * 24


def _ok(x: float | None) -> bool:
    return x is not None and math.isfinite(x)


# -- books and spreads ------------------------------------------------------------------------
def mid_price(bid: float | None, ask: float | None) -> float | None:
    if not (_ok(bid) and _ok(ask)) or bid is None or ask is None or bid <= 0 or ask <= 0:
        return None
    return (bid + ask) / 2.0


def is_crossed(bid: float | None, ask: float | None) -> bool:
    return _ok(bid) and _ok(ask) and bid is not None and ask is not None and bid > ask


def spread_bps(bid: float | None, ask: float | None) -> float | None:
    """(ask - bid) / mid in basis points. None for missing or crossed quotes."""
    mid = mid_price(bid, ask)
    if mid is None or bid is None or ask is None or bid > ask:
        return None
    return (ask - bid) / mid * 10_000.0


def premium_bps(price: float | None, reference: float | None) -> float | None:
    """(price / reference - 1) in basis points."""
    if not (_ok(price) and _ok(reference)) or price is None or reference is None or reference <= 0:
        return None
    return (price / reference - 1.0) * 10_000.0


@dataclass(frozen=True)
class BookWalk:
    requested_notional: float
    filled_notional: float
    filled_quantity: float
    vwap: float | None
    levels_used: int
    fully_filled: bool


def walk_book(levels: Sequence[tuple[float, float]], notional: float) -> BookWalk:
    """Consume price levels (best first) until ``notional`` (price * size) is filled."""
    remaining = notional
    filled_notional = 0.0
    qty = 0.0
    used = 0
    for price, size in levels:
        if price <= 0 or size <= 0:
            continue
        level_notional = price * size
        take = min(level_notional, remaining)
        filled_notional += take
        qty += take / price
        remaining -= take
        used += 1
        if remaining <= 1e-9:
            break
    vwap = filled_notional / qty if qty > 0 else None
    return BookWalk(notional, filled_notional, qty, vwap, used, remaining <= 1e-6 * max(notional, 1.0))


def slippage_bps(vwap: float | None, mid: float | None, side: str) -> float | None:
    """Cost of a market order versus mid, positive = worse than mid."""
    if vwap is None or mid is None or mid <= 0:
        return None
    raw = (vwap / mid - 1.0) * 10_000.0
    return raw if side == "buy" else -raw


def depth_within_bps(levels: Sequence[tuple[float, float]], mid: float, bps: float, side: str) -> float:
    """Notional resting within ``bps`` of mid on one side."""
    if mid <= 0:
        return 0.0
    bound = mid * (1 + bps / 10_000.0) if side == "ask" else mid * (1 - bps / 10_000.0)
    total = 0.0
    for price, size in levels:
        if (side == "ask" and price <= bound) or (side == "bid" and price >= bound):
            total += price * size
    return total


# -- funding ----------------------------------------------------------------------------------
def funding_apr(rate: float | None, interval_hours: float | None) -> float | None:
    """Simple annualisation of a per-interval funding rate: rate * (hours per year / interval)."""
    if not (_ok(rate) and _ok(interval_hours)) or rate is None or interval_hours is None or interval_hours <= 0:
        return None
    return rate * (HOURS_PER_YEAR / interval_hours)


def funding_per_8h(rate: float | None, interval_hours: float | None) -> float | None:
    if not (_ok(rate) and _ok(interval_hours)) or rate is None or interval_hours is None or interval_hours <= 0:
        return None
    return rate * (8.0 / interval_hours)


def interval_from_daily(rate: float | None, daily_rate: float | None) -> float | None:
    """Infer the funding interval from a per-interval rate and the venue's daily figure."""
    if not (_ok(rate) and _ok(daily_rate)) or not rate or not daily_rate:
        return None
    periods = daily_rate / rate
    if periods <= 0:
        return None
    hours = 24.0 / periods
    for standard in (1.0, 2.0, 4.0, 8.0, 12.0, 24.0):
        if abs(hours - standard) / standard < 0.02:
            return standard
    return None


# -- volatility -------------------------------------------------------------------------------
def log_returns(closes: Sequence[float]) -> list[float]:
    out = []
    for prev, cur in pairwise(closes):
        if prev > 0 and cur > 0:
            out.append(math.log(cur / prev))
    return out


def realized_vol(closes: Sequence[float], periods_per_year: float) -> float | None:
    """Annualised sample standard deviation of log returns. Needs at least 3 closes."""
    rets = log_returns(closes)
    if len(rets) < 2:
        return None
    return statistics.stdev(rets) * math.sqrt(periods_per_year)


def horizon_sigma(annual_vol: float | None, seconds: float) -> float | None:
    if annual_vol is None or seconds <= 0:
        return None
    return annual_vol * math.sqrt(seconds / SECONDS_PER_YEAR)


# -- event contracts --------------------------------------------------------------------------
def kalshi_taker_fee(price: float, contracts: int = 100) -> float:
    """Kalshi's published taker fee per contract: ceil(0.07 * C * P * (1 - P)) to the cent, / C."""
    if not 0 < price < 1 or contracts <= 0:
        return 0.0
    total_cents = math.ceil(round(0.07 * contracts * price * (1 - price) * 100, 9))
    return total_cents / 100.0 / contracts


def implied_mid(bid: float | None, ask: float | None, last: float | None = None) -> float | None:
    """Mid of a two-sided binary quote; falls back to last trade only when one side is missing."""
    m = mid_price(bid, ask) if (bid and ask) else None
    if m is not None:
        return m
    return last if _ok(last) and last is not None and 0 <= last <= 1 else None


def breakeven_buy_yes(ask: float | None, fee_per_contract: float) -> float | None:
    """Probability at which buying YES at ``ask`` (plus fee) has zero expected value."""
    if ask is None or not 0 < ask < 1:
        return None
    return min(1.0, ask + fee_per_contract)


def breakeven_sell_yes(bid: float | None, fee_per_contract: float) -> float | None:
    if bid is None or not 0 < bid < 1:
        return None
    return max(0.0, bid - fee_per_contract)


def normalize_outcomes(prices: Sequence[float]) -> tuple[list[float], float]:
    """Normalise mutually exclusive outcome prices to sum to 1. Returns (probs, overround)."""
    total = sum(p for p in prices if p > 0)
    if total <= 0:
        return [0.0 for _ in prices], -1.0
    return [max(p, 0.0) / total for p in prices], total - 1.0


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def lognormal_prob_above(spot: float, strike: float, annual_vol: float, seconds: float) -> float | None:
    """P(S_T > K) under a driftless lognormal with volatility ``annual_vol`` (reference only)."""
    if spot <= 0 or strike <= 0 or annual_vol <= 0:
        return None
    if seconds <= 0:
        return 1.0 if spot > strike else 0.0
    sigma_t = annual_vol * math.sqrt(seconds / SECONDS_PER_YEAR)
    d2 = (math.log(spot / strike) - 0.5 * sigma_t * sigma_t) / sigma_t
    return norm_cdf(d2)


def monotonic_violations(strikes_and_probs: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    """For 'above K' contracts with one expiry, P must not increase with K. Return violating pairs."""
    ordered = sorted(strikes_and_probs)
    out = []
    for (k1, p1), (k2, p2) in pairwise(ordered):
        if p2 > p1 + 1e-9:
            out.append((k1, k2))
    return out


# -- consensus --------------------------------------------------------------------------------
@dataclass(frozen=True)
class Consensus:
    value: float | None
    mad: float | None
    dispersion_bps: float | None
    n: int


def robust_consensus(values: Sequence[float]) -> Consensus:
    """Median with median absolute deviation; dispersion = (max - min) / median in bps."""
    clean = [v for v in values if _ok(v)]
    if not clean:
        return Consensus(None, None, None, 0)
    med = statistics.median(clean)
    mad = statistics.median([abs(v - med) for v in clean])
    disp = (max(clean) - min(clean)) / med * 10_000.0 if med else None
    return Consensus(med, mad, disp, len(clean))


def trimmed_consensus(values: Sequence[float], within: Callable[[float, float], bool]) -> tuple[Consensus, list[int]]:
    """Median consensus after dropping outliers.

    ``within(value, preliminary_median)`` decides whether a value agrees. Outliers are dropped only when a
    strict majority of values agree with the preliminary median; otherwise nobody can tell which source is
    wrong, so every value is kept (and the disagreement is reported by the caller). Returns the final
    consensus and the indexes of dropped values.
    """
    first = robust_consensus(values)
    if first.value is None or len(values) < 3:
        return first, []
    outliers = [i for i, v in enumerate(values) if _ok(v) and not within(v, first.value)]
    kept = [v for i, v in enumerate(values) if i not in outliers]
    if not outliers or len(kept) * 2 <= len(values):
        return first, []
    return robust_consensus(kept), outliers


def robust_z(value: float, consensus: Consensus) -> float | None:
    if consensus.value is None or not consensus.mad:
        return None
    return (value - consensus.value) / (1.4826 * consensus.mad)
