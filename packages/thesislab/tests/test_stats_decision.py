"""Unit tests: numerical primitives, scoring rules, rounding-aware thresholds and paper sizing."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest
from thesislab.model.decision import (
    Sizing,
    certainty_equivalent_gain,
    crra_inverse,
    crra_utility,
    fee_per_contract,
    kalshi_fee,
    kelly_fraction,
    size_position,
)
from thesislab.model.stats import (
    brier,
    clip_p,
    compare,
    effective_threshold,
    log_loss,
    logit,
    logit_arr,
    mean_scores,
    norm_cdf,
    norm_ppf,
    prob_normal_event,
    quantiles,
    sigmoid,
    sigmoid_arr,
)

pytestmark = pytest.mark.unit


# --------------------------------------------------------------------------- log-odds and normal
@pytest.mark.parametrize("p", [0.001, 0.1, 0.37, 0.5, 0.9, 0.999])
def test_logit_sigmoid_roundtrip(p: float) -> None:
    assert sigmoid(logit(p)) == pytest.approx(p, abs=1e-12)


def test_logit_is_finite_at_certainty_edges() -> None:
    assert math.isfinite(logit(0.0)) and math.isfinite(logit(1.0))
    assert logit(0.0) == pytest.approx(-logit(1.0))
    assert clip_p(-3.0) > 0 and clip_p(4.0) < 1


def test_sigmoid_is_overflow_safe() -> None:
    assert sigmoid(1000.0) == 1.0 and sigmoid(-1000.0) == 0.0
    arr = sigmoid_arr(np.array([-1e6, 0.0, 1e6]))
    assert np.all(np.isfinite(arr)) and arr[1] == pytest.approx(0.5)
    back = logit_arr(np.array([0.0, 0.5, 1.0]))
    assert np.all(np.isfinite(back)) and back[1] == pytest.approx(0.0)


def test_normal_cdf_ppf_inverse() -> None:
    for q in (0.025, 0.5, 0.9):
        assert norm_cdf(norm_ppf(q)) == pytest.approx(q, abs=1e-9)
    assert math.isfinite(norm_ppf(0.0)) and math.isfinite(norm_ppf(1.0))


# --------------------------------------------------------------------------- scoring rules
def test_brier_and_log_loss_known_values() -> None:
    assert brier(0.7, 1) == pytest.approx(0.09)
    assert brier(0.7, 0) == pytest.approx(0.49)
    assert log_loss(0.5, 1) == pytest.approx(math.log(2))
    # a certain wrong forecast is capped at -ln(1e-4) rather than infinite
    assert log_loss(0.0, 1) == pytest.approx(-math.log(1e-4))
    assert log_loss(1.0, 0) == pytest.approx(-math.log(1e-4))


@pytest.mark.parametrize("bad", [(0.5, 2), (1.2, 1), (-0.1, 0)])
def test_scoring_rules_reject_invalid_inputs(bad: tuple[float, int]) -> None:
    p, y = bad
    with pytest.raises(ValueError):
        brier(p, y)
    with pytest.raises(ValueError):
        log_loss(p, y)


def test_mean_scores_requires_aligned_nonempty_lists() -> None:
    b, ll = mean_scores([0.8, 0.2], [1, 0])
    assert b == pytest.approx(0.04) and ll == pytest.approx(-math.log(0.8))
    with pytest.raises(ValueError):
        mean_scores([], [])
    with pytest.raises(ValueError):
        mean_scores([0.5], [1, 0])


# --------------------------------------------------------------------------- comparators and thresholds
def test_compare_all_comparators() -> None:
    assert compare(2, ">", 1) and not compare(1, ">", 1)
    assert compare(1, ">=", 1) and compare(1, "<=", 1)
    assert compare(0, "<", 1) and not compare(1, "<", 1)
    with pytest.raises(ValueError):
        compare(1, "==", 1)


def test_effective_threshold_matches_rounded_reporting() -> None:
    # Kalshi CPI "above -0.1%" settles on the BLS figure rounded to one decimal
    assert effective_threshold(-0.1, ">", 1) == pytest.approx(-0.05)
    assert effective_threshold(-0.1, ">=", 1) == pytest.approx(-0.15)
    assert effective_threshold(0.3, "<", 1) == pytest.approx(0.25)
    assert effective_threshold(0.3, "<=", 1) == pytest.approx(0.35)
    assert effective_threshold(44499.99, ">", None) == 44499.99


@pytest.mark.parametrize("comparator", [">", ">=", "<", "<="])
def test_effective_threshold_is_equivalent_on_a_dense_grid(comparator: str) -> None:
    k, d = 0.2, 1
    eff = effective_threshold(k, comparator, d)
    for i in range(-400, 401):
        x = k + i * 0.001 + 0.0002  # stay off exact rounding ties
        rounded_says = compare(round(x, d), comparator, k)
        unrounded_says = x >= eff if comparator in (">", ">=") else x <= eff
        assert rounded_says == unrounded_says, (x, comparator)


def test_prob_normal_event() -> None:
    assert prob_normal_event(0.0, 1.0, ">", 0.0) == pytest.approx(0.5)
    assert prob_normal_event(1.0, 1.0, ">", 0.0) == pytest.approx(norm_cdf(1.0))
    assert prob_normal_event(1.0, 1.0, "<", 0.0) == pytest.approx(1 - norm_cdf(1.0))
    # zero dispersion degenerates to the indicator
    assert prob_normal_event(1.0, 0.0, ">", 0.0) == 1.0
    assert prob_normal_event(-1.0, 0.0, ">", 0.0) == 0.0


def test_quantiles_central_interval() -> None:
    samples = np.linspace(0, 1, 10001)
    lo, med, hi = quantiles(samples, 0.9)
    assert (lo, med, hi) == pytest.approx((0.05, 0.5, 0.95), abs=1e-9)


# --------------------------------------------------------------------------- fees and Kelly
def test_kalshi_fee_rounds_up_to_the_cent() -> None:
    assert kalshi_fee(0.5) == pytest.approx(0.02)  # 0.0175 -> 0.02
    assert kalshi_fee(0.5, 100) == pytest.approx(1.75)
    assert kalshi_fee(0.47, 10) == pytest.approx(0.18)  # 0.17451 -> 0.18
    assert kalshi_fee(0.99, 1) == pytest.approx(0.01)
    assert kalshi_fee(0.5, 0) == 0.0
    with pytest.raises(ValueError):
        kalshi_fee(1.2)


def test_fee_per_contract_models() -> None:
    assert fee_per_contract("kalshi", 0.5) == pytest.approx(0.0175)
    assert fee_per_contract("flat", 0.5, flat=0.01) == 0.01
    assert fee_per_contract("none", 0.5) == 0.0


def test_kelly_fraction() -> None:
    assert kelly_fraction(0.6, 0.5) == pytest.approx(0.2)
    assert kelly_fraction(0.4, 0.5) == 0.0
    assert kelly_fraction(0.9, 0.0) == 0.0 and kelly_fraction(0.9, 1.0) == 0.0


def test_crra_utility_and_inverse() -> None:
    assert crra_utility(math.e, 1.0) == pytest.approx(1.0)
    assert crra_utility(0.0, 2.0) == -math.inf
    for gamma in (0.5, 1.0, 2.0, 4.0):
        assert crra_inverse(crra_utility(3.25, gamma), gamma) == pytest.approx(3.25, rel=1e-9)


def test_certainty_equivalent_is_below_expected_value_for_risk_averse_buyers() -> None:
    ev = certainty_equivalent_gain(0.6, 0.5, 100, 10_000, 0.0)
    assert ev == pytest.approx(0.6 * 100 * 0.5 - 0.4 * 100 * 0.5)
    ce = certainty_equivalent_gain(0.6, 0.5, 100, 10_000, 3.0)
    assert 0 < ce < ev
    assert certainty_equivalent_gain(0.6, 0.5, 0, 10_000, 3.0) == 0.0
    # a bet that can wipe out wealth has -inf certainty equivalent under CRRA
    assert certainty_equivalent_gain(0.6, 0.5, 100, 50, 2.0) == -math.inf


def _ce_reference(p: float, cost: float, contracts: int, wealth: float, gamma: float) -> float:
    """50-digit decimal evaluation of u⁻¹(E u(W + bet)) − W, the textbook definition."""
    from decimal import Decimal, getcontext

    getcontext().prec = 60
    w, c, n, q, g = (Decimal(str(v)) for v in (wealth, cost, contracts, p, gamma))
    win, lose = w + n * (1 - c), w - n * c
    k = 1 - g
    eu = q * win**k + (1 - q) * lose**k
    return float(eu ** (1 / k) - w)


@pytest.mark.parametrize("gamma", [0.5, 2.0, 4.0, 10.0, 20.0])
def test_certainty_equivalent_is_precise_for_large_wealth_and_risk_aversion(gamma: float) -> None:
    # regression: evaluating u^-1(E u) on absolute wealth lost every significant digit at gamma = 20
    got = certainty_equivalent_gain(0.62, 0.47, 400, 10_000.0, gamma)
    want = _ce_reference(0.62, 0.47, 400, 10_000.0, gamma)
    assert got == pytest.approx(want, rel=1e-9, abs=1e-9)


def test_certainty_equivalent_is_homogeneous_in_wealth() -> None:
    small = certainty_equivalent_gain(0.6, 0.5, 2, 100.0, 3.0)
    large = certainty_equivalent_gain(0.6, 0.5, 200, 10_000.0, 3.0)
    assert large == pytest.approx(100 * small, rel=1e-12)


# --------------------------------------------------------------------------- position sizing
def _size(**overrides: Any) -> Sizing:
    kwargs: dict[str, Any] = {
        "capital": 10_000.0,
        "kelly_multiplier": 0.25,
        "max_position_fraction": 0.05,
        "max_loss": None,
        "max_contracts": None,
        "depth": None,
    }
    kwargs.update(overrides)
    return size_position(0.6, 0.5, **kwargs)


def test_size_position_fractional_kelly_binds() -> None:
    s = _size()
    assert s.kelly_full == pytest.approx(0.2)
    assert s.kelly_applied == pytest.approx(0.05)
    assert s.binding == ["fractional_kelly"]
    assert s.contracts == 1000 and s.stake == pytest.approx(500.0)


def test_size_position_each_limit_can_bind() -> None:
    assert _size(max_position_fraction=0.01).binding == ["max_position_fraction"]
    s = _size(max_loss=100.0)
    assert "max_loss" in s.binding and s.contracts == 200
    s = _size(max_contracts=50)
    assert "max_contracts" in s.binding and s.contracts == 50
    s = _size(depth=12.7)
    assert "displayed_depth" in s.binding and s.contracts == 12
    assert s.stake == pytest.approx(6.0)


def test_size_position_without_edge_is_zero() -> None:
    s = size_position(
        0.45,
        0.5,
        capital=10_000,
        kelly_multiplier=0.25,
        max_position_fraction=0.05,
        max_loss=None,
        max_contracts=None,
        depth=None,
    )
    assert s.contracts == 0 and s.stake == 0.0
