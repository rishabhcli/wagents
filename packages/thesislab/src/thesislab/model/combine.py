"""Combine signal families into a probability distribution.

Declared model
--------------
1. Estimator families i produce logit-space distributions zᵢ ~ N(μᵢ, sᵢ²).
2. Logarithmic pooling with weights w (Dirichlet-perturbed around the declared weights):
       logit P = Σᵢ wᵢ zᵢ                                   (geometric pooling of odds)
3. Bayesian update with adjustment families j (log likelihood ratios ℓⱼ ~ U[loⱼ, hiⱼ]):
       logit P ← logit P + Σⱼ ℓⱼ
4. Monte Carlo over all of the above gives the posterior distribution of P; the reported range is
   its central credible interval. The model-averaging alternative replaces step 2 with a linear pool
   P = Σᵢ wᵢ σ(zᵢ) before the same update.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from thesislab.model.families import AdjustmentResult, EstimatorResult
from thesislab.model.stats import logit_arr, quantiles, sigmoid_arr

BASE_WEIGHTS = {
    "market_model": 1.0,
    "macro_model": 1.0,
    "prediction_market": 1.0,
    "historical_analogues": 0.5,
    "prior": 0.5,
}
DIRICHLET_CONCENTRATION = 60.0


@dataclass
class Posterior:
    samples: np.ndarray
    lower: float
    median: float
    upper: float
    level: float
    weights: dict[str, float]
    estimator_draws: dict[str, np.ndarray] = field(default_factory=dict)

    @property
    def width(self) -> float:
        return self.upper - self.lower


def skill_adjusted_weights(
    estimators: list[EstimatorResult], skills: dict[str, float], prediction_market_scale: float = 1.0
) -> dict[str, float]:
    """Declared base weight × skill multiplier clip(1 + 2·BSS, 0.1, 2) × market-specific scale."""
    raw: dict[str, float] = {}
    for est in estimators:
        w = BASE_WEIGHTS.get(est.family, 0.5)
        if est.family in skills:
            # negative out-of-sample skill (worse than the base rate) is penalised twice as hard as it is rewarded
            w *= float(np.clip(1.0 + 2.0 * skills[est.family], 0.1, 2.0))
        if est.family == "prediction_market":
            w *= prediction_market_scale
        raw[est.family] = w
    total = sum(raw.values())
    if total <= 0:
        raise ValueError("estimator weights sum to zero")
    return {k: v / total for k, v in raw.items()}


def simulate(
    estimators: list[EstimatorResult],
    adjustments: list[AdjustmentResult],
    weights: dict[str, float],
    *,
    level: float,
    n: int,
    seed: int,
    pool: str = "log",
) -> Posterior:
    if not estimators:
        raise ValueError("at least one estimator family is required")
    rng = np.random.default_rng(seed)
    names = [e.family for e in estimators]
    base_w = np.array([weights[nm] for nm in names], dtype=float)
    base_w = base_w / base_w.sum()
    w = rng.dirichlet(base_w * DIRICHLET_CONCENTRATION, n) if len(names) > 1 else np.ones((n, 1))
    z = np.column_stack([rng.normal(e.logit_mean, e.logit_sd, n) for e in estimators])
    pooled = np.sum(w * z, axis=1) if pool == "log" else logit_arr(np.sum(w * sigmoid_arr(z), axis=1))
    for adj in adjustments:
        lo, hi = sorted((adj.log_lr_lo, adj.log_lr_hi))
        pooled = pooled + (rng.uniform(lo, hi, n) if hi > lo else np.full(n, adj.log_lr))
    p = sigmoid_arr(pooled)
    lower, median, upper = quantiles(p, level)
    return Posterior(
        samples=p,
        lower=lower,
        median=median,
        upper=upper,
        level=level,
        weights={nm: float(x) for nm, x in zip(names, base_w, strict=True)},
        estimator_draws={nm: z[:, i] for i, nm in enumerate(names)},
    )


@dataclass
class AblationOutcome:
    removed: str
    posterior: Posterior | None
    note: str | None = None


def ablate(
    estimators: list[EstimatorResult],
    adjustments: list[AdjustmentResult],
    weights: dict[str, float],
    *,
    level: float,
    n: int,
    seed: int,
) -> list[AblationOutcome]:
    """Remove one family at a time (estimators are re-weighted; adjustments are dropped)."""
    out: list[AblationOutcome] = []
    for est in estimators:
        rest = [e for e in estimators if e.family != est.family]
        if not rest:
            out.append(AblationOutcome(est.family, None, "no estimator family would remain"))
            continue
        w = {k: v for k, v in weights.items() if k != est.family}
        total = sum(w.values())
        w = {k: v / total for k, v in w.items()}
        out.append(AblationOutcome(est.family, simulate(rest, adjustments, w, level=level, n=n, seed=seed)))
    for adj in adjustments:
        rest_adj = [a for a in adjustments if a.family != adj.family]
        out.append(AblationOutcome(adj.family, simulate(estimators, rest_adj, weights, level=level, n=n, seed=seed)))
    return out


@dataclass
class ScenarioBranch:
    label: str
    condition: str
    probability: float
    lower: float
    median: float
    upper: float


def scenario_branches(post: Posterior, driver: str) -> list[ScenarioBranch]:
    """Split the simulation by terciles of the most influential estimator's draw."""
    draws = post.estimator_draws.get(driver)
    if draws is None or draws.size == 0:
        return []
    q1, q2 = np.quantile(draws, [1 / 3, 2 / 3])
    masks = [
        ("low", draws <= q1, f"{driver} draw in its lowest tercile"),
        ("base", (draws > q1) & (draws <= q2), f"{driver} draw in its middle tercile"),
        ("high", draws > q2, f"{driver} draw in its highest tercile"),
    ]
    branches = []
    for label, mask, cond in masks:
        sub = post.samples[mask]
        if sub.size == 0:
            continue
        lo, med, hi = quantiles(sub, post.level)
        branches.append(ScenarioBranch(label, cond, float(mask.mean()), lo, med, hi))
    return branches


def most_influential(post: Posterior) -> str | None:
    """Estimator whose draws correlate most with the posterior samples (weighted)."""
    best, best_score = None, -1.0
    if post.samples.size < 2 or float(np.std(post.samples)) <= 1e-12:
        return None  # a point-mass posterior has no driver
    for name, draws in post.estimator_draws.items():
        if float(np.std(draws)) <= 1e-12:
            continue
        corr = float(np.corrcoef(draws, post.samples)[0, 1])
        if not np.isfinite(corr):
            continue
        score = abs(corr) * post.weights.get(name, 0.0)
        if score > best_score:
            best, best_score = name, score
    return best
