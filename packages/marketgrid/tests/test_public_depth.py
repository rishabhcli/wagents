"""Measured prices, book liquidity and derivatives from the shared replay."""

from datetime import UTC, datetime

import pytest
from marketgrid.pipeline import embedded_numbers
from marketgrid.registry import parse_explicit_symbol
from marketgrid.schemas import Venue
from marketgrid.service import MarketGridService

pytestmark = pytest.mark.integration


@pytest.fixture
def app(depth_settings):
    return MarketGridService(depth_settings, audit=False)


def test_crypto_votes_and_option_math(app, example):
    r = app.run(example("marketgrid-ETH"))
    assert r.evidence.sufficient and all(s.status == "fixture" for s in r.sources)
    assert not any(n.code == "adapter_error" for n in r.notices)
    price, funding = r.comparisons
    assert {e.venue for e in price.entries if e.included_in_consensus} == {
        "coinbase",
        "kraken",
        "deribit",
        "hyperliquid",
    }
    assert len(funding.entries) == 1
    assert funding.consensus == pytest.approx(0.0000125 * 24 * 365)
    metrics = {d.id.split(":")[0]: d for d in r.derived}
    assert metrics["funding_8h"].value == pytest.approx(0.0001)
    assert metrics["predicted_funding_8h_binance"].value is not None
    assert len([d for d in r.derived if d.id.startswith("slippage_buy:")]) == 3
    assert any(d.id.startswith("annualized_basis_ETH-") for d in r.derived)
    option = metrics["option_prob_above_1500"]
    assert option.value == pytest.approx(0.491791187)
    assert "2026-12-25T08:00:00Z" in option.note
    assert len(option.inputs) == 3  # forward and the two marks at the exact strike
    ivs = [o for o in r.snapshot if o.field.startswith("mark_iv_")]
    assert all(float(o.provenance.raw_value) == pytest.approx(o.value * 100) for o in ivs)
    assert {"btc_dominance", "USDC_price", "fear_greed", "dvol_30d"} <= {o.field for o in r.snapshot}
    assert "Deribit" in app.render_markdown(r)


def test_stock_separates_quotes_from_regular_closes_and_issuer_facts(app, example):
    r = app.run(example("marketgrid-NVDA"))
    assert r.evidence.sufficient
    obs = {o.field: o for o in r.snapshot}
    assert obs["last_price"].value != obs["last_session_close"].value
    assert obs["last_session_close"].source_timestamp == datetime(2026, 12, 17, 21, tzinfo=UTC)
    assert obs["revenue_quarter"].value > 0 and "accession" in obs["revenue_quarter"].provenance.note
    assert obs["mark_price"].symbol.venue_symbol == "xyz:NVDA"
    metrics = {d.id: d for d in r.derived}
    assert metrics["net_margin_quarter:dataset:sec_edgar:NVDA"].value == pytest.approx(65287 / 115844)
    assert metrics["revenue_growth_quarter:dataset:sec_edgar:NVDA"].value == pytest.approx(115844 / 57006 - 1)
    assert metrics["beta:dataset:yahoo:NVDA"].value == pytest.approx(2.979753095)
    assert metrics["return_21:dataset:yahoo:NVDA"].value == pytest.approx(-0.11379134)
    assert metrics["realized_vol:dataset:yahoo:NVDA"].value == pytest.approx(0.837395)
    assert {s.source for s in r.sources} == {"hyperliquid", "sec_edgar", "yahoo"}
    assert len([s for s in r.sources if s.source == "sec_edgar"]) == 3


def test_session_close_blocks_cash_vote_even_with_wide_tolerance(app, example):
    data = example("marketgrid-NVDA")
    data.update(fields=["price"], as_of="2026-12-18T22:00:00Z", freshness={"default_seconds": 20000})
    r = app.run(data)
    stock = next(e for e in r.comparisons[0].entries if e.venue == "yahoo")
    assert stock.status == "non_comparable" and not stock.included_in_consensus
    assert "closed" in stock.note


@pytest.mark.parametrize("when", ["2026-12-18T17:00:00Z", "2026-12-18T22:00:00Z"])
def test_quotes_outside_window_do_not_vote_or_supply_liquidity(app, example, when):
    data = example("marketgrid-ETH")
    data.pop("question")
    data.update(as_of=when, source_allowlist=["hyperliquid", "coinbase"], fields=["price", "liquidity", "funding"])
    r = app.run(data)
    assert not r.evidence.sufficient
    assert all(g.consensus is None for g in r.comparisons)
    assert any("no two-sided" in m for m in r.evidence.missing)


def test_focused_sources_and_mixed_assets(app, example):
    data = example("marketgrid-ETH")
    data.pop("question")
    data.update(
        assets=["ETH", "NVDA"],
        fields=["history", "fundamentals", "derivatives"],
        source_allowlist=["hyperliquid", "deribit", "yahoo", "sec_edgar"],
    )
    r = app.run(data)
    assert r.evidence.sufficient and len(r.evidence.satisfied) == 4
    assert all(s.status == "fixture" for s in r.sources)
    for venue, symbol in [("coinbase", "ETH-USD"), ("kraken", "ETHUSD"), ("yahoo", "NVDA"), ("sec_edgar", "NVDA")]:
        out = app.run({"as_of": data["as_of"], "instruments": [{"venue": venue, "symbol": symbol}]})
        assert {s.source for s in out.sources} == {venue}
        assert not out.evidence.missing
    assert parse_explicit_symbol(Venue.HYPERLIQUID, "xyz:BTC")[1] is None


def test_identity_mismatch_never_prices_a_stock(app, example, override_source):
    override_source("yahoo/chart_NVDA_1d_1y", lambda d: d["chart"]["result"][0]["meta"].update(symbol="AAPL"))
    data = example("marketgrid-NVDA")
    data.update(fields=["price"], source_allowlist=["yahoo"])
    r = app.run(data)
    assert not r.evidence.sufficient and not r.comparisons
    assert any(n.code == "invalid_market_data" for n in r.notices)


def test_wrong_kraken_pair_is_never_an_eth_reference(app, example, override_source):
    def substitute(d):
        d["result"]["XXBTZUSD"] = d["result"].pop("XETHZUSD")

    override_source("kraken/ticker_ETHUSD", substitute)
    data = example("marketgrid-ETH")
    data.pop("question")
    data.update(fields=["price"], source_allowlist=["kraken"])
    r = app.run(data)
    assert not r.evidence.sufficient and not r.comparisons


def test_old_option_chain_does_not_imply_current_odds(app, example):
    data = example("marketgrid-ETH")
    data["as_of"] = "2026-12-18T19:17:30Z"
    r = app.run(data)
    assert not any(m.id.startswith("option_prob") for m in r.derived)
    assert any(n.code == "no_option_chain" for n in r.notices)


def test_issuer_ratios_require_matching_periods_and_filing(override_source, app, example):
    def misalign(d):
        tags = d["facts"]["us-gaap"]
        for x in tags["Revenues"]["units"]["USD"]:
            if x["end"] == "2025-10-26":
                x["accn"] = "different-filing"
        for x in tags["NetIncomeLoss"]["units"]["USD"]:
            if x["end"] == "2026-10-25":
                x["end"] = "2026-10-24"

    override_source("sec_edgar/companyfacts_CIK0001045810", misalign)
    data = example("marketgrid-NVDA")
    data.update(source_allowlist=["sec_edgar"], fields=["fundamentals"])
    r = app.run(data)
    assert r.evidence.sufficient
    assert not any(m.id.startswith(("revenue_growth_quarter", "net_margin_quarter")) for m in r.derived)
    assert any(m.id.startswith("revenue_growth_annual") for m in r.derived)


def test_date_only_edgar_facts_wait_until_next_new_york_day(app, example):
    data = example("marketgrid-NVDA")
    data.update(source_allowlist=["sec_edgar"], fields=["fundamentals"])

    def quarter(as_of):
        data.update(as_of=as_of)
        return next(o for o in app.run(data).snapshot if o.field == "revenue_quarter")

    assert "2026-12-09" not in quarter("2026-12-10T04:59:59Z").provenance.note
    assert "2026-12-09" in quarter("2026-12-10T05:00:00Z").provenance.note


def test_only_reported_observation_windows_ground_the_narrative():
    observations = [
        {"id": "obs:ETH-USD:index:deribit:dvol_30d"},
        {"id": "obs:dataset:coingecko:global:market_cap_change_24h"},
    ]
    assert {24, 30} <= set(embedded_numbers(observations))
    assert 30 not in embedded_numbers(observations[1:])
    assert 24 not in embedded_numbers(observations[:1])
