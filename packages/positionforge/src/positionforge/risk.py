"""Risk metrics over weighted scenarios. Pure functions.

* Weighted quantile: q-quantile of the scenario P&L under posterior weights.
* CVaR at confidence c: the probability-weighted mean P&L of the worst (1 - c) tail (a P&L; negative
  means loss).
* Path max drawdown: max_t (max_{s<=t} V_s - V_t) with V_0 = 0, on the mark-to-market path.
* CARA certainty equivalent: CE = -(C / gamma) ln E_q[exp(-gamma X / C)] for capital C, risk aversion gamma.
* Kelly: binary YES at all-in price c with probability p: f* = (p - c) / (1 - c) of capital;
  linear payoff with per-unit return r: f* = E[r] / Var[r] (growth-optimal, small-edge approximation).
"""

from __future__ import annotations

import math

import numpy as np

from positionforge.schemas import DistributionStats


def wquantile(x: np.ndarray, w: np.ndarray, q: float) -> float:
    order = np.argsort(x, kind="stable")
    xs = x[order]
    cw = np.cumsum(w[order])
    cw /= cw[-1]
    idx = int(np.searchsorted(cw, q - 1e-12, side="left"))  # tolerance: cumulative sums drift below q
    return float(xs[min(idx, len(xs) - 1)])


def cvar(x: np.ndarray, w: np.ndarray, confidence: float) -> float:
    """Weighted mean of the worst (1 - confidence) probability mass of ``x``."""
    tail = 1.0 - confidence
    order = np.argsort(x, kind="stable")
    xs = x[order]
    ws = w[order] / w.sum()
    cum = np.cumsum(ws)
    take = np.clip(tail - (cum - ws), 0.0, ws)
    mass = take.sum()
    return float((xs * take).sum() / mass) if mass > 0 else float(xs[0])


def stats(x: np.ndarray, w: np.ndarray, confidence: float) -> DistributionStats:
    mask = w > 1e-12
    return DistributionStats(
        expected=float(np.dot(x, w) / w.sum()),
        median=wquantile(x, w, 0.5),
        p05=wquantile(x, w, 0.05),
        p95=wquantile(x, w, 0.95),
        worst_case=float(x[mask].min()) if mask.any() else float(x.min()),
        best_case=float(x[mask].max()) if mask.any() else float(x.max()),
        cvar=cvar(x, w, confidence),
        probability_of_loss=float(w[x < -1e-9].sum() / w.sum()),
    )


def path_max_drawdown(paths: np.ndarray) -> np.ndarray:
    """Max drawdown per path (currency units, >= 0) with an implicit starting value of 0."""
    start = np.zeros((paths.shape[0], 1))
    values = np.concatenate([start, paths], axis=1)
    peaks = np.maximum.accumulate(values, axis=1)
    return np.max(peaks - values, axis=1)


def certainty_equivalent(x: np.ndarray, w: np.ndarray, capital: float, gamma: float) -> float:
    a = -gamma * x / capital
    m = a.max()
    return float(-(capital / gamma) * (m + math.log(np.dot(w, np.exp(a - m)) / w.sum())))


def kelly_binary(p_win: float, all_in_price: float, payout: float = 1.0) -> float:
    c = all_in_price / payout
    if c >= 1.0 or c <= 0.0:
        return 0.0
    return max((p_win - c) / (1.0 - c), 0.0)


def kelly_linear(pnl_per_unit: np.ndarray, w: np.ndarray, unit_notional: float) -> float:
    r = pnl_per_unit / unit_notional
    mean = float(np.dot(r, w) / w.sum())
    var = float(np.dot((r - mean) ** 2, w) / w.sum())
    if var <= 1e-18:
        return 0.0
    return max(mean / var, 0.0)
