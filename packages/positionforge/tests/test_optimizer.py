"""Constrained sizing: caps bind, portfolio limits scale positions down, fixed sizes get a compliant scale."""

from __future__ import annotations

import numpy as np
import pytest
from positionforge.optimizer import Group, Limits, evaluate_units, max_feasible_scale, optimize
from positionforge.payoff import perp_leg
from positionforge.schemas import Side

pytestmark = pytest.mark.unit


def _group(mk, *, mu: float, caps: dict[str, float]) -> tuple[Group, np.ndarray]:
    scen = mk.scenarios(n=4000, seed=21, mu=mu, sigma=0.5, hours=10)
    leg = perp_leg(
        mk.perp(),
        Side.LONG,
        scen,
        ref_spot=100_000.0,
        eval_end=scen.stamps[-1],
        stop_loss_pct=None,
        take_profit_pct=None,
        funding_override=0.0,
        max_slippage_bps=75,
        participation=0.5,
        fixed_slippage_bps=None,
        gross_leverage_for_margin=2.0,
    )
    assert leg is not None
    return Group(key="btc_perp", legs=[(leg, 1.0)], cluster="BTC", caps=caps), scen.weights


def _limits(**kw: float) -> Limits:
    base = {
        "capital": 10_000.0,
        "max_drawdown": 800.0,
        "cvar_confidence": 0.95,
        "max_gross_leverage": 2.0,
        "max_concentration": 1.0,
        "risk_aversion": 3.0,
    }
    base.update(kw)
    return Limits(**base)  # type: ignore[arg-type]


def test_positive_edge_is_sized_inside_its_cap(mk) -> None:
    group, w = _group(mk, mu=25.0, caps={"liquidity": 0.05, "kelly": 5.0})
    sol = optimize([group], w, _limits())
    assert sol.units["btc_perp"] == pytest.approx(0.05, rel=1e-3)  # the liquidity cap binds
    assert sol.evaluation.ce > 0 and not sol.evaluation.violations


def test_no_edge_means_no_size(mk) -> None:
    group, w = _group(mk, mu=-5.0, caps={"liquidity": 1.0})
    sol = optimize([group], w, _limits())
    assert sol.units["btc_perp"] == pytest.approx(0.0, abs=1e-9)


def test_drawdown_limit_scales_the_portfolio_down(mk) -> None:
    group, w = _group(mk, mu=25.0, caps={"liquidity": 1.0})
    sol = optimize([group], w, _limits(max_drawdown=150.0, risk_aversion=0.5))
    assert sol.scale < 1.0 and sol.binding
    assert not sol.evaluation.violations
    assert sol.evaluation.drawdown_p95 <= 150.0 + 1e-6 and sol.evaluation.cvar >= -150.0 - 1e-6


def test_fixed_size_breach_reports_the_largest_compliant_scale(mk) -> None:
    group, w = _group(mk, mu=0.0, caps={"liquidity": 10.0})
    limits = _limits(max_drawdown=100.0)
    ev = evaluate_units([group], {"btc_perp": 0.3}, w, limits)
    assert any("drawdown" in v for v in ev.violations)
    alpha = max_feasible_scale([group], {"btc_perp": 0.3}, w, limits)
    assert 0.0 < alpha < 1.0
    assert not evaluate_units([group], {"btc_perp": 0.3 * alpha}, w, limits).violations
    assert max_feasible_scale([group], {"btc_perp": 0.001}, w, limits) == 1.0


def test_gross_leverage_and_concentration_limits(mk) -> None:
    group, w = _group(mk, mu=25.0, caps={"liquidity": 10.0})
    ev = evaluate_units([group], {"btc_perp": 0.25}, w, _limits(max_gross_leverage=2.0, max_concentration=0.6))
    assert any("concentration in BTC" in v for v in ev.violations)
    assert any("gross exposure" in v for v in ev.violations)
