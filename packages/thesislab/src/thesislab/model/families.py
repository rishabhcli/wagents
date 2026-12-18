"""Signal families. Each turns data into a declared probability distribution (estimators) or a
declared log-likelihood-ratio range (adjustments). No family ever receives a number from the model.

Estimator output: mean and standard deviation of the event probability in *logit* space.
Adjustment output: a log-likelihood-ratio interval [lo, hi] applied in the Bayesian update.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from thesislab.model.stats import (
    compare,
    logit,
    logit_arr,
    norm_cdf,
    prob_normal_event,
    sigmoid,
)

HOURS_PER_YEAR = 24 * 365.25


@dataclass
class EstimatorResult:
    family: str
    logit_mean: float
    logit_sd: float
    method: str
    rationale: str
    details: dict[str, float] = field(default_factory=dict)

    @property
    def probability(self) -> float:
        return sigmoid(self.logit_mean)


@dataclass
class AdjustmentResult:
    family: str
    log_lr: float
    log_lr_lo: float
    log_lr_hi: float
    method: str
    rationale: str
    details: dict[str, float] = field(default_factory=dict)


def _logit_summary(p_samples: np.ndarray) -> tuple[float, float]:
    z = logit_arr(p_samples)
    return float(np.mean(z)), float(max(np.std(z), 0.05))


# ----------------------------------------------------------------------------------------------
# returns and volatility
# ----------------------------------------------------------------------------------------------
def log_returns(prices: Sequence[float]) -> np.ndarray:
    arr = np.asarray(prices, dtype=float)
    arr = arr[arr > 0]
    if arr.size < 2:
        return np.array([], dtype=float)
    return np.diff(np.log(arr))


def ewma_vol(returns: np.ndarray, lam: float = 0.94) -> float:
    """EWMA (RiskMetrics) volatility per observation interval.

    Zero-mean convention throughout: the recursion averages squared returns, so it is seeded with the
    mean squared return of the first (up to) 20 observations rather than their demeaned variance."""
    if returns.size == 0:
        raise ValueError("no returns for volatility")
    var = float(np.mean(np.square(returns[: min(20, returns.size)])))
    for r in returns:
        var = lam * var + (1 - lam) * float(r) ** 2
    return math.sqrt(max(var, 1e-12))


def periods_per_year(frequency: str) -> float:
    return {"hourly": HOURS_PER_YEAR, "daily": 365.25, "weekly": 52.18, "monthly": 12.0}[frequency]


def observations_per_year(times: Sequence[datetime], fallback: float) -> float:
    """Empirical sampling rate from timestamps over the last (up to) 500 observations.

    Official daily series are business-daily (≈ 250 a year) while crypto trades every day (365) or hour
    (8,766); annualising volatility or converting a calendar horizon into observation steps with the
    nominal frequency would overstate business-daily variance by about 45%."""
    window = list(times[-500:])
    if len(window) < 20:
        return fallback
    span_years = (window[-1] - window[0]).total_seconds() / (365.25 * 86400)
    return (len(window) - 1) / span_years if span_years > 0 else fallback


# ----------------------------------------------------------------------------------------------
# market model: driftless-to-shrunk-momentum lognormal with parameter uncertainty
# ----------------------------------------------------------------------------------------------
def gbm_probability(
    spot: float, strike: float, sigma_annual: float, mu_annual: float, tau_years: float, comparator: str
) -> float:
    """P(S_T cmp K) for geometric Brownian motion."""
    if spot <= 0 or strike <= 0:
        raise ValueError("spot and strike must be positive")
    if tau_years <= 0 or sigma_annual <= 0:
        return 1.0 if compare(spot, comparator, strike) else 0.0
    d = (math.log(spot / strike) + (mu_annual - 0.5 * sigma_annual**2) * tau_years) / (
        sigma_annual * math.sqrt(tau_years)
    )
    above = norm_cdf(d)
    return above if comparator in (">", ">=") else 1.0 - above


def market_model(
    prices: Sequence[float],
    frequency: str,
    strike: float,
    comparator: str,
    horizon_hours: float,
    rng: np.random.Generator,
    *,
    momentum_lookback: int = 30,
    momentum_shrink: float = 0.25,
    n_draws: int = 4000,
    vol_scale: float = 1.0,
    obs_per_year: float | None = None,
) -> EstimatorResult:
    rets = log_returns(prices)
    if rets.size < 20:
        raise ValueError(f"need at least 20 returns for the market model, have {rets.size}")
    ppy = obs_per_year or periods_per_year(frequency)
    sigma_per = ewma_vol(rets[-250:]) * vol_scale
    sigma_ann = sigma_per * math.sqrt(ppy)
    window = rets[-momentum_lookback:]
    mu_hat = float(np.mean(window)) * ppy
    mu = momentum_shrink * mu_hat
    mu_se = momentum_shrink * sigma_ann / math.sqrt(max(len(window) / ppy, 1e-9) * ppy) * math.sqrt(ppy)
    tau = horizon_hours / HOURS_PER_YEAR
    spot = float(prices[-1])
    n_eff = min(len(rets), 250)
    sig_draws = sigma_ann * np.sqrt(rng.chisquare(n_eff - 1, n_draws) / (n_eff - 1))
    mu_draws = rng.normal(mu, max(mu_se, 1e-9), n_draws)
    if tau <= 0:
        p = np.full(n_draws, 1.0 if compare(spot, comparator, strike) else 0.0)
    else:
        d = (math.log(spot / strike) + (mu_draws - 0.5 * sig_draws**2) * tau) / (sig_draws * math.sqrt(tau))
        above = 0.5 * (1 + np.vectorize(math.erf)(d / math.sqrt(2)))
        p = above if comparator in (">", ">=") else 1 - above
    m, s = _logit_summary(p)
    point = gbm_probability(spot, strike, sigma_ann, mu, tau, comparator) if tau > 0 else float(p[0])
    return EstimatorResult(
        family="market_model",
        logit_mean=m,
        logit_sd=s,
        method="lognormal (GBM) with EWMA(0.94) volatility and 25%-shrunk momentum drift; parameter uncertainty sampled",
        rationale=(
            f"spot {spot:.6g} vs strike {strike:.6g} over {horizon_hours:.1f} h with annualised vol {sigma_ann:.3f}"
        ),
        details={
            "spot": spot,
            "strike": strike,
            "sigma_annual": sigma_ann,
            "mu_annual_shrunk": mu,
            "tau_years": tau,
            "point_probability": point,
            "n_returns": float(rets.size),
            "observations_per_year": ppy,
        },
    )


def strike_for_probability(
    spot: float, sigma_annual: float, mu_annual: float, tau_years: float, comparator: str, target_p: float
) -> float | None:
    """Invert the GBM model: the *spot* level at which P(S_T cmp K) equals ``target_p`` for fixed K is
    found by solving for log-moneyness. Returns the spot multiplier relative to the strike."""
    if tau_years <= 0 or sigma_annual <= 0 or not 0 < target_p < 1:
        return None
    from thesislab.model.stats import norm_ppf

    q = target_p if comparator in (">", ">=") else 1 - target_p
    d = norm_ppf(q)
    log_s_over_k = d * sigma_annual * math.sqrt(tau_years) - (mu_annual - 0.5 * sigma_annual**2) * tau_years
    return math.exp(log_s_over_k)


# ----------------------------------------------------------------------------------------------
# historical analogues: base rate of the same relative move over the same horizon
# ----------------------------------------------------------------------------------------------
def analogue_outcomes(
    times: Sequence[datetime],
    prices: Sequence[float],
    ratio: float,
    comparator: str,
    steps: int,
    *,
    months: set[int] | None = None,
) -> list[int]:
    outs = []
    for i in range(len(prices) - steps):
        if months is not None and times[i].month not in months:
            continue
        if prices[i] <= 0:
            continue
        outs.append(1 if compare(prices[i + steps] / prices[i], comparator, ratio) else 0)
    return outs


def historical_analogues(
    times: Sequence[datetime],
    prices: Sequence[float],
    ratio: float,
    comparator: str,
    steps: int,
    rng: np.random.Generator,
    *,
    seasonal_months: set[int] | None = None,
    n_draws: int = 4000,
) -> EstimatorResult:
    if steps < 1:
        raise ValueError("analogue horizon must be at least one observation step")
    outcomes = analogue_outcomes(times, prices, ratio, comparator, steps, months=seasonal_months)
    used_seasonal = seasonal_months is not None
    if used_seasonal and len(outcomes) < 30:
        outcomes = analogue_outcomes(times, prices, ratio, comparator, steps)
        used_seasonal = False
    if len(outcomes) < 10:
        raise ValueError(f"only {len(outcomes)} analogue windows available")
    n_raw = len(outcomes)
    k_raw = sum(outcomes)
    # overlapping windows are not independent: effective sample size n / steps
    n_eff = max(n_raw / steps, 2.0)
    k_eff = k_raw / n_raw * n_eff
    p = rng.beta(k_eff + 0.5, n_eff - k_eff + 0.5, n_draws)
    m, s = _logit_summary(p)
    return EstimatorResult(
        family="historical_analogues",
        logit_mean=m,
        logit_sd=s,
        method="Beta-Jeffreys posterior on the frequency of the same relative move over the same horizon "
        "(overlapping windows, effective n = n/steps)"
        + (" restricted to the same calendar months" if used_seasonal else ""),
        rationale=f"{k_raw} of {n_raw} historical windows met the condition (effective n {n_eff:.1f})",
        details={
            "windows": float(n_raw),
            "hits": float(k_raw),
            "effective_n": n_eff,
            "ratio": ratio,
            "seasonal": 1.0 if used_seasonal else 0.0,
        },
    )


# ----------------------------------------------------------------------------------------------
# macro model: next print ~ trend + residual noise
# ----------------------------------------------------------------------------------------------
def pct_changes(values: Sequence[float], lag: int = 1) -> list[float]:
    return [100.0 * (values[i] / values[i - lag] - 1.0) for i in range(lag, len(values)) if values[i - lag] != 0]


def macro_model(
    changes: Sequence[float],
    comparator: str,
    threshold_eff: float,
    steps_ahead: int,
    rng: np.random.Generator,
    *,
    trend_window: int = 6,
    resid_window: int = 36,
    n_draws: int = 4000,
) -> EstimatorResult:
    x = np.asarray(changes, dtype=float)
    if x.size < trend_window + 12:
        raise ValueError(f"need at least {trend_window + 12} observations for the macro model, have {x.size}")
    trend = float(np.mean(x[-trend_window:]))
    resid = [x[i] - float(np.mean(x[i - trend_window : i])) for i in range(trend_window, x.size)]
    resid_arr = np.asarray(resid[-resid_window:])
    sd = float(np.std(resid_arr, ddof=1))
    n = resid_arr.size
    sd_h = sd * math.sqrt(max(steps_ahead, 1))
    trend_se = sd / math.sqrt(trend_window)
    sd_draws = sd_h * np.sqrt(rng.chisquare(n - 1, n_draws) / (n - 1))
    mean_draws = rng.normal(trend, trend_se, n_draws)
    above = 1.0 - 0.5 * (1 + np.vectorize(math.erf)((threshold_eff - mean_draws) / (sd_draws * math.sqrt(2))))
    p = above if comparator in (">", ">=") else 1.0 - above
    m, s = _logit_summary(p)
    return EstimatorResult(
        family="macro_model",
        logit_mean=m,
        logit_sd=s,
        method=f"next value ~ N(mean of last {trend_window}, residual sd over last {resid_window}); "
        "trend and sd uncertainty sampled",
        rationale=f"trend {trend:.3f} vs effective threshold {threshold_eff:.3f}, residual sd {sd:.3f} ({steps_ahead} step(s) ahead)",
        details={
            "trend": trend,
            "residual_sd": sd,
            "threshold_effective": threshold_eff,
            "steps_ahead": float(steps_ahead),
            "point_probability": prob_normal_event(trend, sd_h, comparator, threshold_eff),
        },
    )


# ----------------------------------------------------------------------------------------------
# prediction market: implied probability with spread-based uncertainty
# ----------------------------------------------------------------------------------------------
def prediction_market(bid: float | None, ask: float | None, last: float | None, *, same_event: bool) -> EstimatorResult:
    if bid is not None and ask is not None and 0 <= bid <= ask <= 1 and ask > 0:
        mid = (bid + ask) / 2
        lo, hi = max(bid, 0.005), min(ask, 0.995)
        sd = max((logit(hi) - logit(lo)) / 4, 0.1)
        basis = f"mid of bid {bid:.3f} / ask {ask:.3f}"
    elif last is not None and 0 < last < 1:
        mid, sd, basis = last, 0.35, f"last trade {last:.3f} (no two-sided quote)"
    else:
        raise ValueError("market has no usable price")
    if not same_event:
        sd = max(sd, 0.5) * 1.5
    return EstimatorResult(
        family="prediction_market",
        logit_mean=logit(min(max(mid, 0.005), 0.995)),
        logit_sd=sd,
        method="market-implied probability (mid); spread mapped to logit uncertainty; treated as one prior, not truth",
        rationale=basis + ("" if same_event else "; settles on a different definition, uncertainty widened"),
        details={
            "mid": mid,
            "bid": bid if bid is not None else float("nan"),
            "ask": ask if ask is not None else float("nan"),
        },
    )


# ----------------------------------------------------------------------------------------------
# funding / positioning
# ----------------------------------------------------------------------------------------------
FUNDING_KAPPA = 0.05  # log-LR per standard deviation of funding (declared, judgmental)


def funding_adjustment(current: float, history: Sequence[float], comparator: str) -> AdjustmentResult:
    hist = np.asarray([h for h in history if h is not None], dtype=float)
    if hist.size < 10:
        raise ValueError(f"need at least 10 funding observations, have {hist.size}")
    sd = float(np.std(hist))
    z = 0.0 if sd == 0 else (current - float(np.mean(hist))) / sd
    z = max(-3.0, min(3.0, z))
    direction = -1.0 if comparator in (">", ">=") else 1.0  # crowded longs weigh on upside targets
    log_lr = direction * FUNDING_KAPPA * z
    return AdjustmentResult(
        family="funding_liquidity",
        log_lr=log_lr,
        log_lr_lo=min(log_lr * 0.5, log_lr * 1.5),
        log_lr_hi=max(log_lr * 0.5, log_lr * 1.5),
        method=f"log LR = ∓{FUNDING_KAPPA} × clip(z_funding, ±3); positive funding (crowded longs) weighs on upside targets",
        rationale=f"current funding {current:.6f} is z = {z:.2f} vs {hist.size} historical prints",
        details={"funding_z": z, "current_funding": current},
    )


# ----------------------------------------------------------------------------------------------
# physical constraints: weather-driven demand and storage
# ----------------------------------------------------------------------------------------------
HDD_COEF = 0.25  # log-LR per +10% heating-degree-day anomaly (declared)
STORAGE_COEF = 0.20  # log-LR per +5% storage surplus vs 5-year average (declared)
PHYSICAL_CAP = math.log(1.5)


def physical_adjustment(
    hdd_anomaly_pct: float | None, storage_surplus_pct: float | None, comparator: str
) -> AdjustmentResult:
    if hdd_anomaly_pct is None and storage_surplus_pct is None:
        raise ValueError("no physical inputs")
    bullish = 0.0
    parts = []
    if hdd_anomaly_pct is not None:
        bullish += HDD_COEF * (hdd_anomaly_pct / 10.0)
        parts.append(f"HDD anomaly {hdd_anomaly_pct:+.1f}%")
    if storage_surplus_pct is not None:
        bullish -= STORAGE_COEF * (storage_surplus_pct / 5.0)
        parts.append(f"storage vs 5-yr avg {storage_surplus_pct:+.1f}%")
    bullish = max(-PHYSICAL_CAP, min(PHYSICAL_CAP, bullish))
    log_lr = bullish if comparator in (">", ">=") else -bullish
    return AdjustmentResult(
        family="physical_constraints",
        log_lr=log_lr,
        log_lr_lo=min(0.5 * log_lr, 1.5 * log_lr),
        log_lr_hi=max(0.5 * log_lr, 1.5 * log_lr),
        method=f"log LR = {HDD_COEF}·(HDD anomaly/10%) − {STORAGE_COEF}·(storage surplus/5%), capped at ±ln 1.5; "
        "range 0.5×–1.5× of the point effect (judgmental coefficients, no walk-forward)",
        rationale="; ".join(parts),
        details={
            "hdd_anomaly_pct": hdd_anomaly_pct if hdd_anomaly_pct is not None else float("nan"),
            "storage_surplus_pct": storage_surplus_pct if storage_surplus_pct is not None else float("nan"),
        },
    )


def hdd_from_forecast(
    periods: Sequence[tuple[datetime, datetime, float, bool]], base_f: float = 65.0
) -> dict[str, float]:
    """Daily HDD from NWS day/night periods: mean of the day high and following night low."""
    highs: dict[str, float] = {}
    lows: dict[str, float] = {}
    for start, _end, temp, daytime in periods:
        key = start.strftime("%Y-%m-%d")
        if daytime:
            highs[key] = temp
        else:
            lows.setdefault(key, temp)
    out = {}
    for day, high in highs.items():
        if day in lows:
            out[day] = max(0.0, base_f - (high + lows[day]) / 2)
    return out


# ----------------------------------------------------------------------------------------------
# literature and company evidence: declared grade table
# ----------------------------------------------------------------------------------------------
GRADE_LOG_LR = {"A": 0.20, "B": 0.12, "C": 0.05, "D": 0.0}
RELEVANCE_WEIGHT = {"high": 1.0, "medium": 0.6, "low": 0.3}
LITERATURE_CAP = 0.5


def grade_evidence(
    evidence_type: str, identification: str, out_of_sample: bool | None, verified: bool, text_basis: str
) -> str:
    if not verified or evidence_type == "unsupported_commentary" or text_basis == "metadata_only":
        return "D"
    if evidence_type == "causal" and identification in {"experimental", "quasi_experimental", "structural_model"}:
        return "A"
    if evidence_type == "causal" or (evidence_type == "predictive_correlation" and out_of_sample):
        return "B"
    return "C"


def evidence_log_lr(grade: str, direction: str, relevance: str) -> float:
    sign = {"supports": 1.0, "opposes": -1.0}.get(direction, 0.0)
    return sign * GRADE_LOG_LR[grade] * RELEVANCE_WEIGHT.get(relevance, 0.3)


def combine_evidence(log_lrs: Sequence[float], family: str) -> AdjustmentResult:
    ordered = sorted((x for x in log_lrs if x != 0.0), key=abs, reverse=True)
    if not ordered:
        raise ValueError("no graded evidence with a direction")
    total = sum(x * 0.5**i for i, x in enumerate(ordered))  # geometric discount for correlated studies
    total = max(-LITERATURE_CAP, min(LITERATURE_CAP, total))
    return AdjustmentResult(
        family=family,
        log_lr=total,
        log_lr_lo=min(0.5 * total, 1.5 * total),
        log_lr_hi=max(0.5 * total, 1.5 * total),
        method="Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5",
        rationale=f"{len(ordered)} directional evidence item(s)",
        details={"items": float(len(ordered))},
    )


# ----------------------------------------------------------------------------------------------
# macro nowcast: target change regressed on a higher-frequency driver's change in the same month
# ----------------------------------------------------------------------------------------------
def monthly_average(points: Sequence[tuple[datetime, float]]) -> dict[tuple[int, int], tuple[float, int]]:
    """(year, month) -> (average value, number of observations)."""
    acc: dict[tuple[int, int], list[float]] = {}
    for t, v in points:
        acc.setdefault((t.year, t.month), []).append(v)
    return {k: (sum(v) / len(v), len(v)) for k, v in acc.items()}


def _prev(key: tuple[int, int]) -> tuple[int, int]:
    y, m = key
    return (y, m - 1) if m > 1 else (y - 1, 12)


def driver_changes(points: Sequence[tuple[datetime, float]]) -> dict[tuple[int, int], tuple[float, int]]:
    """Month-over-month % change of the monthly average driver level, with the observation count."""
    avg = monthly_average(points)
    out = {}
    for key, (value, count) in avg.items():
        prev = avg.get(_prev(key))
        if prev and prev[0] != 0:
            out[key] = (100.0 * (value / prev[0] - 1.0), count)
    return out


@dataclass
class NowcastFit:
    intercept: float
    slope: float
    resid_sd: float
    n: int
    x_mean: float
    sxx: float

    def predict(self, x: float) -> tuple[float, float]:
        se = self.resid_sd * math.sqrt(1 + 1 / self.n + (x - self.x_mean) ** 2 / max(self.sxx, 1e-12))
        return self.intercept + self.slope * x, se


def fit_nowcast(ys: Sequence[float], xs: Sequence[float]) -> NowcastFit:
    if len(ys) != len(xs) or len(ys) < 24:
        raise ValueError(f"need at least 24 overlapping months for a nowcast regression, have {len(ys)}")
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    xm = float(x.mean())
    sxx = float(((x - xm) ** 2).sum())
    if sxx <= 0:
        raise ValueError("driver has no variation")
    slope = float(((x - xm) * (y - y.mean())).sum() / sxx)
    intercept = float(y.mean() - slope * xm)
    resid = y - (intercept + slope * x)
    sd = float(np.sqrt((resid**2).sum() / (len(y) - 2)))
    return NowcastFit(intercept, slope, sd, len(y), xm, sxx)


def driver_changes_first_k(
    points: Sequence[tuple[datetime, float]], k: int
) -> dict[tuple[int, int], tuple[float, int]]:
    """Month-over-month % change of the average of the first ``k`` observations of each month against the
    full average of the previous month: what a forecaster knows ``k`` observations into a month."""
    if k < 1:
        raise ValueError("need at least one driver observation in the month")
    rows: dict[tuple[int, int], list[tuple[datetime, float]]] = {}
    for t, v in points:
        rows.setdefault((t.year, t.month), []).append((t, v))
    full = monthly_average(points)
    out = {}
    for key, values in rows.items():
        first = [v for _, v in sorted(values)[:k]]
        prev = full.get(_prev(key))
        if prev and prev[0] != 0 and first:
            out[key] = (100.0 * (sum(first) / len(first) / prev[0] - 1.0), len(first))
    return out


def macro_nowcast(
    target: dict[tuple[int, int], float],
    driver: dict[tuple[int, int], tuple[float, int]],
    ref: tuple[int, int],
    comparator: str,
    threshold_eff: float,
    rng: np.random.Generator,
    *,
    window: int = 60,
    min_train: int = 36,
    n_draws: int = 4000,
) -> tuple[EstimatorResult, list[tuple[float, float, int]]]:
    """Nowcast estimator plus walk-forward triples (probability, expanding base rate, outcome).

    ``driver`` must hold the same information set for every month (e.g. :func:`driver_changes_first_k` with the
    number of observations available in the reference month), so the fit, the walk-forward and the live nowcast
    are like for like. Every walk-forward case refits on the ``window`` months strictly before it (at least
    ``min_train``)."""
    if ref not in driver:
        raise ValueError(f"no driver observations in the reference month {ref[0]}-{ref[1]:02d}")
    history = sorted(k for k in target if k in driver and k < ref)
    months = history[-window:]
    fit = fit_nowcast([target[k] for k in months], [driver[k][0] for k in months])
    x_ref, count = driver[ref]
    mean, se = fit.predict(x_ref)
    n = fit.n
    sd_draws = se * np.sqrt(rng.chisquare(n - 2, n_draws) / (n - 2))
    mean_draws = rng.normal(mean, fit.resid_sd / math.sqrt(n), n_draws)
    above = 1.0 - 0.5 * (1 + np.vectorize(math.erf)((threshold_eff - mean_draws) / (sd_draws * math.sqrt(2))))
    p = above if comparator in (">", ">=") else 1.0 - above
    m, s = _logit_summary(p)
    triples: list[tuple[float, float, int]] = []
    for i in range(min_train, len(history)):
        case = history[i]
        train = history[max(0, i - window) : i]
        try:
            f = fit_nowcast([target[k] for k in train], [driver[k][0] for k in train])
        except ValueError:
            continue
        mu, sd = f.predict(driver[case][0])
        earlier = [1 if compare(v, comparator, threshold_eff) else 0 for k, v in target.items() if k < case]
        base = (sum(earlier) + 0.5) / (len(earlier) + 1.0)
        triples.append(
            (
                prob_normal_event(mu, sd, comparator, threshold_eff),
                base,
                1 if compare(target[case], comparator, threshold_eff) else 0,
            )
        )
    return (
        EstimatorResult(
            family="macro_model",
            logit_mean=m,
            logit_sd=s,
            method=f"nowcast regression: target change = a + b × driver change (same month, first {count} driver "
            f"observation(s) of each month), last {fit.n} months; prediction-interval and parameter uncertainty sampled",
            rationale=(
                f"driver change {x_ref:+.2f}% in {ref[0]}-{ref[1]:02d} (first {count} obs) → "
                f"nowcast {mean:+.3f} (slope {fit.slope:.4f}, residual sd {fit.resid_sd:.3f}) vs effective threshold "
                f"{threshold_eff:.3f}"
            ),
            details={
                "nowcast_mean": mean,
                "nowcast_se": se,
                "slope": fit.slope,
                "intercept": fit.intercept,
                "driver_change": x_ref,
                "driver_obs": float(count),
                "point_probability": prob_normal_event(mean, se, comparator, threshold_eff),
            },
        ),
        triples,
    )
