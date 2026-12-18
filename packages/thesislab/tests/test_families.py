"""Unit tests: signal-family estimators and adjustments (market model, analogues, macro, prediction
market, funding, physical constraints, evidence grading, nowcast)."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from thesislab.model.families import (
    LITERATURE_CAP,
    PHYSICAL_CAP,
    combine_evidence,
    driver_changes,
    driver_changes_first_k,
    evidence_log_lr,
    ewma_vol,
    fit_nowcast,
    funding_adjustment,
    gbm_probability,
    grade_evidence,
    hdd_from_forecast,
    historical_analogues,
    log_returns,
    macro_model,
    macro_nowcast,
    market_model,
    monthly_average,
    pct_changes,
    physical_adjustment,
    prediction_market,
    strike_for_probability,
)
from thesislab.model.stats import sigmoid

pytestmark = pytest.mark.unit
T0 = datetime(2020, 1, 1, tzinfo=UTC)


def _gbm_path(n: int, sigma_per: float, seed: int = 7, start: float = 100.0) -> list[float]:
    rng = np.random.default_rng(seed)
    return list(start * np.exp(np.cumsum(rng.normal(0.0, sigma_per, n))))


# --------------------------------------------------------------------------- returns and GBM
def test_log_returns_drops_non_positive_prices() -> None:
    assert log_returns([100, 0, 110]).tolist() == pytest.approx([math.log(1.1)])
    assert log_returns([5]).size == 0


def test_ewma_vol_constant_and_empty() -> None:
    assert ewma_vol(np.full(50, 0.01)) == pytest.approx(0.01, rel=1e-6)
    with pytest.raises(ValueError):
        ewma_vol(np.array([]))


def test_gbm_probability_symmetry_and_degenerate_horizon() -> None:
    sigma, tau = 0.5, 0.25
    at_median = gbm_probability(100, 100, sigma, 0.5 * sigma**2, tau, ">")  # d = 0
    assert at_median == pytest.approx(0.5)
    assert gbm_probability(100, 90, sigma, 0, tau, "<") == pytest.approx(
        1 - gbm_probability(100, 90, sigma, 0, tau, ">")
    )
    assert gbm_probability(100, 90, sigma, 0, 0.0, ">") == 1.0
    with pytest.raises(ValueError):
        gbm_probability(0, 90, sigma, 0, tau, ">")


def test_strike_for_probability_inverts_gbm() -> None:
    sigma, mu, tau = 0.6, 0.05, 30 / 365.25
    for comparator in (">", "<"):
        mult = strike_for_probability(1.0, sigma, mu, tau, comparator, 0.3)
        assert mult is not None
        assert gbm_probability(100 * mult, 100, sigma, mu, tau, comparator) == pytest.approx(0.3, abs=1e-9)
    assert strike_for_probability(1.0, sigma, mu, 0.0, ">", 0.3) is None


def test_market_model_is_seeded_and_ordered() -> None:
    prices = _gbm_path(400, 0.01)
    spot = prices[-1]
    a = market_model(prices, "hourly", spot * 1.02, ">", 24, np.random.default_rng(1))
    b = market_model(prices, "hourly", spot * 1.02, ">", 24, np.random.default_rng(1))
    assert (a.logit_mean, a.logit_sd) == (b.logit_mean, b.logit_sd)
    lower_strike = market_model(prices, "hourly", spot * 0.98, ">", 24, np.random.default_rng(1))
    assert sigmoid(lower_strike.logit_mean) > sigmoid(a.logit_mean)
    assert a.details["n_returns"] == 399 and a.logit_sd >= 0.05


def test_market_model_requires_history_and_handles_zero_horizon() -> None:
    with pytest.raises(ValueError, match="at least 20 returns"):
        market_model(_gbm_path(10, 0.01), "hourly", 100, ">", 24, np.random.default_rng(1))
    prices = _gbm_path(100, 0.01)
    est = market_model(prices, "hourly", prices[-1] * 0.5, ">", 0, np.random.default_rng(1))
    assert sigmoid(est.logit_mean) > 0.99  # already above the strike at expiry


# --------------------------------------------------------------------------- analogues
def test_historical_analogues_counts_and_effective_n() -> None:
    times = [T0 + timedelta(days=i) for i in range(200)]
    prices = [100.0 * (1.001**i) for i in range(200)]  # always rising
    est = historical_analogues(times, prices, 1.0, ">", 5, np.random.default_rng(3))
    assert est.details["windows"] == 195 and est.details["hits"] == 195
    assert est.details["effective_n"] == pytest.approx(39.0)
    assert sigmoid(est.logit_mean) > 0.9


def test_historical_analogues_seasonal_fallback_and_minimum() -> None:
    times = [T0 + timedelta(days=i) for i in range(120)]
    prices = _gbm_path(120, 0.02, seed=11)
    # only ~31 January windows exist with steps=5 → fewer than 30 seasonal windows? keep a month with 28
    est = historical_analogues(times, prices, 1.0, ">", 5, np.random.default_rng(3), seasonal_months={2})
    assert est.details["seasonal"] == 0.0  # fell back to all windows
    with pytest.raises(ValueError, match="analogue windows"):
        historical_analogues(times[:12], prices[:12], 1.0, ">", 5, np.random.default_rng(3))
    with pytest.raises(ValueError, match="at least one"):
        historical_analogues(times, prices, 1.0, ">", 0, np.random.default_rng(3))


# --------------------------------------------------------------------------- macro model
def test_pct_changes_skips_zero_base() -> None:
    assert pct_changes([100, 110, 0, 5]) == pytest.approx([10.0, -100.0])


def test_macro_model_direction_and_minimum_history() -> None:
    rng = np.random.default_rng(5)
    changes = list(0.3 + rng.normal(0, 0.1, 60))
    hi = macro_model(changes, ">", -0.05, 1, np.random.default_rng(9))
    assert sigmoid(hi.logit_mean) > 0.95
    lo = macro_model(changes, "<", -0.05, 1, np.random.default_rng(9))
    assert sigmoid(lo.logit_mean) < 0.05
    assert hi.details["threshold_effective"] == -0.05
    with pytest.raises(ValueError, match="at least 18"):
        macro_model(changes[:10], ">", 0.0, 1, np.random.default_rng(9))


# --------------------------------------------------------------------------- prediction market
def test_prediction_market_mid_and_spread() -> None:
    est = prediction_market(0.45, 0.47, None, same_event=True)
    assert sigmoid(est.logit_mean) == pytest.approx(0.46)
    assert est.logit_sd == pytest.approx(0.1)  # floor for a tight spread
    wide = prediction_market(0.2, 0.6, None, same_event=True)
    assert wide.logit_sd > 0.4


def test_prediction_market_different_event_is_widened() -> None:
    same = prediction_market(0.45, 0.47, None, same_event=True)
    other = prediction_market(0.45, 0.47, None, same_event=False)
    assert other.logit_sd >= 0.75 > same.logit_sd
    assert "different definition" in other.rationale


def test_prediction_market_last_trade_and_unusable() -> None:
    est = prediction_market(None, None, 0.3, same_event=True)
    assert sigmoid(est.logit_mean) == pytest.approx(0.3) and est.logit_sd == 0.35
    with pytest.raises(ValueError):
        prediction_market(0.6, 0.4, None, same_event=True)  # crossed book, no last trade
    with pytest.raises(ValueError):
        prediction_market(None, None, 1.0, same_event=True)


# --------------------------------------------------------------------------- funding
def test_funding_adjustment_sign_and_clip() -> None:
    hist = [0.0001 * ((-1) ** i) for i in range(40)]
    crowded = funding_adjustment(0.01, hist, ">")
    assert crowded.log_lr < 0 and crowded.details["funding_z"] == 3.0
    assert crowded.log_lr == pytest.approx(-0.15)
    assert funding_adjustment(0.01, hist, "<").log_lr == pytest.approx(0.15)
    assert crowded.log_lr_lo <= crowded.log_lr <= crowded.log_lr_hi
    with pytest.raises(ValueError, match="at least 10"):
        funding_adjustment(0.01, hist[:5], ">")


# --------------------------------------------------------------------------- physical constraints
def test_physical_adjustment_caps_and_flips() -> None:
    # the recorded energy case: HDD forecast 24.7% below normal, storage 6.2% above the 5-year average
    adj = physical_adjustment(-24.7, 6.2, ">")
    assert adj.log_lr == pytest.approx(-PHYSICAL_CAP)
    assert physical_adjustment(-24.7, 6.2, "<").log_lr == pytest.approx(PHYSICAL_CAP)
    mild = physical_adjustment(4.0, None, ">")
    assert mild.log_lr == pytest.approx(0.1)
    assert (mild.log_lr_lo, mild.log_lr_hi) == pytest.approx((0.05, 0.15))
    assert math.isnan(mild.details["storage_surplus_pct"])
    with pytest.raises(ValueError):
        physical_adjustment(None, None, ">")


def test_hdd_from_forecast_pairs_day_and_night() -> None:
    d = datetime(2026, 12, 20, 12, tzinfo=UTC)
    periods = [
        (d, d + timedelta(hours=6), 40.0, True),
        (d + timedelta(hours=6), d + timedelta(hours=18), 20.0, False),
        (d + timedelta(days=1), d + timedelta(days=1, hours=6), 70.0, True),  # no night yet
    ]
    assert hdd_from_forecast(periods) == {"2026-12-20": pytest.approx(35.0)}


# --------------------------------------------------------------------------- evidence grading
@pytest.mark.parametrize(
    ("args", "grade"),
    [
        (("causal", "experimental", None, True, "full_text"), "A"),
        (("causal", "observational", None, True, "abstract"), "B"),
        (("predictive_correlation", "none", True, True, "abstract"), "B"),
        (("predictive_correlation", "none", False, True, "abstract"), "C"),
        (("causal", "experimental", None, False, "full_text"), "D"),
        (("causal", "experimental", None, True, "metadata_only"), "D"),
        (("unsupported_commentary", "none", None, True, "full_text"), "D"),
    ],
)
def test_grade_evidence_table(args: tuple[str, str, bool | None, bool, str], grade: str) -> None:
    assert grade_evidence(*args) == grade


def test_evidence_log_lr_and_combination() -> None:
    assert evidence_log_lr("A", "supports", "high") == pytest.approx(0.2)
    assert evidence_log_lr("B", "opposes", "medium") == pytest.approx(-0.072)
    assert evidence_log_lr("A", "neutral", "high") == 0.0
    adj = combine_evidence([0.2, 0.12, -0.05, 0.0], "literature")
    assert adj.log_lr == pytest.approx(0.2 + 0.5 * 0.12 - 0.25 * 0.05)
    assert adj.details["items"] == 3
    capped = combine_evidence([0.2] * 40, "literature")
    assert capped.log_lr <= LITERATURE_CAP
    with pytest.raises(ValueError):
        combine_evidence([0.0, 0.0], "literature")


# --------------------------------------------------------------------------- nowcast
def _monthly(n: int, start: datetime = T0) -> list[tuple[int, int]]:
    keys, y, m = [], start.year, start.month
    for _ in range(n):
        keys.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return keys


def test_monthly_average_and_driver_changes() -> None:
    pts = [(datetime(2026, 1, d, tzinfo=UTC), 100.0) for d in (5, 12)] + [
        (datetime(2026, 2, d, tzinfo=UTC), v) for d, v in ((2, 110.0), (9, 120.0))
    ]
    assert monthly_average(pts) == {(2026, 1): (100.0, 2), (2026, 2): (115.0, 2)}
    assert driver_changes(pts) == {(2026, 2): (pytest.approx(15.0), 2)}


def test_fit_nowcast_recovers_a_line_and_rejects_degenerate_input() -> None:
    rng = np.random.default_rng(2)
    xs = list(rng.normal(0, 3, 48))
    ys = [0.2 + 0.03 * x + e for x, e in zip(xs, rng.normal(0, 0.01, 48), strict=True)]
    fit = fit_nowcast(ys, xs)
    assert fit.slope == pytest.approx(0.03, abs=0.003) and fit.intercept == pytest.approx(0.2, abs=0.01)
    mean, se = fit.predict(10.0)
    assert mean == pytest.approx(0.5, abs=0.05) and se > fit.resid_sd
    with pytest.raises(ValueError, match="24"):
        fit_nowcast(ys[:10], xs[:10])
    with pytest.raises(ValueError, match="variation"):
        fit_nowcast(ys, [1.0] * 48)


def test_driver_changes_first_k_uses_only_early_observations() -> None:
    pts = [(datetime(2026, 1, d, tzinfo=UTC), 100.0) for d in (5, 12, 19, 26)] + [
        (datetime(2026, 2, d, tzinfo=UTC), v) for d, v in ((2, 110.0), (9, 130.0), (16, 500.0))
    ]
    first2 = driver_changes_first_k(pts, 2)
    assert first2[(2026, 2)] == (pytest.approx(20.0), 2)  # mean(110, 130) vs January's 100
    assert driver_changes_first_k(pts, 1)[(2026, 2)] == (pytest.approx(10.0), 1)
    with pytest.raises(ValueError):
        driver_changes_first_k(pts, 0)


def test_macro_nowcast_estimator_and_walk_forward_triples() -> None:
    rng = np.random.default_rng(4)
    keys = _monthly(97)
    driver = {k: (float(x), 2) for k, x in zip(keys, rng.normal(0, 4, 97), strict=True)}
    target = {k: 0.2 + 0.03 * driver[k][0] + float(e) for k, e in zip(keys[:-1], rng.normal(0, 0.05, 96), strict=True)}
    ref = keys[-1]
    est, triples = macro_nowcast(target, driver, ref, ">", 0.15, np.random.default_rng(8))
    expected_mean = 0.2 + 0.03 * driver[ref][0]
    assert est.details["nowcast_mean"] == pytest.approx(expected_mean, abs=0.05)
    assert len(triples) == 96 - 36  # every month with at least 36 months of history
    assert all(0 <= p <= 1 and 0 < b < 1 and y in (0, 1) for p, b, y in triples)
    # the driver explains the target, so the nowcast beats the expanding base rate by a wide margin
    brier = sum((p - y) ** 2 for p, _, y in triples) / len(triples)
    base = sum((b - y) ** 2 for _, b, y in triples) / len(triples)
    assert brier < 0.5 * base
    with pytest.raises(ValueError, match="reference month"):
        macro_nowcast(target, driver, (2031, 1), ">", 0.15, np.random.default_rng(8))


def test_macro_nowcast_never_trains_on_the_reference_month_or_later() -> None:
    rng = np.random.default_rng(6)
    keys = _monthly(61)
    driver = {k: (float(x), 3) for k, x in zip(keys, rng.normal(0, 4, 61), strict=True)}
    target = {k: 0.03 * driver[k][0] for k in keys[:-1]}
    ref = keys[30]  # pretend we are mid-history: later months must be ignored
    est, triples = macro_nowcast(target, driver, ref, ">", 0.0, np.random.default_rng(1), min_train=24)
    assert est.details["intercept"] == pytest.approx(0.0, abs=1e-9)
    assert len(triples) == 30 - 24
