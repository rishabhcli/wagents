"""Walk-forward evaluation: re-fit each estimator on data available at every historical case and
score its forecast against what actually happened."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

import numpy as np

from thesislab.model.families import ewma_vol, gbm_probability, log_returns, periods_per_year
from thesislab.model.stats import compare, mean_scores, prob_normal_event


@dataclass
class WalkForwardResult:
    family: str
    n_cases: int
    window: str
    brier: float
    log_loss: float
    baseline: str
    baseline_brier: float
    baseline_log_loss: float
    positives: int
    brier_diff_se: float = math.inf
    effective_cases: float = 0.0

    @property
    def skill(self) -> float:
        return 1.0 - self.brier / self.baseline_brier if self.baseline_brier > 0 else 0.0

    @property
    def significant(self) -> bool:
        """One-sided Diebold–Mariano-style test at about 95%: the model's Brier score is below the baseline's by
        more than 1.645 overlap-adjusted standard errors of the paired difference."""
        return (self.brier - self.baseline_brier) + SIGNIFICANCE_Z * self.brier_diff_se < 0


SIGNIFICANCE_Z = 1.645


def paired_brier_se(
    probs: Sequence[float], base: Sequence[float], outcomes: Sequence[int], steps: int
) -> tuple[float, float]:
    """Standard error of the mean paired Brier difference (model − baseline) and the effective number of cases.

    Forecasts h steps ahead made every step overlap, so consecutive errors are correlated; the effective sample
    size is taken as n / h (the usual variance-inflation adjustment for h-step overlapping forecasts)."""
    d = np.array([(p - y) ** 2 - (b - y) ** 2 for p, b, y in zip(probs, base, outcomes, strict=True)], dtype=float)
    n_eff = max(len(d) / max(steps, 1), 1.0)
    if d.size < 2:
        return math.inf, n_eff
    return float(np.std(d, ddof=1) / math.sqrt(n_eff)), n_eff


def walk_forward_market(
    times: Sequence[datetime],
    prices: Sequence[float],
    frequency: str,
    ratio: float,
    comparator: str,
    steps: int,
    horizon_hours: float,
    *,
    cases: int = 120,
    min_history: int = 60,
    obs_per_year: float | None = None,
) -> WalkForwardResult:
    """Each case t: fit vol on data ≤ t, forecast P(S_{t+steps}/S_t cmp ratio); the baseline is the
    expanding-window base rate of the same event (the analogue estimator without seasonality)."""
    n = len(prices)
    end = n - steps
    start = max(min_history, end - cases)
    if end - start < 20:
        raise ValueError("not enough history for walk-forward evaluation")
    ppy = obs_per_year or periods_per_year(frequency)
    tau = horizon_hours / (24 * 365.25)
    probs, base, outs = [], [], []
    for t in range(start, end):
        hist = prices[: t + 1]
        rets = log_returns(hist)
        sigma = ewma_vol(rets[-250:]) * math.sqrt(ppy)
        # the event is S_{t+h} / S_t cmp ratio, i.e. a strike of S_t · ratio
        p = gbm_probability(hist[-1], hist[-1] * ratio, sigma, 0.0, tau, comparator)
        y = 1 if compare(prices[t + steps] / prices[t], comparator, ratio) else 0
        prior = [1 if compare(prices[i + steps] / prices[i], comparator, ratio) else 0 for i in range(0, t - steps + 1)]
        b = (sum(prior) + 0.5) / (len(prior) + 1.0)
        probs.append(min(max(p, 1e-4), 1 - 1e-4))
        base.append(b)
        outs.append(y)
    brier, ll = mean_scores(probs, outs)
    bb, bll = mean_scores(base, outs)
    se, n_eff = paired_brier_se(probs, base, outs, steps)
    return WalkForwardResult(
        family="market_model",
        n_cases=len(outs),
        window=f"{times[start].date()} → {times[end - 1].date()} ({frequency}, horizon {steps} step(s))",
        brier=brier,
        log_loss=ll,
        baseline="expanding-window base rate",
        baseline_brier=bb,
        baseline_log_loss=bll,
        positives=sum(outs),
        brier_diff_se=se,
        effective_cases=n_eff,
    )


def walk_forward_macro(
    times: Sequence[datetime],
    changes: Sequence[float],
    comparator: str,
    threshold_eff: float,
    *,
    cases: int = 60,
    trend_window: int = 6,
    resid_window: int = 36,
) -> WalkForwardResult:
    x = np.asarray(changes, dtype=float)
    start = max(trend_window + 12, x.size - cases)
    if x.size - start < 12:
        raise ValueError("not enough history for macro walk-forward evaluation")
    probs, base, outs = [], [], []
    for t in range(start, x.size):
        hist = x[:t]
        trend = float(np.mean(hist[-trend_window:]))
        resid = [hist[i] - float(np.mean(hist[i - trend_window : i])) for i in range(trend_window, hist.size)]
        sd = float(np.std(resid[-resid_window:], ddof=1))
        p = prob_normal_event(trend, sd, comparator, threshold_eff)
        prior = [1 if compare(v, comparator, threshold_eff) else 0 for v in hist]
        base.append((sum(prior) + 0.5) / (len(prior) + 1.0))
        probs.append(min(max(p, 1e-4), 1 - 1e-4))
        outs.append(1 if compare(float(x[t]), comparator, threshold_eff) else 0)
    brier, ll = mean_scores(probs, outs)
    bb, bll = mean_scores(base, outs)
    se, n_eff = paired_brier_se(probs, base, outs, 1)
    t0, t1 = times[min(start + 1, len(times) - 1)], times[-1]
    return WalkForwardResult(
        family="macro_model",
        n_cases=len(outs),
        window=f"{t0.date()} → {t1.date()} (monthly prints)",
        brier=brier,
        log_loss=ll,
        baseline="expanding-window base rate",
        baseline_brier=bb,
        baseline_log_loss=bll,
        positives=sum(outs),
        brier_diff_se=se,
        effective_cases=n_eff,
    )
