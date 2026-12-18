"""Joint scenario matrix across continuous and binary instruments.

Model
-----
1. **Prior paths.** For each underlying U, simulate N log-normal paths on a time grid that contains
   every relevant settlement instant:

       ln S(t_{k+1}) = ln S(t_k) + (mu_U - sigma_U^2 / 2) dt + sigma_U sqrt(dt) Z_k,

   with Z correlated across underlyings (Cholesky of the observed hourly return correlation).
   ``sigma_U`` is the buyer's volatility view or the observed realised volatility; ``mu_U`` is
   calibrated to the buyer's views (expected return, price anchors, probability views on price
   contracts) so the prior already sits near them.
2. **Index basis.** A contract settling on index I at instant t sees S(t) * exp(e_{I,t}),
   e ~ N(0, b^2) (b = ``source_basis_vol_bps``). The reference is the observed scenario anchor, so
   matching settlement sources have e = 0. Two contracts on the same index and instant share e, so
   true same-event hedges offset exactly while cross-index "hedges" keep their basis risk.
3. **Independent events.** Binaries that do not reference a simulated price are Bernoulli draws
   with probability = the buyer's view (else the market mid).
4. **Entropy pooling** (Meucci, 2008). Scenario weights q minimise KL(q || p) subject to
   E_q[g_j] = v_j for every view j (dual solved by damped Newton). Infeasible targets are clamped
   and reported. The effective sample size 1 / sum q^2 is reported.

All randomness comes from one seeded ``numpy.random.Generator``; identical inputs give identical
scenarios.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np

HOURS_PER_YEAR = 24 * 365
SQRT2 = math.sqrt(2.0)


# ---------------------------------------------------------------------------------------------
# normal distribution helpers (no SciPy dependency)
# ---------------------------------------------------------------------------------------------
def norm_cdf(x: np.ndarray | float) -> np.ndarray:
    """Standard normal CDF via a vectorised erf (Abramowitz & Stegun 7.1.26, |error| < 1.5e-7)."""
    z = np.asarray(x, dtype=float) / SQRT2
    sign = np.sign(z)
    a = np.abs(z)
    t = 1.0 / (1.0 + 0.3275911 * a)
    poly = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))))
    erf = 1.0 - poly * np.exp(-a * a)
    return np.asarray(0.5 * (1.0 + sign * erf))


def norm_ppf(p: float) -> float:
    """Inverse standard normal CDF (Acklam's rational approximation, |rel error| < 1.2e-9)."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must be in (0, 1)")
    a = [
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    ]
    b = [
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    ]
    c = [
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    ]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00]
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1
        )
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1
        )
    q = p - 0.5
    r = q * q
    return (
        (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5])
        * q
        / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    )


def digital_probability(
    spot: np.ndarray | float, strike: float, sigma: float, years: float, comparator: str, upper: float | None = None
) -> np.ndarray:
    """P(condition at expiry | spot now) under a driftless log-normal (used to mark binaries early)."""
    s = np.maximum(np.asarray(spot, dtype=float), 1e-12)
    if years <= 0 or sigma <= 0:
        cond = _condition(s, comparator, strike, upper)
        return cond.astype(float)
    vol = sigma * math.sqrt(years)

    def above(k: float) -> np.ndarray:
        d2 = (np.log(s / k) - 0.5 * vol * vol) / vol
        return np.asarray(norm_cdf(d2))

    if comparator in ("above", "above_or_equal"):
        return np.asarray(above(strike))
    if comparator in ("below", "below_or_equal"):
        return np.asarray(1.0 - above(strike))
    if comparator == "between" and upper is not None:
        return np.asarray(np.clip(above(strike) - above(upper), 0.0, 1.0))
    return np.asarray(np.full_like(s, np.nan))


def _condition(s: np.ndarray, comparator: str, strike: float, upper: float | None) -> np.ndarray:
    if comparator == "above":
        return s > strike
    if comparator == "above_or_equal":
        return s >= strike
    if comparator == "below":
        return s < strike
    if comparator == "below_or_equal":
        return s <= strike
    if comparator == "between" and upper is not None:
        return (s >= strike) & (s <= upper)
    raise ValueError(f"unsupported comparator {comparator}")


def stable_int(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)


# ---------------------------------------------------------------------------------------------
# specifications
# ---------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class UnderlyingSpec:
    name: str
    spot: float
    sigma: float
    mu_prior: float
    vol_source: str
    reference_source: str = "binance"


@dataclass(frozen=True)
class PriceCondition:
    underlying: str
    when: datetime
    comparator: str
    strike: float
    upper: float | None
    source_key: str


@dataclass(frozen=True)
class ViewConstraint:
    label: str
    target: float
    condition: PriceCondition | None = None  # indicator view
    mean_return_of: str | None = None  # expected simple return of this underlying at the horizon


@dataclass
class ScenarioSet:
    stamps: list[datetime]
    years: np.ndarray
    prices: dict[str, np.ndarray]
    events: dict[str, np.ndarray]
    prior: np.ndarray
    weights: np.ndarray
    specs: dict[str, UnderlyingSpec]
    seed: int
    basis_vol: float
    eval_index: int
    converged: bool = True
    residuals: list[tuple[str, float, float, float]] = field(default_factory=list)
    _basis: dict[tuple[str, int], np.ndarray] = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.weights)

    def index_at(self, when: datetime) -> int:
        """Grid index of ``when`` (exact grid point, else the last point not after it)."""
        best = 0
        for i, stamp in enumerate(self.stamps):
            if stamp <= when + timedelta(seconds=30):
                best = i
        return best

    def basis(self, source_key: str, index: int, reference_source: str = "binance") -> np.ndarray:
        if source_key == reference_source or self.basis_vol <= 0:
            return np.zeros(self.n)
        key = (source_key, index)
        if key not in self._basis:
            rng = np.random.default_rng([self.seed, stable_int(source_key), index])
            self._basis[key] = rng.normal(0.0, self.basis_vol, self.n)
        return self._basis[key]

    def settlement_value(self, underlying: str, when: datetime, source_key: str) -> np.ndarray:
        idx = self.index_at(when)
        return np.asarray(
            self.prices[underlying][:, idx]
            * np.exp(self.basis(source_key, idx, self.specs[underlying].reference_source))
        )

    def indicator(self, cond: PriceCondition) -> np.ndarray:
        values = self.settlement_value(cond.underlying, cond.when, cond.source_key)
        return _condition(values, cond.comparator, cond.strike, cond.upper).astype(float)

    def effective_sample_size(self) -> float:
        return float(1.0 / np.sum(self.weights**2))


def build_grid(as_of: datetime, end: datetime, extra: list[datetime], max_steps: int = 48) -> list[datetime]:
    hours = max((end - as_of).total_seconds() / 3600.0, 1e-6)
    steps = int(min(max(math.ceil(hours), 4), max_steps))
    grid = [as_of + timedelta(hours=hours * k / steps) for k in range(steps + 1)]
    for t in extra:
        if as_of < t <= end:
            grid.append(t)
    grid.sort()
    out: list[datetime] = []
    for t in grid:
        if not out or (t - out[-1]).total_seconds() > 60:
            out.append(t)
        elif t in extra:
            out[-1] = t  # keep exact settlement instants
    return out


def calibrate_drift(
    spec_spot: float,
    sigma: float,
    anchors: list[tuple[float, float, float]],
    expected_return: float | None,
    years_h: float,
) -> float:
    """Annualised drift that makes the prior match the buyer's views on average.

    ``anchors`` are (strike, P(S_t >= strike), years to t). For an expected-return view r over the
    horizon: mu = ln(1 + r) / T. For anchors: mu_i = (sigma sqrt(t) z_i - ln(S0/K_i)) / t + sigma^2/2
    with z_i = Phi^-1(p_i); the mean of the mu_i is used.
    """
    if expected_return is not None and years_h > 0:
        return math.log1p(expected_return) / years_h
    mus = []
    for strike, prob, years in anchors:
        if years <= 0 or not 0.001 < prob < 0.999:
            continue
        z = norm_ppf(prob)
        mus.append((sigma * math.sqrt(years) * z - math.log(spec_spot / strike)) / years + 0.5 * sigma * sigma)
    if not mus:
        return 0.0
    # Bound the prior drift so a single extreme view cannot produce absurd paths.
    return float(np.clip(np.mean(mus), -25.0, 25.0))


def simulate(
    *,
    as_of: datetime,
    grid: list[datetime],
    specs: dict[str, UnderlyingSpec],
    correlation: np.ndarray | None,
    events: dict[str, float],
    n: int,
    seed: int,
    basis_vol: float,
    eval_index: int,
) -> ScenarioSet:
    rng = np.random.default_rng(seed)
    years = np.array([(t - as_of).total_seconds() / 3600.0 / HOURS_PER_YEAR for t in grid])
    dt = np.diff(years)
    names = sorted(specs)
    k = len(names)
    prices: dict[str, np.ndarray] = {}
    if k:
        z = rng.standard_normal((n, len(dt), k))
        if correlation is not None and k > 1:
            chol = np.linalg.cholesky(correlation + 1e-12 * np.eye(k))
            z = z @ chol.T
        for j, name in enumerate(names):
            spec = specs[name]
            drift = (spec.mu_prior - 0.5 * spec.sigma**2) * dt
            shocks = spec.sigma * np.sqrt(dt) * z[:, :, j]
            log_paths = np.concatenate([np.zeros((n, 1)), np.cumsum(drift + shocks, axis=1)], axis=1)
            prices[name] = spec.spot * np.exp(log_paths)
    event_draws = {key: rng.random(n) < p for key, p in sorted(events.items())}
    prior = np.full(n, 1.0 / n)
    return ScenarioSet(
        stamps=grid,
        years=years,
        prices=prices,
        events=event_draws,
        prior=prior,
        weights=prior.copy(),
        specs=specs,
        seed=seed,
        basis_vol=basis_vol,
        eval_index=eval_index,
    )


def entropy_pool(
    prior: np.ndarray, features: np.ndarray, targets: np.ndarray, max_iter: int = 200, tol: float = 1e-10
) -> tuple[np.ndarray, bool, np.ndarray]:
    """Minimum relative-entropy posterior satisfying E_q[features] = targets (damped Newton on the dual).

    Returns (weights, converged, clamped targets).
    """
    _, k = features.shape
    lo = features.min(axis=0)
    hi = features.max(axis=0)
    span = np.maximum(hi - lo, 1e-12)
    clamped = np.clip(targets, lo + 1e-3 * span, hi - 1e-3 * span)
    lam = np.zeros(k)
    log_p = np.log(prior)

    def dual(lmb: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
        x = log_p + features @ lmb
        m = x.max()
        w = np.exp(x - m)
        z = w.sum()
        q = w / z
        value = m + math.log(z) - float(lmb @ clamped)
        return value, q, x

    value, q, _ = dual(lam)
    converged = False
    for _ in range(max_iter):
        mean = q @ features
        grad = mean - clamped
        if np.max(np.abs(grad)) < tol:
            converged = True
            break
        centered = features - mean
        hess = (centered * q[:, None]).T @ centered + 1e-12 * np.eye(k)
        try:
            step = np.linalg.solve(hess, grad)
        except np.linalg.LinAlgError:
            step = grad
        t = 1.0
        while t > 1e-8:
            cand = lam - t * step
            v_new, q_new, _ = dual(cand)
            if v_new <= value - 1e-4 * t * float(grad @ step):
                lam, value, q = cand, v_new, q_new
                break
            t *= 0.5
        else:
            break
    if not converged:
        converged = bool(np.max(np.abs(q @ features - clamped)) < 1e-6)
    return q, converged, clamped


def apply_views(scen: ScenarioSet, views: list[ViewConstraint]) -> ScenarioSet:
    if not views:
        return scen
    cols = []
    for view in views:
        if view.condition is not None:
            cols.append(scen.indicator(view.condition))
        elif view.mean_return_of is not None:
            s = scen.prices[view.mean_return_of]
            cols.append(s[:, scen.eval_index] / s[:, 0] - 1.0)
    features = np.column_stack(cols)
    targets = np.array([v.target for v in views])
    prior_means = scen.prior @ features
    q, converged, clamped = entropy_pool(scen.prior, features, targets)
    scen.weights = q
    scen.converged = converged
    achieved = q @ features
    scen.residuals = [
        (view.label, float(t), float(a), float(pm))
        for view, t, a, pm in zip(views, targets, achieved, prior_means, strict=True)
    ]
    if not np.allclose(clamped, targets):
        scen.converged = False
    return scen
