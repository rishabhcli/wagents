"""Paper decision: market-vs-model edge after fees and slippage, expected value, CRRA expected
utility and capped fractional Kelly sizing inside the buyer's limits."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


def kalshi_fee(price: float, contracts: int = 1) -> float:
    """Kalshi taker fee: ceil(0.07 × C × P × (1 − P)) to the cent, for C contracts at price P."""
    if not 0 <= price <= 1:
        raise ValueError("price must be within [0, 1]")
    if contracts <= 0:
        return 0.0
    raw = 0.07 * contracts * price * (1 - price)
    return float(math.ceil(raw * 100 - 1e-9)) / 100


def fee_per_contract(model: str, price: float, flat: float = 0.0) -> float:
    if model == "kalshi":
        return 0.07 * price * (1 - price)
    if model == "flat":
        return flat
    return 0.0


def kelly_fraction(p: float, cost: float) -> float:
    """Full Kelly stake fraction for a binary contract paying 1 that costs ``cost`` (all-in)."""
    if not 0 < cost < 1:
        return 0.0
    return max(0.0, (p - cost) / (1 - cost))


def crra_utility(wealth: float, gamma: float) -> float:
    if wealth <= 0:
        return -math.inf
    if abs(gamma - 1.0) < 1e-9:
        return math.log(wealth)
    return float((wealth ** (1 - gamma) - 1) / (1 - gamma))


def crra_inverse(u: float, gamma: float) -> float:
    if abs(gamma - 1.0) < 1e-9:
        return math.exp(u)
    base = u * (1 - gamma) + 1
    if base <= 0:
        return 0.0
    return float(base ** (1 / (1 - gamma)))


def certainty_equivalent_gain(p: float, cost: float, contracts: int, wealth: float, gamma: float) -> float:
    """CE(W + bet) − W under CRRA utility; risk-neutral (γ = 0) reduces to expected value.

    CRRA certainty equivalents are homogeneous of degree one in wealth, so the bet is evaluated on
    relative outcomes 1 + a (win) and 1 − b (loss) and scaled back by W. With k = 1 − γ:
        CE/W − 1 = expm1( log1p( p·expm1(k·log1p(a)) + (1−p)·expm1(k·log1p(−b)) ) / k )
    which avoids the catastrophic cancellation of evaluating u⁻¹(E u) on absolute wealth when γ is
    large (u ≈ 1/(γ−1) for every outcome). γ = 1 is the log-utility limit."""
    if contracts <= 0:
        return 0.0
    if gamma == 0:
        return p * contracts * (1 - cost) - (1 - p) * contracts * cost
    if wealth <= 0:
        return -math.inf
    a = contracts * (1 - cost) / wealth
    b = contracts * cost / wealth
    if b >= 1:
        return -math.inf  # the losing outcome exhausts wealth
    log_win, log_lose = math.log1p(a), math.log1p(-b)
    if abs(gamma - 1.0) < 1e-9:
        return wealth * math.expm1(p * log_win + (1 - p) * log_lose)
    k = 1.0 - gamma
    inner_minus_one = p * math.expm1(k * log_win) + (1 - p) * math.expm1(k * log_lose)
    if inner_minus_one <= -1.0:
        return -math.inf
    return wealth * math.expm1(math.log1p(inner_minus_one) / k)


@dataclass
class Sizing:
    contracts: int
    stake: float
    kelly_full: float
    kelly_applied: float
    binding: list[str] = field(default_factory=list)


def size_position(
    p_conservative: float,
    cost: float,
    *,
    capital: float,
    kelly_multiplier: float,
    max_position_fraction: float,
    max_loss: float | None,
    max_contracts: int | None,
    depth: float | None,
) -> Sizing:
    full = kelly_fraction(p_conservative, cost)
    applied = full * kelly_multiplier
    binding = ["fractional_kelly"]
    if applied > max_position_fraction:
        applied = max_position_fraction
        binding = ["max_position_fraction"]
    stake = applied * capital
    if max_loss is not None and stake > max_loss:
        stake = max_loss
        binding.append("max_loss")
    contracts = math.floor(stake / cost + 1e-9) if cost > 0 else 0
    if max_contracts is not None and contracts > max_contracts:
        contracts = max_contracts
        binding.append("max_contracts")
    if depth is not None and contracts > depth:
        contracts = math.floor(depth)
        binding.append("displayed_depth")
    return Sizing(contracts=contracts, stake=contracts * cost, kelly_full=full, kelly_applied=applied, binding=binding)
