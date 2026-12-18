"""Unit tests: weighting, seeded Monte Carlo pooling, ablation, scenarios and walk-forward scoring."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from thesislab.model.combine import (
    BASE_WEIGHTS,
    ablate,
    most_influential,
    scenario_branches,
    simulate,
    skill_adjusted_weights,
)
from thesislab.model.families import AdjustmentResult, EstimatorResult
from thesislab.model.stats import logit
from thesislab.model.walkforward import WalkForwardResult, walk_forward_macro, walk_forward_market

pytestmark = pytest.mark.unit


def est(family: str, p: float, sd: float = 0.3) -> EstimatorResult:
    return EstimatorResult(family=family, logit_mean=logit(p), logit_sd=sd, method="test", rationale="test")


def adj(family: str, lo: float, hi: float) -> AdjustmentResult:
    return AdjustmentResult(
        family=family, log_lr=(lo + hi) / 2, log_lr_lo=lo, log_lr_hi=hi, method="test", rationale="test"
    )


# --------------------------------------------------------------------------- weights
def test_skill_adjusted_weights_normalise_and_penalise() -> None:
    ests = [est("market_model", 0.5), est("prediction_market", 0.5), est("historical_analogues", 0.5)]
    w = skill_adjusted_weights(ests, {})
    assert sum(w.values()) == pytest.approx(1.0)
    assert w["market_model"] == pytest.approx(BASE_WEIGHTS["market_model"] / 2.5)
    bad = skill_adjusted_weights(ests, {"market_model": -0.5})  # multiplier clipped at 0.1
    assert bad["market_model"] == pytest.approx(0.1 / 1.6)
    good = skill_adjusted_weights(ests, {"market_model": 0.9})  # multiplier capped at 2
    assert good["market_model"] == pytest.approx(2.0 / 3.5)
    thin = skill_adjusted_weights(ests, {}, prediction_market_scale=0.5)
    assert thin["prediction_market"] < w["prediction_market"]


def test_skill_adjusted_weights_reject_all_zero() -> None:
    with pytest.raises(ValueError):
        skill_adjusted_weights([est("prediction_market", 0.5)], {}, prediction_market_scale=0.0)


# --------------------------------------------------------------------------- simulation
def test_simulate_is_reproducible_for_a_seed() -> None:
    ests = [est("market_model", 0.3), est("prediction_market", 0.5)]
    w = skill_adjusted_weights(ests, {})
    a = simulate(ests, [], w, level=0.9, n=4000, seed=42)
    b = simulate(ests, [], w, level=0.9, n=4000, seed=42)
    c = simulate(ests, [], w, level=0.9, n=4000, seed=43)
    assert (a.lower, a.median, a.upper) == (b.lower, b.median, b.upper)
    assert np.array_equal(a.samples, b.samples)
    assert not np.array_equal(a.samples, c.samples)
    assert 0 < a.lower < a.median < a.upper < 1
    assert 0.3 < a.median < 0.5  # between the two estimators


def test_simulate_interval_widens_with_level_and_adjustment_shifts() -> None:
    ests = [est("market_model", 0.4)]
    w = {"market_model": 1.0}
    narrow = simulate(ests, [], w, level=0.8, n=8000, seed=1)
    wide = simulate(ests, [], w, level=0.95, n=8000, seed=1)
    assert wide.width > narrow.width
    shifted = simulate(ests, [adj("physical_constraints", 0.4, 0.4)], w, level=0.9, n=8000, seed=1)
    assert shifted.median > narrow.median
    # a fixed log LR of 0.4 moves the median log-odds by exactly 0.4
    assert logit(shifted.median) - logit(narrow.median) == pytest.approx(0.4, abs=0.02)


def test_simulate_linear_pool_and_degenerate_inputs() -> None:
    ests = [est("market_model", 0.05, 0.0), est("prediction_market", 0.95, 0.0)]
    w = {"market_model": 0.5, "prediction_market": 0.5}
    lin = simulate(ests, [], w, level=0.9, n=2000, seed=3, pool="linear")
    log = simulate(ests, [], w, level=0.9, n=2000, seed=3, pool="log")
    assert np.all(np.isfinite(lin.samples)) and np.all(np.isfinite(log.samples))
    assert lin.median == pytest.approx(0.5, abs=0.05) and log.median == pytest.approx(0.5, abs=0.05)
    # zero-dispersion single estimator collapses to a point without NaNs
    point = simulate([est("prior", 0.7, 0.0)], [], {"prior": 1.0}, level=0.9, n=500, seed=1)
    assert point.lower == pytest.approx(0.7) and point.upper == pytest.approx(0.7)
    with pytest.raises(ValueError):
        simulate([], [], {}, level=0.9, n=100, seed=1)


# --------------------------------------------------------------------------- ablation and scenarios
def test_ablation_removes_one_family_at_a_time() -> None:
    ests = [est("market_model", 0.2), est("prediction_market", 0.6)]
    adjs = [adj("funding_liquidity", -0.1, -0.05)]
    w = skill_adjusted_weights(ests, {})
    out = ablate(ests, adjs, w, level=0.9, n=2000, seed=5)
    assert [o.removed for o in out] == ["market_model", "prediction_market", "funding_liquidity"]
    without_market = out[0].posterior
    assert without_market is not None and without_market.median > 0.5
    only = ablate([est("prior", 0.4)], [], {"prior": 1.0}, level=0.9, n=100, seed=5)
    assert only[0].posterior is None and only[0].note


def test_scenario_branches_cover_the_mass_in_order() -> None:
    ests = [est("market_model", 0.5, 1.0), est("prediction_market", 0.5, 0.1)]
    post = simulate(ests, [], skill_adjusted_weights(ests, {}), level=0.9, n=6000, seed=9)
    driver = most_influential(post)
    assert driver == "market_model"
    branches = scenario_branches(post, driver)
    assert [b.label for b in branches] == ["low", "base", "high"]
    assert sum(b.probability for b in branches) == pytest.approx(1.0)
    assert branches[0].median < branches[1].median < branches[2].median
    assert scenario_branches(post, "missing") == []


def test_most_influential_ignores_constant_draws() -> None:
    post = simulate([est("prior", 0.4, 0.0)], [], {"prior": 1.0}, level=0.9, n=100, seed=1)
    assert most_influential(post) is None


# --------------------------------------------------------------------------- walk-forward
def _series(n: int, sigma: float, seed: int) -> tuple[list[datetime], list[float]]:
    rng = np.random.default_rng(seed)
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    prices = list(100 * np.exp(np.cumsum(rng.normal(0, sigma, n))))
    return [t0 + timedelta(hours=i) for i in range(n)], prices


def test_walk_forward_market_scores_out_of_sample() -> None:
    times, prices = _series(400, 0.005, 21)
    wf = walk_forward_market(times, prices, "hourly", 1.0, ">", 12, 12.0, cases=120)
    assert wf.n_cases == 120 and 0 <= wf.positives <= 120
    assert 0 < wf.brier < 0.5 and 0 < wf.baseline_brier < 0.5
    assert wf.skill == pytest.approx(1 - wf.brier / wf.baseline_brier)
    with pytest.raises(ValueError):
        walk_forward_market(times[:70], prices[:70], "hourly", 1.0, ">", 12, 12.0)


def test_walk_forward_market_prices_the_same_event_it_scores() -> None:
    # regression: cases were priced at a strike of S_t / ratio while outcomes test S_t · ratio. With tiny
    # volatility a +20% move never happens, so a correct model forecasts ~0 and scores a Brier of ~0.
    times, prices = _series(400, 0.0005, 5)
    up = walk_forward_market(times, prices, "hourly", 1.2, ">", 12, 12.0, cases=100)
    assert up.positives == 0 and up.brier < 1e-6
    down = walk_forward_market(times, prices, "hourly", 0.8, "<", 12, 12.0, cases=100)
    assert down.positives == 0 and down.brier < 1e-6
    sure = walk_forward_market(times, prices, "hourly", 0.8, ">", 12, 12.0, cases=100)
    assert sure.positives == 100 and sure.brier < 1e-6


def test_walk_forward_market_is_calibrated_on_simulated_gbm() -> None:
    # on a driftless lognormal path the vol-only model should beat or match the base rate for a near-the-money
    # event; with the strike bug it scored far worse than the base rate
    times, prices = _series(3000, 0.01, 17)
    wf = walk_forward_market(times, prices, "hourly", 1.02, ">", 24, 24.0, cases=2000)
    assert wf.brier < 0.25
    assert wf.skill > -0.1


def test_walk_forward_macro_and_zero_baseline() -> None:
    times = [datetime(2015, 1, 1, tzinfo=UTC) + timedelta(days=31 * i) for i in range(120)]
    rng = np.random.default_rng(2)
    changes = list(0.2 + rng.normal(0, 0.15, 120))
    wf = walk_forward_macro(times, changes, ">", 0.25, cases=60)
    assert wf.n_cases == 60 and wf.family == "macro_model"
    with pytest.raises(ValueError):
        walk_forward_macro(times[:20], changes[:20], ">", 0.25)
    perfect_baseline = WalkForwardResult("x", 10, "w", 0.1, 0.3, "b", 0.0, 0.0, 5)
    assert perfect_baseline.skill == 0.0
