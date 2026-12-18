"""Numerical primitives: log-odds, normal distribution, scoring rules, rounding-aware thresholds."""

from __future__ import annotations

import math
from collections.abc import Sequence
from statistics import NormalDist

import numpy as np

EPS = 1e-6
_N = NormalDist()


def clip_p(p: float, eps: float = EPS) -> float:
    return min(1.0 - eps, max(eps, p))


def logit(p: float) -> float:
    p = clip_p(p)
    return math.log(p / (1.0 - p))


def sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def sigmoid_arr(x: np.ndarray) -> np.ndarray:
    return np.asarray(1.0 / (1.0 + np.exp(-np.clip(x, -40, 40))), dtype=float)


def logit_arr(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, EPS, 1 - EPS)
    return np.asarray(np.log(p / (1 - p)), dtype=float)


def norm_cdf(x: float) -> float:
    return _N.cdf(x)


def norm_ppf(q: float) -> float:
    return _N.inv_cdf(clip_p(q, 1e-12))


def brier(p: float, outcome: int) -> float:
    if outcome not in (0, 1):
        raise ValueError("outcome must be 0 or 1")
    if not 0.0 <= p <= 1.0:
        raise ValueError("probability must be within [0, 1]")
    return (p - outcome) ** 2


def log_loss(p: float, outcome: int, eps: float = 1e-4) -> float:
    if outcome not in (0, 1):
        raise ValueError("outcome must be 0 or 1")
    if not 0.0 <= p <= 1.0:
        raise ValueError("probability must be within [0, 1]")
    p = min(1 - eps, max(eps, p))
    return -math.log(p if outcome == 1 else 1 - p)


def mean_scores(probs: Sequence[float], outcomes: Sequence[int]) -> tuple[float, float]:
    if not probs or len(probs) != len(outcomes):
        raise ValueError("need equal, non-empty probability and outcome lists")
    b = sum(brier(p, y) for p, y in zip(probs, outcomes, strict=True)) / len(probs)
    ll = sum(log_loss(p, y) for p, y in zip(probs, outcomes, strict=True)) / len(probs)
    return b, ll


def compare(value: float, comparator: str, threshold: float) -> bool:
    if comparator == ">":
        return bool(value > threshold)
    if comparator == ">=":
        return bool(value >= threshold)
    if comparator == "<":
        return bool(value < threshold)
    if comparator == "<=":
        return bool(value <= threshold)
    raise ValueError(f"unknown comparator {comparator}")


def effective_threshold(threshold: float, comparator: str, rounding_decimals: int | None) -> float:
    """Threshold on the unrounded value implied by a source that reports rounded values.

    ``round(x, d) > K`` with K on the reporting grid ⇔ ``x ≥ K + ½·10⁻ᵈ``; ``round(x, d) ≥ K`` ⇔
    ``x ≥ K − ½·10⁻ᵈ``; symmetric for ``<`` and ``≤``. Without rounding the threshold is unchanged.
    """
    if rounding_decimals is None:
        return threshold
    half = 0.5 * 10.0 ** (-rounding_decimals)
    if comparator == ">":
        return threshold + half
    if comparator == ">=":
        return threshold - half
    if comparator == "<":
        return threshold - half
    return threshold + half


def prob_normal_event(mean: float, sd: float, comparator: str, threshold: float) -> float:
    """P(X cmp threshold) for X ~ N(mean, sd²). Ties have zero mass for continuous X."""
    if sd <= 0:
        return 1.0 if compare(mean, comparator, threshold) else 0.0
    above = 1.0 - norm_cdf((threshold - mean) / sd)
    return above if comparator in (">", ">=") else 1.0 - above


def quantiles(samples: np.ndarray, level: float) -> tuple[float, float, float]:
    lo = (1.0 - level) / 2.0
    q = np.quantile(samples, [lo, 0.5, 1.0 - lo])
    return float(q[0]), float(q[1]), float(q[2])
