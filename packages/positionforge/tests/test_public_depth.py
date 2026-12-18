"""Only priceable perpetuals can be sized. References and live submission stay separate."""

import runpy
from pathlib import Path

import pytest
from positionforge.service import PositionForgeService
from snowbank_core.errors import RequestValidationError

pytestmark = pytest.mark.integration


@pytest.fixture
def app(depth_settings):
    return PositionForgeService(depth_settings, audit=False)


@pytest.mark.parametrize(
    "asset,coin,anchor,window",
    [("ETH", "ETH", "coinbase", "168 completed"), ("NVDA", "xyz:NVDA", "yahoo", "61 regular closes")],
)
def test_paper_book_and_independent_risk(app, example, asset, coin, anchor, window):
    r = app.run(example(f"positionforge-{asset}"))
    assert all(s.status == "fixture" for s in r.sources)
    assert r.decision == "positions" and r.fills
    assert len(r.orders) == 1
    order = r.orders[0]
    assert order.submission == "simulated" and order.execution_mode == "paper"
    assert order.wire_payload["simulated"] and order.wire_payload["coin"] == coin
    assert order.venue_order_id is None
    perp = next(i for i in r.instruments if i.id == "perp")
    assert perp.funding_interval_hours == 1 and perp.funding_rate
    assert order.size / perp.lot_size == pytest.approx(round(order.size / perp.lot_size))
    u = r.scenario_model.underlyings[0]
    assert u.spot.provenance.source == anchor
    assert u.volatility_source == "observed_realized" and window in u.realized_vol_window
    assert "Binance reference" not in str(r.scenario_model.equations)
    if asset == "NVDA":
        assert u.volatility_annualized == pytest.approx(0.837395)
        assert "2026-12-17" in u.realized_vol_window
        assert not any(x.source == "binance" for x in r.sources)


@pytest.mark.parametrize(
    "venue,symbol", [("yahoo", "NVDA"), ("coinbase", "ETH-USD"), ("kraken", "ETHUSD"), ("deribit", "ETH")]
)
def test_read_only_references_cannot_become_perpetuals(app, example, venue, symbol):
    data = example("positionforge-ETH")
    data["instruments"][1].update(venue=venue, symbol=symbol, kind="perpetual", tradable=True)
    with pytest.raises(RequestValidationError):
        app.parse_request(data)


@pytest.mark.parametrize("fault", ["locked", "wrong_contract", "stale", "future", "no_funding", "delisted"])
def test_bad_public_book_or_contract_never_fills(app, example, override_source, fault):
    def change(d):
        if fault == "locked":
            d["levels"][1][0]["px"] = d["levels"][0][0]["px"]
        elif fault == "wrong_contract":
            d["coin"] = "BTC"
        elif fault in ("future", "stale"):
            d["time"] += 3600000 if fault == "future" else -3600000
        elif fault == "no_funding":
            d[1][0]["funding"] = None
        else:
            d[0]["universe"][0]["isDelisted"] = True

    resource = "mainnet_metaAndAssetCtxs" if fault in ("delisted", "no_funding") else "mainnet_l2Book_ETH"
    override_source("hyperliquid/" + resource, change)
    r = app.run(example("positionforge-ETH"))
    assert not r.fills and not r.orders


@pytest.mark.parametrize("asset", ["NVDA", "ETH"])
def test_no_history_requires_explicit_volatility(app, example, override_source, asset):
    data = example(f"positionforge-{asset}")
    if asset == "ETH":
        override_source("hyperliquid/mainnet_candles_ETH_1h_168h", lambda d: d.clear())
    else:
        override_source(
            "yahoo/chart_NVDA_1d_1y", lambda d: d.update(chart={"result": None, "error": {"code": "not found"}})
        )
    missing = app.run(data)
    assert not missing.fills and not missing.orders
    data["price_views"][0]["volatility_annualized"] = 0.7
    r = app.run(data)
    assert r.scenario_model.underlyings[0].volatility_source == "request"
    assert r.fills
    if asset == "NVDA":
        assert r.scenario_model.underlyings[0].spot.provenance.source == "hyperliquid"
        assert any(n.code == "reference_price_fallback" for n in r.notices)


@pytest.mark.parametrize(
    "asset,venues", [("ETH", {"hyperliquid", "kraken", "coinbase", "deribit"}), ("NVDA", {"hyperliquid", "yahoo"})]
)
def test_real_marketgrid_pretrade_handoff(app, example, depth_settings, asset, venues):
    from marketgrid.service import MarketGridService
    from positionforge.consult import marketgrid_checks, marketgrid_plan

    req = app.parse_request(example(f"positionforge-{asset}"))
    payload, owners = marketgrid_plan(req)
    assert owners == ["perp"]
    grid = MarketGridService(depth_settings, audit=False).run(payload)
    assert grid.evidence.sufficient
    assert {s.source for s in grid.sources} == venues
    assert all(s.status == "fixture" for s in grid.sources)
    price = next(g for g in grid.comparisons if g.id.endswith("price_usd"))
    assert len([e for e in price.entries if e.included_in_consensus]) == len(venues)
    report = grid.model_dump(mode="json")
    report["flags"] = [
        {
            "kind": "future_timestamp",
            "severity": "warning",
            "subject_ids": [f"obs:{asset}-USD:perp:hyperliquid:mark_price"],
        }
    ]
    checks, _ = marketgrid_checks(req, report)
    assert checks[0].instrument_ids == ["perp"]


def test_shared_daily_correlation_and_partial_bar_exclusion(app, example, override_source):
    data = example("positionforge-mixed")
    first = app.run(data)
    assert {o.venue_symbol for o in first.orders} == {"ETH", "xyz:NVDA"}
    corr = next(a.value for a in first.assumptions if a.name == "correlation")
    assert "121 shared dates" in corr
    # A much larger in-progress daily crypto candle cannot change risk before that UTC day ends.
    override_source(
        "yahoo/chart_ETH-USD_1d_1y",
        lambda d: d["chart"]["result"][0]["indicators"]["quote"][0]["close"].__setitem__(-1, 1_000_000),
    )
    assert app.run(data).metrics == first.metrics


def test_future_reference_falls_back_to_perp_oracle(app, example, override_source):
    override_source("coinbase/ticker_ETH-USD", lambda d: d.update(time="2026-12-18T19:00:00Z"))
    r = app.run(example("positionforge-ETH"))
    assert r.scenario_model.underlyings[0].spot.provenance.source == "hyperliquid"
    assert {"stale_reference", "reference_price_fallback"} <= {n.code for n in r.notices}


@pytest.mark.parametrize("side,loss", [("long", "201.90"), ("short", "96.62")])
def test_glasser_range_review_from_marketgrid(app, depth_settings, side, loss):
    from marketgrid.service import MarketGridService
    from snowbank_core.chat.types import ConsultResult

    req = app.parse_request(
        {
            "portfolio_name": "NVDA stress",
            "capital": 10000,
            "as_of": "2026-12-18T10:34:19Z",
            "horizon": {"horizon_end": "2026-12-18T21:00:00Z"},
            "limits": {"max_drawdown_pct": 0.01, "max_position_pct": 0.5},
            "instruments": [{"id": "r", "symbol": "NVDA", "venue": "riverbit_testnet", "allowed_sides": [side]}],
            "execution": {"submit": False},
        }
    )
    (check,) = app.plan_consultations(req)
    grid = MarketGridService(depth_settings, audit=False)
    report = grid.run(check.payload, chat=True).model_dump(mode="json")

    def apply():
        return app.apply_consultations(
            req, [ConsultResult(id=check.id, target=check.target, ok=True, status="partial", payload=report)]
        )[0]

    updated = apply()
    (stress,) = [c for c in updated.pretrade_checks if c.share_range]
    assert loss in stress.message and "$100.00 limit" in stress.message
    assert stress.severity == ("warning" if side == "long" else "info")
    assert stress.instrument_ids == ["r"] and stress.share_range.low == 130.35
    assert updated.rng_seed is not None and not updated.execution.submit
    mark = next(o for o in report["snapshot"] if o["id"] == "obs:NVDA-USD:perp:riverbit-testnet:mark_price")
    mark["provenance"]["data_status"] = "live"
    assert not any(c.share_range for c in apply().pretrade_checks)
    mark["provenance"]["data_status"] = "fixture"
    for o in report["snapshot"]:
        if o["field"] == "day_low":
            o["freshness"] = "stale"
    assert not any(c.share_range for c in apply().pretrade_checks)


def test_recorded_sponsor_demo(capsys):
    runpy.run_path(str(Path(__file__).resolve().parents[3] / "scripts/sponsor_demo.py"), run_name="__main__")
    output = capsys.readouterr().out
    assert "RECORDED DATA · paper plan only" in output
    assert "$201.90 vs $100.00" in output and "proposed size" in output and "-$59.42" in output
    assert "27.30% · without 28.66%" in output and "paper call unchanged" in output
