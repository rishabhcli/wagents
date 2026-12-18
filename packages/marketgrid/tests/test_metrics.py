"""Deterministic market math: spreads, books, funding, volatility, event pricing, consensus."""

from __future__ import annotations

import math
from typing import ClassVar

import pytest
from marketgrid import metrics as m

pytestmark = pytest.mark.unit


class TestQuotes:
    def test_mid_and_spread(self) -> None:
        assert m.mid_price(99.0, 101.0) == 100.0
        assert m.spread_bps(99.0, 101.0) == pytest.approx(200.0)

    @pytest.mark.parametrize(("bid", "ask"), [(None, 101.0), (99.0, None), (0.0, 1.0), (float("nan"), 1.0)])
    def test_missing_or_zero_sides_have_no_mid(self, bid: float | None, ask: float | None) -> None:
        assert m.mid_price(bid, ask) is None
        assert m.spread_bps(bid, ask) is None

    def test_crossed_book_has_no_spread(self) -> None:
        assert m.is_crossed(101.0, 100.0)
        assert not m.is_crossed(100.0, 101.0)
        assert m.spread_bps(101.0, 100.0) is None

    def test_premium(self) -> None:
        assert m.premium_bps(101.0, 100.0) == pytest.approx(100.0)
        assert m.premium_bps(99.0, 100.0) == pytest.approx(-100.0)
        assert m.premium_bps(1.0, 0.0) is None
        assert m.premium_bps(None, 100.0) is None


class TestBooks:
    asks: ClassVar[list[tuple[float, float]]] = [(100.0, 1.0), (101.0, 2.0), (103.0, 10.0)]

    def test_walk_fills_across_levels(self) -> None:
        walk = m.walk_book(self.asks, 302.0)
        assert walk.fully_filled
        assert walk.levels_used == 2
        assert walk.filled_quantity == pytest.approx(1.0 + 202.0 / 101.0)
        assert walk.vwap == pytest.approx(302.0 / (1.0 + 2.0))

    def test_walk_reports_partial_fill(self) -> None:
        walk = m.walk_book([(100.0, 1.0)], 1000.0)
        assert not walk.fully_filled
        assert walk.filled_notional == pytest.approx(100.0)

    def test_walk_skips_invalid_levels(self) -> None:
        walk = m.walk_book([(0.0, 5.0), (100.0, -1.0), (100.0, 2.0)], 100.0)
        assert walk.fully_filled and walk.levels_used == 1

    def test_slippage_sign(self) -> None:
        assert m.slippage_bps(101.0, 100.0, "buy") == pytest.approx(100.0)
        assert m.slippage_bps(99.0, 100.0, "sell") == pytest.approx(100.0)
        assert m.slippage_bps(None, 100.0, "buy") is None

    def test_depth_within_band(self) -> None:
        assert m.depth_within_bps(self.asks, 100.0, 100.0, "ask") == pytest.approx(100.0 + 202.0)
        bids = [(99.5, 1.0), (98.0, 1.0)]
        assert m.depth_within_bps(bids, 100.0, 100.0, "bid") == pytest.approx(99.5)


class TestFunding:
    def test_apr_and_8h_normalisation(self) -> None:
        assert m.funding_apr(0.0001, 8.0) == pytest.approx(0.0001 * 1095)
        assert m.funding_apr(0.0001, 1.0) == pytest.approx(0.876)
        assert m.funding_per_8h(0.0001, 1.0) == pytest.approx(0.0008)
        assert m.funding_apr(None, 8.0) is None
        assert m.funding_apr(0.0001, 0.0) is None

    def test_interval_inferred_from_daily_rate(self) -> None:
        assert m.interval_from_daily(0.0001, 0.0024) == 1.0
        assert m.interval_from_daily(0.0001, 0.0003) == 8.0
        assert m.interval_from_daily(0.0001, 0.00025) is None  # 9.6 h is not a standard interval
        assert m.interval_from_daily(0.0, 0.0) is None


class TestVolatility:
    def test_constant_growth_has_zero_vol(self) -> None:
        closes = [100.0 * 1.01**i for i in range(10)]
        vol = m.realized_vol(closes, 8760)
        assert vol == pytest.approx(0.0, abs=1e-12)

    def test_known_alternating_series(self) -> None:
        closes = [100.0, 110.0, 100.0, 110.0, 100.0]
        rets = m.log_returns(closes)
        assert len(rets) == 4
        expected = math.sqrt(sum((r - sum(rets) / 4) ** 2 for r in rets) / 3) * math.sqrt(8760)
        assert m.realized_vol(closes, 8760) == pytest.approx(expected)

    def test_too_few_points(self) -> None:
        assert m.realized_vol([100.0, 101.0], 8760) is None
        assert m.log_returns([100.0, 0.0, 100.0]) == []

    def test_horizon_sigma(self) -> None:
        assert m.horizon_sigma(0.5, m.SECONDS_PER_YEAR) == pytest.approx(0.5)
        assert m.horizon_sigma(0.5, 0) is None


class TestEventContracts:
    @pytest.mark.parametrize(
        ("price", "fee"),
        [(0.50, 0.0175), (0.10, 0.0063), (0.99, 0.0007), (0.0, 0.0), (1.0, 0.0)],
    )
    def test_kalshi_fee_schedule(self, price: float, fee: float) -> None:
        assert m.kalshi_taker_fee(price) == pytest.approx(fee)

    def test_implied_mid_prefers_two_sided_quote(self) -> None:
        assert m.implied_mid(0.40, 0.44, 0.10) == pytest.approx(0.42)
        assert m.implied_mid(None, 0.44, 0.41) == pytest.approx(0.41)
        assert m.implied_mid(0.0, 0.44, None) is None
        assert m.implied_mid(None, None, 1.5) is None

    def test_breakevens(self) -> None:
        assert m.breakeven_buy_yes(0.42, 0.02) == pytest.approx(0.44)
        assert m.breakeven_sell_yes(0.40, 0.02) == pytest.approx(0.38)
        assert m.breakeven_buy_yes(1.0, 0.02) is None

    def test_multi_outcome_normalisation(self) -> None:
        probs, overround = m.normalize_outcomes([0.55, 0.50])
        assert sum(probs) == pytest.approx(1.0)
        assert overround == pytest.approx(0.05)
        assert m.normalize_outcomes([0.0, 0.0]) == ([0.0, 0.0], -1.0)

    def test_lognormal_reference(self) -> None:
        assert m.lognormal_prob_above(100.0, 100.0, 0.5, 86400) == pytest.approx(0.5, abs=0.01)
        assert m.lognormal_prob_above(110.0, 100.0, 0.5, 86400) > 0.9
        assert m.lognormal_prob_above(100.0, 100.0, 0.5, 0) == 0.0
        assert m.lognormal_prob_above(100.0, 100.0, 0.0, 86400) is None

    def test_monotonicity(self) -> None:
        assert m.monotonic_violations([(100, 0.6), (110, 0.4), (120, 0.2)]) == []
        assert m.monotonic_violations([(100, 0.6), (110, 0.7)]) == [(100, 110)]


class TestConsensus:
    def test_median_mad_and_dispersion(self) -> None:
        c = m.robust_consensus([100.0, 101.0, 99.0, 150.0])
        assert c.value == pytest.approx(100.5)
        assert c.n == 4
        assert c.dispersion_bps == pytest.approx((150 - 99) / 100.5 * 10_000)
        z = m.robust_z(150.0, c)
        assert z is not None and z > 3

    def test_ignores_non_finite_and_empty(self) -> None:
        assert m.robust_consensus([]).value is None
        assert m.robust_consensus([float("nan"), 5.0]).value == 5.0

    def test_zero_mad_gives_no_z(self) -> None:
        c = m.robust_consensus([100.0, 100.0, 100.0])
        assert m.robust_z(101.0, c) is None
