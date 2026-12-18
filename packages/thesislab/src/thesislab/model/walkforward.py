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

    @property
    def skill(self) -> float:
        return 1.0 - self.brier / self.baseline_brier if self.baseline_brier > 0 else 0.0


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
) -> WalkForwardResult:
    """Each case t: fit vol on data ≤ t, forecast P(S_{t+steps}/S_t cmp ratio); the baseline is the
    expanding-window base rate of the same event (the analogue estimator without seasonality)."""
    n = len(prices)
    end = n - steps
    start = max(min_history, end - cases)
    if end - start < 20:
        raise ValueError("not enough history for walk-forward evaluation")
    ppy = periods_per_year(frequency)
    tau = horizon_hours / (24 * 365.25)
    probs, base, outs = [], [], []
    for t in range(start, end):
        hist = prices[: t + 1]
        rets = log_returns(hist)
        sigma = ewma_vol(rets[-250:]) * math.sqrt(ppy)
        p = gbm_probability(hist[-1], hist[-1] / ratio, sigma, 0.0, tau, comparator)
        y = 1 if compare(prices[t + steps] / prices[t], comparator, ratio) else 0
        prior = [1 if compare(prices[i + steps] / prices[i], comparator, ratio) else 0 for i in range(0, t - steps + 1)]
        b = (sum(prior) + 0.5) / (len(prior) + 1.0)
        probs.append(min(max(p, 1e-4), 1 - 1e-4))
        base.append(b)
        outs.append(y)
    brier, ll = mean_scores(probs, outs)
    bb, bll = mean_scores(base, outs)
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
    )
