"""Scenario engine (GBM paths, drift calibration, entropy pooling) and risk metrics."""

from __future__ import annotations

import itertools
import math
from datetime import timedelta

import numpy as np
import pytest
from positionforge.risk import (
    certainty_equivalent,
    cvar,
    kelly_binary,
    kelly_linear,
    path_max_drawdown,
    stats,
    wquantile,
)
from positionforge.scenarios import (
    PriceCondition,
    ViewConstraint,
    apply_views,
    build_grid,
    calibrate_drift,
    digital_probability,
    entropy_pool,
    norm_cdf,
    norm_ppf,
)

pytestmark = pytest.mark.unit


def test_normal_cdf_and_inverse() -> None:
    assert float(norm_cdf(0.0)) == pytest.approx(0.5, abs=1e-7)
    assert float(norm_cdf(1.959964)) == pytest.approx(0.975, abs=1e-6)
    assert norm_ppf(0.975) == pytest.approx(1.959964, abs=1e-5)
    for p in (0.01, 0.2, 0.5, 0.8, 0.999):
        assert float(norm_cdf(norm_ppf(p))) == pytest.approx(p, abs=1e-6)


def test_digital_probability_driftless_lognormal() -> None:
    # P(S_T > S_0) under a driftless log-normal is N(-sigma sqrt(T) / 2)
    p = float(digital_probability(100.0, 100.0, 0.5, 1.0, "above"))
    assert p == pytest.approx(float(norm_cdf(-0.25)), abs=1e-6)
    below = float(digital_probability(100.0, 100.0, 0.5, 1.0, "below"))
    assert p + below == pytest.approx(1.0)
    expired = digital_probability(np.array([99.0, 101.0]), 100.0, 0.5, 0.0, "above")
    assert expired.tolist() == [0.0, 1.0]


def test_build_grid_keeps_exact_settlement_instants(mk) -> None:
    end = mk.as_of + timedelta(hours=10)
    settle = mk.as_of + timedelta(hours=3, minutes=7)
    grid = build_grid(mk.as_of, end, [settle, end])
    assert grid[0] == mk.as_of and grid[-1] == end and settle in grid
    assert all(b > a for a, b in itertools.pairwise(grid))


def test_simulation_is_deterministic_by_seed(mk) -> None:
    a = mk.scenarios(seed=11, n=500)
    b = mk.scenarios(seed=11, n=500)
    c = mk.scenarios(seed=12, n=500)
    assert np.array_equal(a.prices["BTC"], b.prices["BTC"])
    assert not np.array_equal(a.prices["BTC"], c.prices["BTC"])
    assert a.prices["BTC"][:, 0] == pytest.approx(100_000.0)


def test_drift_calibration_reproduces_an_anchor_probability(mk) -> None:
    hours = 10.0
    years = hours / 8760
    mu = calibrate_drift(100_000.0, 0.5, [(101_000.0, 0.4, years)], None, years)
    scen = mk.scenarios(mu=mu, sigma=0.5, hours=hours, n=40_000, seed=3)
    terminal = scen.prices["BTC"][:, scen.eval_index]
    assert float(np.mean(terminal >= 101_000.0)) == pytest.approx(0.4, abs=0.01)
    assert calibrate_drift(100_000.0, 0.5, [], 0.02, years) == pytest.approx(math.log1p(0.02) / years)


def test_entropy_pooling_hits_view_targets(mk) -> None:
    scen = mk.scenarios(n=8000, seed=5)
    cond = PriceCondition(
        underlying="BTC", when=scen.stamps[-1], comparator="above", strike=100_500.0, upper=None, source_key="binance"
    )
    prior_p = float(scen.indicator(cond) @ scen.prior)
    views = [
        ViewConstraint(label="P(above 100.5k) [BTC]", target=prior_p + 0.15, condition=cond),
        ViewConstraint(label="E[return] [BTC]", target=0.004, mean_return_of="BTC"),
    ]
    out = apply_views(scen, views)
    assert out.converged
    assert float(out.indicator(cond) @ out.weights) == pytest.approx(prior_p + 0.15, abs=1e-6)
    s = out.prices["BTC"]
    assert float((s[:, out.eval_index] / s[:, 0] - 1) @ out.weights) == pytest.approx(0.004, abs=1e-6)
    assert out.weights.sum() == pytest.approx(1.0)
    assert 0 < out.effective_sample_size() < out.n
    assert [r[0] for r in out.residuals] == [v.label for v in views]


def test_entropy_pooling_reports_an_infeasible_view() -> None:
    features = np.array([[0.0], [0.0], [1.0], [1.0]])
    prior = np.full(4, 0.25)
    q, _converged, clamped = entropy_pool(prior, features, np.array([1.0]))
    assert not np.allclose(clamped, [1.0])  # certainty cannot be reached by reweighting: clamped inside the support
    assert q.sum() == pytest.approx(1.0)
    q2, ok, _ = entropy_pool(prior, features, np.array([0.7]))
    assert ok and float(q2 @ features[:, 0]) == pytest.approx(0.7, abs=1e-8)


def test_weighted_quantile_cvar_and_stats() -> None:
    x = np.arange(1.0, 101.0)
    w = np.full(100, 0.01)
    assert wquantile(x, w, 0.05) == 5.0
    assert wquantile(x, w, 0.5) == 50.0
    y = np.array([-100.0, -50.0] + [0.0] * 18)
    wy = np.full(20, 0.05)
    assert cvar(y, wy, 0.95) == pytest.approx(-100.0)
    assert cvar(y, wy, 0.90) == pytest.approx(-75.0)
    s = stats(y, wy, 0.95)
    assert s.probability_of_loss == pytest.approx(0.1)
    assert s.worst_case == -100.0 and s.expected == pytest.approx(-7.5)


def test_path_max_drawdown_starts_from_zero() -> None:
    paths = np.array([[1.0, 3.0, 2.0, 5.0, 1.0], [-2.0, -1.0, 0.0, 0.0, 0.0]])
    assert path_max_drawdown(paths).tolist() == [4.0, 2.0]


def test_certainty_equivalent_closed_forms() -> None:
    capital, gamma, a = 10_000.0, 3.0, 500.0
    x = np.array([a, -a])
    w = np.array([0.5, 0.5])
    expected = -(capital / gamma) * math.log(math.cosh(gamma * a / capital))
    assert certainty_equivalent(x, w, capital, gamma) == pytest.approx(expected)
    assert certainty_equivalent(np.array([42.0, 42.0]), w, capital, gamma) == pytest.approx(42.0)


def test_kelly_fractions() -> None:
    assert kelly_binary(0.6, 0.5) == pytest.approx(0.2)  # (p - c) / (1 - c)
    assert kelly_binary(0.4, 0.5) == 0.0
    assert kelly_binary(0.9, 1.0) == 0.0
    r = np.array([0.02, -0.01, 0.02, -0.01])
    w = np.full(4, 0.25)
    mean, var = 0.005, float(np.mean((r - 0.005) ** 2))
    assert kelly_linear(r * 100.0, w, 100.0) == pytest.approx(mean / var)
    assert kelly_linear(np.zeros(4), w, 1.0) == 0.0
