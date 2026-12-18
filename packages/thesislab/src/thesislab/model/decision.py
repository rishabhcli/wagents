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
    """CE(W + bet) − W under CRRA utility; risk-neutral (γ = 0) reduces to expected value."""
    if contracts <= 0:
        return 0.0
    win = wealth + contracts * (1 - cost)
    lose = wealth - contracts * cost
    if gamma == 0:
        return p * contracts * (1 - cost) - (1 - p) * contracts * cost
    eu = p * crra_utility(win, gamma) + (1 - p) * crra_utility(lose, gamma)
    if eu == -math.inf:
        return -math.inf
    return crra_inverse(eu, gamma) - wealth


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
