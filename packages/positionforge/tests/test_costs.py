"""Trading-cost arithmetic: book walks, liquidity caps, venue fee formulas, funding, rounding."""

from __future__ import annotations

import pytest
from positionforge.costs import fee, funding_cost, liquidity_cap, mid_price, round_down, round_to_tick, walk_book
from positionforge.schemas import BookLevel, FeeModel

pytestmark = pytest.mark.unit


def lv(rows: list[tuple[float, float]]) -> list[BookLevel]:
    return [BookLevel(price=p, size=s) for p, s in rows]


ASKS = lv([(100.0, 1.0), (101.0, 1.0), (102.0, 1.0)])
BIDS = lv([(99.0, 1.0), (98.0, 1.0)])


def test_mid_price() -> None:
    assert mid_price(BIDS, ASKS) == pytest.approx(99.5)
    assert mid_price([], ASKS) is None


def test_walk_book_buy_spreads_across_levels() -> None:
    w = walk_book(ASKS, 1.5, buy=True, mid=99.5)
    assert w.filled == pytest.approx(1.5)
    assert w.avg_price == pytest.approx((100.0 + 0.5 * 101.0) / 1.5)
    assert w.worst_price == 101.0 and w.levels_used == 2 and not w.depth_exhausted
    assert w.spread_cost == pytest.approx(0.5 * 1.5)  # (touch - mid) x size
    assert w.slippage_cost == pytest.approx((w.avg_price - 100.0) * 1.5)


def test_walk_book_sell_and_limit_and_exhaustion() -> None:
    w = walk_book(BIDS, 1.5, buy=False, mid=99.5)
    assert w.avg_price == pytest.approx((99.0 + 0.5 * 98.0) / 1.5)
    assert w.spread_cost == pytest.approx(0.75) and w.slippage_cost == pytest.approx(0.5)
    limited = walk_book(ASKS, 2.5, buy=True, mid=99.5, limit_price=100.5)
    assert limited.filled == pytest.approx(1.0) and limited.avg_price == pytest.approx(100.0)
    assert limited.depth_exhausted
    exhausted = walk_book(ASKS, 5.0, buy=True, mid=99.5)
    assert exhausted.filled == pytest.approx(3.0) and exhausted.depth_exhausted
    assert walk_book([], 1.0, buy=True, mid=None).filled == 0.0


def test_liquidity_cap_band_tick_floor_and_limit() -> None:
    asks = lv([(100.0, 1.0), (100.5, 2.0), (101.0, 4.0)])
    cap, band = liquidity_cap(asks, buy=True, max_slippage_bps=60, participation=0.5)
    assert band == pytest.approx(100.6) and cap == pytest.approx(1.5)
    cap_tick, band_tick = liquidity_cap(asks, buy=True, max_slippage_bps=10, participation=0.5, tick=1.0)
    assert band_tick == pytest.approx(101.0) and cap_tick == pytest.approx(3.5)  # never narrower than a tick
    cap_lim, band_lim = liquidity_cap(asks, buy=True, max_slippage_bps=60, participation=0.5, limit_price=100.2)
    assert band_lim == pytest.approx(100.2) and cap_lim == pytest.approx(0.5)  # the order's own limit binds
    bids = lv([(99.0, 1.0), (98.9, 1.0), (98.0, 5.0)])
    cap_sell, band_sell = liquidity_cap(bids, buy=False, max_slippage_bps=20, participation=1.0)
    assert band_sell == pytest.approx(99.0 - 0.198) and cap_sell == pytest.approx(2.0)
    assert liquidity_cap([], buy=True, max_slippage_bps=50, participation=1.0) == (0.0, None)


def test_fee_formulas() -> None:
    bps = FeeModel(kind="bps_of_notional", taker_bps=5.0, source="observed", note="")
    assert fee(bps, price=100.0, size=2.0) == pytest.approx(0.1)
    kalshi = FeeModel(kind="kalshi_quadratic", rate=0.07, source="observed", note="")
    # ceil_to_cent(0.07 x C x P x (1 - P))
    assert fee(kalshi, price=0.5, size=100) == pytest.approx(1.75)
    assert fee(kalshi, price=0.47, size=136) == pytest.approx(2.38)  # 2.371432 rounds up to the next cent
    assert fee(kalshi, price=0.99, size=1) == pytest.approx(0.01)
    poly = FeeModel(kind="polymarket_schedule", rate=0.01, exponent=1.0, source="observed", note="")
    assert fee(poly, price=0.6, size=100) == pytest.approx(0.24)  # C x rate x (p(1-p))^exponent
    none = FeeModel(kind="none", source="default_assumption", note="")
    assert fee(none, price=0.5, size=100) == 0.0
    assert fee(bps, price=100.0, size=0.0) == 0.0


def test_funding_cost_sign_and_pro_rata() -> None:
    long_cost = funding_cost(rate_per_interval=0.0001, interval_hours=8, notional=10_000, hours_held=16, long=True)
    assert long_cost == pytest.approx(2.0)  # longs pay a positive rate
    assert funding_cost(rate_per_interval=0.0001, interval_hours=8, notional=10_000, hours_held=16, long=False) == (
        pytest.approx(-2.0)
    )
    assert funding_cost(rate_per_interval=None, interval_hours=8, notional=1, hours_held=1, long=True) == 0.0


def test_rounding_helpers() -> None:
    assert round_down(0.123456, 0.0001) == pytest.approx(0.1234)
    assert round_down(7.9, 1.0) == 7.0
    assert round_down(0.3, None) == 0.3
    assert round_to_tick(100.123, 0.01, up=True) == pytest.approx(100.13)
    assert round_to_tick(100.123, 0.01, up=False) == pytest.approx(100.12)
    assert round_to_tick(44_365.3951, 0.001, up=True) == pytest.approx(44_365.396)
