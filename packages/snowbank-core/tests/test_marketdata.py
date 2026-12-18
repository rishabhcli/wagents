"""Market-data layer: request builders and parsers on payloads recorded live on 2026-12-18.

The payloads in ``tests/data/marketdata`` are real responses trimmed to a few rows (fewer book levels,
fewer bars, fewer stablecoins) so the tests stay small. No network is used.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from snowbank_core.marketdata import (
    USER_AGENT,
    ParseError,
    coinbase,
    context,
    deribit,
    edgar,
    hyperliquid,
    kraken,
    stats,
    yahoo,
)

pytestmark = pytest.mark.unit
DATA = Path(__file__).parent / "data" / "marketdata"
AS_OF = datetime(2026, 12, 18, 17, 0, tzinfo=UTC)


def load(name: str) -> Any:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


# -- request builders ------------------------------------------------------------------------------
def test_request_builders_have_stable_keys_and_generic_headers() -> None:
    reqs = [
        hyperliquid.meta_and_asset_ctxs(),
        hyperliquid.l2_book("ETH"),
        hyperliquid.predicted_fundings(),
        hyperliquid.candle_snapshot("HYPE", "1d", 1, 2, label="30d"),
        deribit.index_price("ETH"),
        deribit.book_summary("ETH", "future"),
        deribit.book_summary("ETH", "option", expiries=frozenset({"25DEC26", "29JAN27"})),
        deribit.volatility_index("ETH", 1, 2, label="6h"),
        coinbase.ticker("ETH-USD"),
        coinbase.book("ETH-USD"),
        kraken.ticker(kraken.pair("BTC")),
        context.coingecko_global(),
        context.defillama_stablecoins(),
        context.fear_greed(),
        yahoo.chart("^GSPC"),
        edgar.company_facts(1045810),
        edgar.submissions(1045810),
    ]
    keys = [r.resource for r in reqs]
    assert len(set(keys)) == len(keys)
    assert all(r.headers["User-Agent"] == USER_AGENT for r in reqs)
    assert "@" not in USER_AGENT  # no personal contact details in headers
    assert hyperliquid.l2_book("ETH").body == {"type": "l2Book", "coin": "ETH"}
    assert hyperliquid.meta_and_asset_ctxs().resource == "mainnet:metaAndAssetCtxs"
    assert deribit.book_summary("ETH", "option", expiries=frozenset({"29JAN27", "25DEC26"})).resource == (
        "book_summary:ETH:option:25DEC26,29JAN27"
    )
    assert kraken.pair("BTC") == "XBTUSD" and kraken.pair("DOGE") == "XDGUSD" and kraken.pair("ETH") == "ETHUSD"
    assert yahoo.chart("^GSPC").url.endswith("/%5EGSPC") and yahoo.chart("ES=F").url.endswith("/ES=F")
    assert edgar.company_facts(1045810).url.endswith("/CIK0001045810.json")
    assert coinbase.book("ETH-USD").endpoint.endswith("/products/ETH-USD/book?level=2")
    # the same request built twice compares equal (projection callables are excluded from equality)
    assert coinbase.book("ETH-USD") == coinbase.book("ETH-USD")


# -- Hyperliquid -------------------------------------------------------------------------------------
def test_hyperliquid_asset_contexts() -> None:
    ctxs = hyperliquid.parse_meta_and_asset_ctxs(load("hyperliquid_metaAndAssetCtxs"))
    btc = ctxs["BTC"]
    assert (btc.index, btc.mark, btc.oracle, btc.mid) == (0, 45489.0, 45502.0, 45489.5)
    assert btc.funding_rate == pytest.approx(0.0000125)
    assert btc.premium == pytest.approx(-0.0002637247)
    assert btc.open_interest == pytest.approx(49114.08364)
    assert btc.day_notional_volume == pytest.approx(3838480045.4074716568)
    assert (btc.impact_bid, btc.impact_ask, btc.max_leverage) == (45489.0, 45490.0, 40.0)
    assert btc.raw_path("markPx") == "[1][0].markPx"
    assert set(ctxs) == {"BTC", "ETH", "ATOM"}
    with pytest.raises(ParseError):
        hyperliquid.parse_meta_and_asset_ctxs({"universe": []})


def test_hyperliquid_book_predicted_funding_candles() -> None:
    book = hyperliquid.parse_l2_book(load("hyperliquid_l2Book_ETH"))
    assert book.best_bid == 1500.5 and book.bids[0][1] == pytest.approx(2.5099)
    assert book.best_ask is not None and book.best_ask > book.best_bid
    assert [p for p, _ in book.bids] == sorted((p for p, _ in book.bids), reverse=True)
    assert book.time == datetime.fromtimestamp(1797613271.925, tz=UTC)

    pred = hyperliquid.parse_predicted_fundings(load("hyperliquid_predictedFundings"))
    eth = {p.venue: p for p in pred["ETH"]}
    assert set(eth) == {"binance", "hyperliquid", "bybit"}
    assert eth["bybit"].rate == pytest.approx(0.0001) and eth["bybit"].interval_hours == 8
    assert eth["hyperliquid"].interval_hours == 1
    assert eth["binance"].raw_path == "[1][1][0][1].fundingRate"
    ai = {p.venue: p for p in pred["AI"]}
    assert "bybit" not in ai  # null venue entries are skipped, not zero
    assert ai["binance"].interval_hours is None  # missing interval stays missing
    assert set(hyperliquid.parse_predicted_fundings(load("hyperliquid_predictedFundings"), "BTC")) == {"BTC"}

    candles = hyperliquid.parse_candles(load("hyperliquid_candles_HYPE_1d"))
    assert len(candles) == 5 and candles[-1].close == pytest.approx(65.104)
    done = hyperliquid.completed(candles, datetime(2026, 12, 18, 17, 0, tzinfo=UTC))
    assert len(done) == 4  # the 2026-12-18 daily candle is still open at 17:00 UTC

    history = hyperliquid.parse_funding_history(load("hyperliquid_fundingHistory_ETH"))
    assert history[0].rate == pytest.approx(0.0000125) and history[0].premium == pytest.approx(-0.0002863266)


# -- Deribit -----------------------------------------------------------------------------------------
def test_deribit_instrument_names() -> None:
    fut = deribit.parse_instrument_name("ETH-26MAR27")
    assert fut is not None and fut.expiry == datetime(2027, 3, 26, 8, tzinfo=UTC) and fut.option_type is None
    opt = deribit.parse_instrument_name("ETH-25DEC26-1550-C")
    assert opt is not None and (opt.strike, opt.option_type, opt.expiry_code) == (1550.0, "C", "25DEC26")
    perp = deribit.parse_instrument_name("ETH-PERPETUAL")
    assert perp is not None and perp.perpetual and perp.expiry is None
    lin = deribit.parse_instrument_name("XRP_USDC-27MAR26-0d5-C")
    assert lin is not None and lin.strike == 0.5 and lin.currency == "XRP_USDC"
    assert deribit.parse_instrument_name("garbage") is None
    assert deribit.expiry_code(datetime(2026, 12, 25, 8, tzinfo=UTC)) == "25DEC26"


def test_deribit_index_and_futures_term_structure() -> None:
    idx = deribit.parse_index_price(load("deribit_index_eth"))
    assert idx.index_price == 1499.95 and idx.time is not None
    curve = deribit.parse_futures(load("deribit_futures_ETH"), AS_OF)
    assert [q.instrument for q in curve][:2] == ["ETH-19DEC26", "ETH-20DEC26"]
    assert curve[-1].instrument == "ETH-PERPETUAL" and curve[-1].annualized_basis is None
    mar = next(q for q in curve if q.instrument == "ETH-26MAR27")
    # 1509.61 / 1499.89 - 1 = 0.0064805; 97.625 days to 2027-03-26 08:00 UTC; x 365 / 97.625 = 2.4229 %
    assert mar.basis == pytest.approx(0.0064804752, rel=1e-8)
    assert mar.seconds_to_expiry == pytest.approx(97.625 * 86400)
    assert mar.annualized_basis == pytest.approx(0.0242292, rel=1e-5)
    assert deribit.annualized_basis(101.0, 100.0, 365 * 86400 / 2) == pytest.approx(0.02)
    assert deribit.annualized_basis(101.0, 100.0, -1) is None


def test_deribit_options_atm_iv_smile_and_implied_probability() -> None:
    opts = deribit.parse_options(load("deribit_options_ETH_25DEC26"))
    assert len(opts) == 10 and all(o.expiry == datetime(2026, 12, 25, 8, tzinfo=UTC) for o in opts)
    expiry = deribit.expiries(opts)[0]
    assert deribit.forward(opts, expiry) == 1500.45  # median underlying_price of the chain
    atm = deribit.atm_iv(opts, expiry)
    assert atm is not None and atm.strike == 1500.0 and atm.iv == pytest.approx(0.6595)
    iv, used = deribit.iv_at_strike(opts, expiry, 1525.0) or (0.0, [])
    assert iv == pytest.approx((0.6595 + 0.6413) / 2) and len(used) == 4  # linear between 1500 and 1550
    assert (deribit.iv_at_strike(opts, expiry, 1000.0) or (0, []))[0] == pytest.approx(0.7394)  # flat wing
    # N(d2) with F=1500.45, K=1550, sigma=0.6413, 7 days: d2 = (ln(F/K) - sigma^2 t/2) / (sigma sqrt t) = -0.41024
    assert deribit.prob_above(1500.45, 1550.0, 0.6413, 7 * 86400) == pytest.approx(0.340815, abs=1e-6)
    assert deribit.prob_above(1600.0, 1550.0, 0.5, 0) == 1.0
    assert deribit.choose_expiry([expiry], datetime(2026, 12, 20, tzinfo=UTC)) == expiry
    projected = deribit.project_book_summary(load("deribit_options_ETH_25DEC26"), frozenset({"1JAN27"}))
    assert projected["result"] == [] and "_projection" in projected


def test_deribit_dvol() -> None:
    points = deribit.parse_volatility_index(load("deribit_dvol_ETH"))
    assert len(points) == 7 and points[-1].close == 71.41
    assert points[-1].time == datetime.fromtimestamp(1797613200, tz=UTC)


# -- spot venues --------------------------------------------------------------------------------------
def test_coinbase_and_kraken() -> None:
    t = coinbase.parse_ticker(load("coinbase_ticker_ETH-USD"))
    assert (t.price, t.bid, t.ask) == (1500.71, 1500.81, 1501.06)
    assert t.time is not None and t.time.microsecond == 103989  # nanosecond ISO time parsed
    b = coinbase.parse_book(load("coinbase_book_ETH-USD"))
    assert b.best_bid == 1500.77 and b.best_ask == 1501.07 and len(b.bids) == 5
    big = {"bids": [[str(100 - i), "1", 1] for i in range(300)], "asks": [], "sequence": 1}
    assert len(coinbase.project_book(big, 100)["bids"]) == 100
    products = coinbase.parse_products(
        coinbase.project_products(
            [
                {
                    "id": "HYPE-USD",
                    "base_currency": "HYPE",
                    "quote_currency": "USD",
                    "status": "online",
                    "trading_disabled": False,
                }
            ]
        )
    )
    assert products["HYPE-USD"].online

    k = kraken.parse_ticker(load("kraken_ticker_ETHUSD"))
    assert (k.pair_key, k.ask, k.bid, k.last) == ("XETHZUSD", 1501.32, 1500.72, 1500.56)
    assert k.volume_24h == pytest.approx(57511.54953021)
    key, depth = kraken.parse_depth(load("kraken_depth_ETHUSD"))
    assert key == "XETHZUSD" and depth.best_bid == 1501.44 and depth.time is not None
    with pytest.raises(ParseError):
        kraken.parse_ticker({"error": ["EQuery:Unknown asset pair"], "result": {}})


# -- context ------------------------------------------------------------------------------------------
def test_market_context_sources() -> None:
    g = context.parse_coingecko_global(load("coingecko_global"))
    assert g.total_market_cap_usd == pytest.approx(1723311931478.4114)
    assert g.btc_dominance_pct == pytest.approx(53.127324784916205)
    assert g.market_cap_change_24h_pct == pytest.approx(-2.4342406008496065)
    assert g.updated_at == datetime.fromtimestamp(1797612757, tz=UTC)

    coins = context.parse_stablecoins(load("defillama_stablecoins"))
    usdt = coins[0]
    assert usdt.symbol == "USDT" and usdt.circulating == pytest.approx(171283667216.89954)
    assert usdt.peg_deviation_bps == pytest.approx((0.9989051755 - 1) * 1e4)  # -10.95 bps
    projected = context.project_stablecoins(load("defillama_stablecoins"), 2)
    assert [a["symbol"] for a in projected["peggedAssets"]] == ["USDT", "USDC"] and "_projection" in projected

    fg = context.parse_fear_greed(load("fear_greed"))[0]
    assert (fg.value, fg.classification) == (10.0, "Extreme Fear")
    assert fg.time == datetime(2026, 12, 18, tzinfo=UTC)


# -- Yahoo ----------------------------------------------------------------------------------------------
def test_yahoo_equity_chart_and_previous_close() -> None:
    c = yahoo.parse_chart(load("yahoo_chart_NVDA"))
    assert (c.symbol, c.asset_class, c.currency, c.exchange_timezone) == ("NVDA", "equity", "USD", "America/New_York")
    assert c.price == 138.66 and c.price_time == datetime.fromtimestamp(1797613281, tz=UTC)
    assert (c.day_low, c.day_high) == (134.57, 138.669)
    assert (c.fifty_two_week_low, c.fifty_two_week_high) == (118.25, 243.37)
    assert c.chart_previous_close == 174.14  # the close before the 1y range, not yesterday's
    assert c.bars[-1].session_date == date(2026, 12, 18)
    prev = c.previous_session_close()
    assert (
        prev is not None and prev[0] == pytest.approx(137.77000427246094) and prev[1].session_date == date(2026, 12, 17)
    )
    assert c.closes_by_date()[date(2026, 12, 16)] == pytest.approx(123.27999877929688)


def test_yahoo_index_and_crypto_classes() -> None:
    assert yahoo.parse_chart(load("yahoo_chart_GSPC")).asset_class == "index"
    btc = yahoo.parse_chart(load("yahoo_chart_BTC-USD"))
    assert btc.asset_class == "crypto" and btc.bars[-1].close == 45483.5
    with pytest.raises(ParseError):
        yahoo.parse_chart({"chart": {"result": None, "error": {"code": "Not Found"}}})


# -- EDGAR ----------------------------------------------------------------------------------------------
def test_edgar_ticker_map_facts_and_filings() -> None:
    refs = edgar.parse_company_tickers(load("edgar_company_tickers"))
    assert refs["NVDA"].cik == 1045810 and refs["AAPL"].cik == 320193

    facts = edgar.parse_company_facts(load("edgar_companyfacts_NVDA"))
    latest = facts.latest
    assert facts.cik == 1045810 and facts.name == "NVIDIA CORP"
    assert latest["shares_outstanding"].value == 24_000_000_000 and latest["shares_outstanding"].period_end == date(
        2026, 12, 7
    )
    q = latest["revenue_quarter"]
    assert (q.value, q.period_start, q.period_end, q.filed, q.form) == (
        115_844_000_000,
        date(2026, 7, 27),
        date(2026, 10, 25),
        date(2026, 12, 9),
        "10-Q",
    )
    assert q.duration_days == 90
    assert latest["net_income_quarter"].value == 65_287_000_000
    assert latest["eps_diluted_quarter"].value == 2.7
    annual = latest["net_income_annual"]
    assert annual.form == "10-K" and annual.period_end == date(2026, 1, 25)  # the 10-K, not a proxy repeating it
    assert latest["revenue_annual"].value == 215_938_000_000

    filings = edgar.parse_submissions(load("edgar_submissions_NVDA"))
    assert filings.fiscal_year_end == "0131" and filings.filings[0].form == "4"
    assert filings.filings[0].filing_date == date(2026, 12, 16)
    assert filings.filings[0].url == (
        "https://www.sec.gov/Archives/edgar/data/1045810/000169684126000022/xslF345X06/wk-form4_1797458686.xml"
    )
    assert [f.form for f in edgar.parse_submissions(load("edgar_submissions_NVDA"), forms={"144"}).filings] == [
        "144",
        "144",
    ]
    projected = edgar.project_company_facts(load("edgar_companyfacts_NVDA"))
    assert "_projection" in projected and set(projected["facts"]) == {"dei", "us-gaap"}


# -- stats ----------------------------------------------------------------------------------------------
def test_stats_realized_vol_beta_correlation_alignment() -> None:
    # returns ln(1.1) = 0.0953102, ln(0.9) = -0.1053605; sample stdev = 0.1418958; x sqrt(252) = 2.25253
    assert stats.realized_vol([100, 110, 99], 252) == pytest.approx(2.25253, rel=1e-5)
    assert stats.realized_vol([100, 110], 252) is None
    bench = [0.01, -0.02, 0.015, 0.003, -0.007]
    bc = stats.beta_correlation([2 * r for r in bench], bench)
    assert bc.beta == pytest.approx(2.0) and bc.correlation == pytest.approx(1.0) and bc.n == 5
    inverse = stats.beta_correlation([-r for r in bench], bench)
    assert inverse.correlation == pytest.approx(-1.0)
    equity = {date(2026, 12, 11): 100.0, date(2026, 12, 14): 110.0, date(2026, 12, 15): 99.0}
    crypto = {date(2026, 12, d): 1000.0 + d for d in range(11, 16)}  # 24/7 closes incl. the weekend
    days, re, rc = stats.aligned_returns(equity, crypto)
    assert days == [date(2026, 12, 14), date(2026, 12, 15)]
    assert rc[0] == pytest.approx(math.log(1014 / 1011))  # Friday -> Monday, weekend included
    assert re[1] == pytest.approx(math.log(0.9))
    assert stats.percentile_rank(3, [1, 2, 3, 4]) == 0.75
