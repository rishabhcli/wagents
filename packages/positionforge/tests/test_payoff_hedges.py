"""Per-unit leg payoffs and hedge validity verdicts."""

from __future__ import annotations

from datetime import timedelta

import numpy as np
import pytest
from positionforge.hedges import assess, compare_terms
from positionforge.payoff import UNREALISABLE_EVENT_NOTE, binary_leg, perp_leg, price_condition, source_key
from positionforge.schemas import HedgeSpec, HedgeVerdict, Side, Venue

pytestmark = pytest.mark.unit


def _perp(mk, scen, side=Side.LONG, **kw):
    snap = mk.perp(**{k: v for k, v in kw.items() if k in {"funding", "fee_bps", "half_spread"}})
    return perp_leg(
        snap,
        side,
        scen,
        ref_spot=100_000.0,
        eval_end=scen.stamps[-1],
        stop_loss_pct=kw.get("stop"),
        take_profit_pct=None,
        funding_override=kw.get("funding_override"),
        max_slippage_bps=75,
        participation=0.5,
        fixed_slippage_bps=None,
        gross_leverage_for_margin=2.0,
    )


def _binary(mk, scen, side, terms, iid="btc_binary", venue=Venue.KALSHI, prob=0.5, yes_bid=0.47, yes_ask=0.48):
    snap = mk.binary(iid, venue=venue, terms=terms, yes_bid=yes_bid, yes_ask=yes_ask)
    return snap, binary_leg(
        snap,
        side,
        scen,
        eval_end=scen.stamps[-1],
        event_key=iid,
        event_probability=prob,
        max_slippage_bps=150,
        participation=0.5,
    )


def test_source_keys_and_price_condition(mk) -> None:
    t = mk.terms(index="CF Benchmarks Bitcoin Real-Time Index (BRTI)")
    assert source_key(t) == "cf_brti"
    assert source_key(mk.terms(index="Binance BTC/USDT 1m candle close")) == "binance"
    cond = price_condition(t)
    assert cond is not None and cond.strike == 100_000.0 and cond.comparator == "above"
    assert price_condition(t.model_copy(update={"settlement_time": None})) is None


def test_perp_leg_costs_stops_and_funding(mk) -> None:
    scen = mk.scenarios(n=3000)
    leg = _perp(mk, scen)
    assert leg is not None and leg.entry_price >= leg.touch > leg.mid
    w = scen.weights
    # zero drift: expected P&L per unit is the round-trip cost (negative)
    assert float(np.dot(leg.pnl, w)) < 0
    stopped = _perp(mk, scen, stop=0.01)
    assert stopped is not None
    assert sum(stopped.exit_reason_counts.values()) == pytest.approx(1.0)
    assert stopped.exit_reason_counts["stop_loss"] > 0
    assert float(np.dot(stopped.pnl < -0.05 * leg.entry_price, w)) == 0.0  # stops cap losses on this grid
    paid = _perp(mk, scen, funding_override=0.0001)
    assert paid is not None
    hours = (scen.stamps[-1] - scen.stamps[0]).total_seconds() / 3600
    no_stop_cost = float(np.dot(leg.pnl - paid.pnl, w))
    assert no_stop_cost == pytest.approx(0.0001 * leg.entry_price * hours / 1.0, rel=1e-6)  # longs pay
    short = _perp(mk, scen, side=Side.SHORT, funding_override=0.0001)
    assert short is not None and short.funding_per_unit_expected < 0  # shorts receive


def test_binary_leg_held_to_settlement_and_unrealisable_event(mk) -> None:
    settle = mk.as_of + timedelta(hours=6)
    scen = mk.scenarios(n=3000, extra=[settle])
    terms = mk.terms(when=settle)
    _, yes = _binary(mk, scen, Side.YES, terms)
    assert yes is not None and yes.holds_to_settlement
    win = 1.0 - yes.entry_price - yes.entry_fee_per_unit
    lose = -yes.entry_price - yes.entry_fee_per_unit
    assert set(np.round(np.unique(yes.pnl), 9)) <= {round(win, 9), round(lose, 9)}
    p_yes = float(scen.indicator(price_condition(terms)) @ scen.weights)
    assert float(np.dot(yes.pnl, scen.weights)) == pytest.approx(p_yes - yes.entry_price - yes.entry_fee_per_unit)
    # an independent event that settles after the time stop: edge not counted, exit at today's mid
    late = mk.terms(when=mk.as_of + timedelta(days=30)).model_copy(update={"comparator": "event", "strike": None})
    _, event = _binary(mk, scen, Side.YES, late, iid="late_event", prob=0.9)
    assert event is not None and not event.holds_to_settlement
    assert UNREALISABLE_EVENT_NOTE in event.notes
    assert float(np.max(event.pnl)) < 0  # the 0.9 view does not create a riskless profit


def test_compare_terms_flags_each_difference(mk) -> None:
    a = mk.terms()
    b = mk.terms(strike=99_000.0, index="Binance BTC/USDT", window=None, when=a.settlement_time + timedelta(hours=19))  # type: ignore[operator]
    rows = {r.attribute: r.match for r in compare_terms(a, b)}
    assert rows["underlying"] is True and rows["comparator"] is True
    assert rows["strike"] is False and rows["settlement index/source"] is False
    assert rows["settlement instant"] is False and rows["averaging window (s)"] is None


def _offset(mk, hedge_terms, *, mirror=False, primary_side=Side.YES, hedge_side=Side.NO):
    settle = mk.as_of + timedelta(hours=6)
    scen = mk.scenarios(n=2000, extra=[settle])
    p_snap, p_leg = _binary(mk, scen, primary_side, mk.terms(when=settle), iid="kalshi_leg")
    h_snap, h_leg = _binary(mk, scen, hedge_side, hedge_terms, iid="other_leg", venue=Venue.POLYMARKET)
    spec = HedgeSpec(primary="kalshi_leg", hedge="other_leg", relation="offset_same_event")
    return assess(spec, p_snap, h_snap, p_leg, h_leg, scen.weights, primary_exit=scen.stamps[-1], mirror_link=mirror)


def test_offset_same_event_valid_invalid_ambiguous(mk) -> None:
    settle = mk.as_of + timedelta(hours=6)
    same = _offset(mk, mk.terms(when=settle))
    assert same.verdict is HedgeVerdict.VALID and same.accepted and same.ratio == pytest.approx(1.0)
    mismatch = _offset(mk, mk.terms(when=settle + timedelta(hours=19), index="Binance BTC/USDT", strike=99_000.0))
    assert mismatch.verdict is HedgeVerdict.INVALID and not mismatch.accepted
    text = " ".join(mismatch.reasons)
    assert "strike differs" in text and "settlement instant differs" in text and "not netted" in text
    unknown = _offset(mk, mk.terms(when=settle).model_copy(update={"settlement_time": None}))
    assert unknown.verdict is HedgeVerdict.AMBIGUOUS and not unknown.accepted
    same_side = _offset(mk, mk.terms(when=settle), hedge_side=Side.YES)
    assert same_side.verdict is HedgeVerdict.INVALID
    linked = _offset(mk, mk.terms(when=settle).model_copy(update={"settlement_time": None}), mirror=True)
    assert linked.verdict is HedgeVerdict.VALID


def _protective(mk, hedge_side, hedge_terms, *, primary_exit_hours=10.0, underlying_ok=True):
    settle = hedge_terms.settlement_time
    scen = mk.scenarios(n=3000, extra=[settle], hours=max(primary_exit_hours, 1.0))
    perp = mk.perp()
    leg = perp_leg(
        perp,
        Side.LONG,
        scen,
        ref_spot=100_000.0,
        eval_end=scen.stamps[-1],
        stop_loss_pct=None,
        take_profit_pct=None,
        funding_override=None,
        max_slippage_bps=75,
        participation=0.5,
        fixed_slippage_bps=None,
        gross_leverage_for_margin=2.0,
    )
    if not underlying_ok:
        perp = perp.model_copy(update={"underlying": "ETH"})
    h_snap, h_leg = _binary(mk, scen, hedge_side, hedge_terms, iid="hedge")
    spec = HedgeSpec(primary="btc_perp", hedge="hedge", relation="protective")
    return assess(spec, perp, h_snap, leg, h_leg, scen.weights, primary_exit=scen.stamps[-1], observed_basis_bps=1.5)


def test_protective_hedge_verdicts(mk) -> None:
    end = mk.as_of + timedelta(hours=10)
    proxy = _protective(mk, Side.NO, mk.terms(when=end))
    assert proxy.verdict is HedgeVerdict.PROXY and proxy.accepted
    assert proxy.ratio and proxy.ratio > 0 and proxy.basis_risk_note
    assert proxy.hedged_pnl_p05 is not None and proxy.hedged_pnl_p05 > proxy.unhedged_pnl_p05  # type: ignore[operator]
    wrong_side = _protective(mk, Side.YES, mk.terms(when=end))
    assert wrong_side.verdict is HedgeVerdict.INVALID and "does not offset" in " ".join(wrong_side.reasons)
    early = _protective(mk, Side.NO, mk.terms(when=mk.as_of + timedelta(hours=4)), primary_exit_hours=10.0)
    assert early.verdict is HedgeVerdict.PARTIAL_WINDOW and not early.accepted
    assert any("settlement indices also differ" in r for r in early.reasons)
    other = _protective(mk, Side.NO, mk.terms(when=end), underlying_ok=False)
    assert other.verdict is HedgeVerdict.INVALID and "different underlyings" in other.reasons[0]
    incomplete = _protective(mk, Side.NO, mk.terms(when=end).model_copy(update={"strike": None}))
    assert incomplete.verdict is HedgeVerdict.AMBIGUOUS
