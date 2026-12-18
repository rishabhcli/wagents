"""Constrained expected-utility optimiser (deterministic and explainable).

Variables are *group units* x_g >= 0: a group is one leg, or a primary leg tied to its accepted
hedge (hedge units = ratio x primary units). Steps:

1. **Caps per group** (in group units): position size (max_position_pct x C / notional per unit),
   loss budget (max_loss_per_position_pct x C / max loss per unit), capped Kelly
   (kelly_fraction x f* x C / notional per unit), visible liquidity within the slippage band,
   and the cluster concentration limit.
2. **Maximise** the CARA certainty equivalent CE(x) = -(C/gamma) ln E_q[exp(-gamma P x / C)] by cyclic
   coordinate ascent with golden-section line searches (CE is concave, so this converges).
3. **Portfolio limits**: if CVaR, P95 path drawdown, gross leverage, capital use or concentration
   is breached, scale all groups by the largest alpha in [0, 1] that satisfies every limit
   (bisection). The binding limits are reported.
4. **Rounding** to venue lot sizes is done by the caller, which then recomputes exact metrics.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from positionforge.payoff import Leg
from positionforge.risk import certainty_equivalent, cvar, path_max_drawdown, wquantile

GOLDEN = (math.sqrt(5) - 1) / 2


@dataclass
class Group:
    key: str
    legs: list[tuple[Leg, float]]  # (leg, units of that leg per group unit)
    cluster: str
    caps: dict[str, float] = field(default_factory=dict)  # name -> cap in group units

    @property
    def cap(self) -> float:
        return max(0.0, min(self.caps.values())) if self.caps else 0.0

    def pnl(self) -> np.ndarray:
        return sum(leg.pnl * mult for leg, mult in self.legs)  # type: ignore[return-value]

    def path(self) -> np.ndarray:
        return sum(leg.path * mult for leg, mult in self.legs)  # type: ignore[return-value]

    def notional_per_unit(self) -> float:
        return sum(leg.unit_notional * mult for leg, mult in self.legs)

    def margin_per_unit(self) -> float:
        return sum(leg.margin_per_unit * mult for leg, mult in self.legs)


@dataclass
class Limits:
    capital: float
    max_drawdown: float  # currency
    cvar_confidence: float
    max_gross_leverage: float
    max_concentration: float  # fraction of capital per cluster
    risk_aversion: float


@dataclass
class Evaluation:
    pnl: np.ndarray
    ce: float
    cvar: float
    drawdown_p95: float
    gross: float
    capital_used: float
    cluster_gross: dict[str, float]
    violations: list[str]


@dataclass
class Solution:
    units: dict[str, float]
    evaluation: Evaluation
    scale: float
    binding: list[str]
    iterations: int


def evaluate(
    groups: list[Group], x: np.ndarray, weights: np.ndarray, limits: Limits, pnl_cols: np.ndarray, path_cols: np.ndarray
) -> Evaluation:
    pnl = pnl_cols @ x if len(x) else np.zeros(len(weights))
    paths = np.tensordot(path_cols, x, axes=([2], [0])) if len(x) else np.zeros((len(weights), 1))
    dd = path_max_drawdown(paths)
    dd95 = wquantile(dd, weights, 0.95)
    tail = cvar(pnl, weights, limits.cvar_confidence)
    gross = float(sum(abs(xi) * g.notional_per_unit() for xi, g in zip(x, groups, strict=True)))
    used = float(sum(abs(xi) * g.margin_per_unit() for xi, g in zip(x, groups, strict=True)))
    cluster: dict[str, float] = {}
    for xi, g in zip(x, groups, strict=True):
        cluster[g.cluster] = cluster.get(g.cluster, 0.0) + abs(xi) * g.notional_per_unit()
    v: list[str] = []
    cap = limits.capital
    if tail < -limits.max_drawdown - 1e-9:
        v.append(
            f"CVaR({limits.cvar_confidence:.0%}) loss {-tail:,.2f} exceeds the drawdown budget {limits.max_drawdown:,.2f}"
        )
    if dd95 > limits.max_drawdown + 1e-9:
        v.append(f"95th-percentile path drawdown {dd95:,.2f} exceeds the limit {limits.max_drawdown:,.2f}")
    if gross > limits.max_gross_leverage * cap + 1e-6:
        v.append(f"gross exposure {gross:,.2f} exceeds {limits.max_gross_leverage:g}x capital")
    if used > cap + 1e-6:
        v.append(f"capital used {used:,.2f} exceeds capital {cap:,.2f}")
    for name, amount in cluster.items():
        if amount > limits.max_concentration * cap + 1e-6:
            v.append(f"concentration in {name} {amount / cap:.1%} exceeds {limits.max_concentration:.0%}")
    ce = certainty_equivalent(pnl, weights, cap, limits.risk_aversion) if len(x) else 0.0
    return Evaluation(pnl, ce, tail, dd95, gross, used, cluster, v)


def _golden_max(f: Callable[[float], float], lo: float, hi: float, iters: int = 60) -> tuple[float, float]:
    if hi <= lo:
        return lo, f(lo)
    a, b = lo, hi
    c = b - GOLDEN * (b - a)
    d = a + GOLDEN * (b - a)
    fc, fd = f(c), f(d)
    for _ in range(iters):
        if fc >= fd:
            b, d, fd = d, c, fc
            c = b - GOLDEN * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + GOLDEN * (b - a)
            fd = f(d)
    best = (a + b) / 2
    candidates = [(lo, f(lo)), (best, f(best)), (hi, f(hi))]
    return max(candidates, key=lambda t: t[1])


def optimize(groups: list[Group], weights: np.ndarray, limits: Limits, *, max_cycles: int = 30) -> Solution:
    g = len(groups)
    if g == 0:
        empty = evaluate([], np.zeros(0), weights, limits, np.zeros((len(weights), 0)), np.zeros((len(weights), 1, 0)))
        return Solution({}, empty, 1.0, [], 0)
    pnl_cols = np.column_stack([grp.pnl() for grp in groups])
    path_cols = np.stack([grp.path() for grp in groups], axis=2)
    caps = np.array([grp.cap for grp in groups])
    x = np.zeros(g)
    cap_amt = limits.capital
    gamma = limits.risk_aversion

    def ce_of(vec: np.ndarray) -> float:
        return certainty_equivalent(pnl_cols @ vec, weights, cap_amt, gamma)

    current = ce_of(x)
    cycles = 0
    for cycles in range(1, max_cycles + 1):  # noqa: B007
        before = current
        for j in range(g):
            if caps[j] <= 0:
                continue

            def line(u: float, j: int = j) -> float:
                trial = x.copy()
                trial[j] = u
                return ce_of(trial)

            u, val = _golden_max(line, 0.0, float(caps[j]))
            if val > current:
                x[j], current = u, val
        if current - before < 1e-7 * cap_amt:
            break
    # portfolio limits: largest uniform scale that satisfies every limit
    ev = evaluate(groups, x, weights, limits, pnl_cols, path_cols)
    scale = 1.0
    binding: list[str] = []
    if ev.violations and x.any():
        binding = list(ev.violations)
        lo, hi = 0.0, 1.0
        for _ in range(50):
            mid = (lo + hi) / 2
            if evaluate(groups, x * mid, weights, limits, pnl_cols, path_cols).violations:
                hi = mid
            else:
                lo = mid
        scale = lo
        x = x * scale
        ev = evaluate(groups, x, weights, limits, pnl_cols, path_cols)
    return Solution(
        units={grp.key: float(xi) for grp, xi in zip(groups, x, strict=True)},
        evaluation=ev,
        scale=scale,
        binding=binding,
        iterations=cycles,
    )


def evaluate_units(groups: list[Group], units: dict[str, float], weights: np.ndarray, limits: Limits) -> Evaluation:
    if not groups:
        return evaluate([], np.zeros(0), weights, limits, np.zeros((len(weights), 0)), np.zeros((len(weights), 1, 0)))
    pnl_cols = np.column_stack([grp.pnl() for grp in groups])
    path_cols = np.stack([grp.path() for grp in groups], axis=2)
    x = np.array([units.get(grp.key, 0.0) for grp in groups])
    return evaluate(groups, x, weights, limits, pnl_cols, path_cols)


def max_feasible_scale(groups: list[Group], units: dict[str, float], weights: np.ndarray, limits: Limits) -> float:
    """Largest alpha in [0, 1] such that alpha x units satisfies every portfolio limit."""
    lo, hi = 0.0, 1.0
    if not evaluate_units(groups, units, weights, limits).violations:
        return 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        scaled = {k: v * mid for k, v in units.items()}
        if evaluate_units(groups, scaled, weights, limits).violations:
            hi = mid
        else:
            lo = mid
    return lo
