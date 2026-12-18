"""Contract tests: every adapter parses its recorded real payload (fixture mode, no network) into the fields
the pipeline relies on, with provenance labelled as fixture data."""

from __future__ import annotations

import itertools
from datetime import UTC, datetime

import pytest
from snowbank_core.runtime import RunContext
from snowbank_core.sources import DataStatus
from thesislab import adapters as ad
from thesislab.adapters.glasser import glasser_news, parse_glasser_news
from thesislab.adapters.markets import parse_kalshi_book
from thesislab.adapters.papers import arxiv_query, parse_rss, valid_arxiv_id
from tl_helpers import load_request, load_source_fixture

pytestmark = pytest.mark.contract
AS_OF_CPI = datetime.fromisoformat(load_request("macro_cpi_kalshi")["as_of"].replace("Z", "+00:00"))


# --------------------------------------------------------------------------- prediction markets
def test_kalshi_market_book_and_rules(ctx: RunContext) -> None:
    snap = ad.kalshi_market(ctx, "KXCPI-26DEC-T-0.1")
    raw = load_source_fixture("kalshi/market_KXCPI-26DEC-T-0.1.json")["market"]["market"]
    assert snap.payload.status is DataStatus.FIXTURE and not snap.payload.synthetic
    assert snap.yes_bid == pytest.approx(float(raw["yes_bid_dollars"]))
    assert snap.yes_ask == pytest.approx(float(raw["yes_ask_dollars"]))
    assert snap.floor_strike == pytest.approx(-0.1) and snap.strike_type == "greater"
    assert snap.close_time is not None and snap.close_time.year == 2027
    assert snap.settlement_text and "CPI" in snap.settlement_text
    assert snap.depth_at_ask is not None and snap.depth_at_ask > 0
    assert snap.source_timestamp is None  # Kalshi exposes no quote time; the book is as of retrieval
    assert snap.payload.retrieved_at is not None


def test_kalshi_orderbook_levels_are_ordered() -> None:
    book = load_source_fixture("kalshi/market_KXCPI-26DEC-T-0.1.json")["orderbook"]
    yes, no = parse_kalshi_book(book)
    assert yes and no
    assert all(0 < p < 1 and size > 0 for p, size in yes + no)
    assert [p for p, _ in yes] == sorted((p for p, _ in yes), reverse=True)


def test_kalshi_unknown_ticker_is_unavailable_not_invented(ctx: RunContext) -> None:
    snap = ad.kalshi_market(ctx, "KXDOESNOTEXIST-99")
    assert snap.payload.status is DataStatus.UNAVAILABLE
    assert snap.yes_bid is None and snap.yes_ask is None
    assert snap.payload.error and "no fixture" in snap.payload.error


FED_SLUG = "will-the-fed-increase-interest-rates-by-25-bps-after-the-january-2027-meeting-20260729233815506"


def test_polymarket_gamma_and_clob_book(ctx: RunContext) -> None:
    snap = ad.polymarket_market(ctx, FED_SLUG)
    assert snap.payload.status is DataStatus.FIXTURE
    assert snap.title and "Fed" in snap.title
    assert snap.yes_bid is not None and snap.yes_ask is not None and 0 < snap.yes_bid <= snap.yes_ask < 1
    assert snap.depth_at_ask is not None and snap.depth_at_ask > 0
    assert snap.settlement_text and "federal funds" in snap.settlement_text
    assert snap.source_timestamp is not None  # the CLOB book carries its own snapshot time
    assert snap.close_time is not None and snap.close_time.year == 2027


# --------------------------------------------------------------------------- official data
def test_bls_series_monthly_index(ctx: RunContext) -> None:
    series = ad.bls_series(ctx, "CUSR0000SA0", 2017, 2026)
    assert series.ok and series.payload.status is DataStatus.FIXTURE
    times = [t for t, _ in series.points]
    assert times == sorted(times) and len(times) > 100
    assert all(t.day == 1 and t.tzinfo is not None for t in times)
    assert 200 < series.points[-1][1] < 500  # CPI-U index level


def test_fred_weekly_driver(ctx: RunContext) -> None:
    series = ad.fred_series(ctx, "GASREGW")
    assert series.ok and len(series.points) > 500
    assert all(0.5 < v < 10 for _, v in series.points[-100:])  # USD per gallon


def test_eia_daily_henry_hub_and_storage(ctx: RunContext) -> None:
    series = ad.eia_series(ctx, "NG.RNGWHHD.D")
    assert series.ok and len(series.points) >= 2000
    last_t, last_v = series.points[-1]
    assert last_t <= AS_OF_CPI and 0 < last_v < 50
    storage = ad.eia_storage(ctx)
    assert storage is not None
    assert storage.total_bcf == pytest.approx(3756) and storage.five_year_avg_bcf == pytest.approx(3537)
    assert storage.week_ending is not None and storage.week_ending.date().isoformat() == "2026-12-11"


# --------------------------------------------------------------------------- weather
def test_nws_forecast_periods(ctx: RunContext) -> None:
    fc = ad.nws_forecast(ctx, "New York", 40.7789, -73.9692)
    assert fc.payload.status is DataStatus.FIXTURE
    assert len(fc.periods) >= 10
    assert any(daytime for *_, daytime in fc.periods) and any(not daytime for *_, daytime in fc.periods)
    assert all(-60 < temp < 130 for _, _, temp, _ in fc.periods)


def test_ncei_normals_cover_the_year(ctx: RunContext) -> None:
    normals = ad.ncei_normals(ctx, "USW00094728")
    assert normals.payload.status is DataStatus.FIXTURE
    assert len(normals.hdd_by_day) >= 365
    assert normals.hdd_by_day["01-15"] > normals.hdd_by_day["07-15"]


def test_cdo_observed_empty_when_ghcnd_lags(ctx: RunContext) -> None:
    obs, payload = ad.cdo_observed(ctx, "USW00094728", "2026-12-08", "2026-12-17")
    assert payload.status is DataStatus.FIXTURE and obs == {}


# --------------------------------------------------------------------------- papers and research feeds
def test_arxiv_ids_with_full_text(ctx: RunContext) -> None:
    docs = ad.arxiv_by_ids(ctx, ["2010.06227", "2406.16400"])
    assert {d.arxiv_id for d in docs} == {"2010.06227v2", "2406.16400v2"}
    assert all(d.text_basis == "full_text" and len(d.text) > 5000 for d in docs)
    assert all(d.published is not None and d.url and d.url.startswith("https://arxiv.org/") for d in docs)


def test_arxiv_query_ands_words_and_ors_phrases() -> None:
    q = arxiv_query(["natural gas weather", "storage surprise"])
    assert q == "(all:natural AND all:gas AND all:weather) OR (all:storage AND all:surprise)"
    assert valid_arxiv_id("2010.06227") and valid_arxiv_id("2010.06227v2") and not valid_arxiv_id("../etc")


def test_nber_search_via_crossref(ctx: RunContext) -> None:
    terms = load_request("energy_natgas_weather")["sources"]["search_terms"]
    docs, payload = ad.nber_search(ctx, terms, 5)
    assert payload.status is DataStatus.FIXTURE and docs
    assert all(d.doi and d.doi.startswith("10.3386/") for d in docs)


def test_central_bank_feeds_parse_or_report(ctx: RunContext) -> None:
    docs, payloads = ad.central_bank_feeds(ctx)
    assert len(payloads) == 6 and docs
    assert {d.source for d in docs} == {"central_bank_research"}
    # the recorded ECB feed is not well-formed XML: it must surface as a notice, not crash or vanish silently
    assert any(n.code == "feed_unparseable" and "ECB" in n.message for n in ctx.notices)


def test_parse_rss_handles_the_recorded_feed(ctx: RunContext) -> None:
    xml = load_source_fixture("central_bank_research/feed_fed_notes.json")
    _, payloads = ad.central_bank_feeds(ctx)
    docs = parse_rss(xml, payloads[0], "fed_notes", "FEDS Notes")
    assert docs and all(d.title and d.url for d in docs)


def test_semantic_scholar_unavailable_is_explicit(ctx: RunContext) -> None:
    docs, payload = ad.semantic_scholar_search(ctx, ["natural gas price"], 6)
    assert docs == [] and payload.status is DataStatus.UNAVAILABLE and payload.error


# --------------------------------------------------------------------------- exchanges and funding
def test_binance_hourly_candles(ctx: RunContext) -> None:
    series = ad.binance_klines(ctx, "BTCUSDT", "1h", 1000)
    assert series.ok and len(series.points) == 1000
    times = [t for t, _ in series.points]
    gaps = {(b - a).total_seconds() for a, b in itertools.pairwise(times)}
    assert gaps == {3600.0}  # close times, one per hour


def test_okx_and_1024ex_funding(ctx: RunContext) -> None:
    okx = ad.okx_funding(ctx, "BTC-USDT-SWAP")
    assert okx.current_rate is not None and abs(okx.current_rate) < 0.01 and len(okx.history) >= 10
    ex = ad.ex1024_funding(ctx, "BTC-USDC")
    assert ex.payload.status is DataStatus.FIXTURE and ex.mark_price is not None and ex.mark_price > 1000


def test_riverbit_funding_history_reaches_as_of(ctx: RunContext) -> None:
    as_of = datetime.fromisoformat(load_request("btc_threshold_kalshi")["as_of"].replace("Z", "+00:00"))
    snap = ad.riverbit_funding(ctx, "BTC", as_of)
    assert snap.payload.status is DataStatus.FIXTURE
    assert snap.current_rate is not None and snap.history
    assert (as_of - snap.history[-1][0]).total_seconds() < 3 * 3600  # paged to as_of, not stuck at page one


# --------------------------------------------------------------------------- Glasser
def test_glasser_news_digest_from_recorded_run(ctx: RunContext) -> None:
    query = load_request("energy_natgas_weather")["sources"]["glasser_queries"][0]
    docs, payload = glasser_news(ctx, query)
    assert payload.status is DataStatus.FIXTURE
    assert len(docs) == 1 and docs[0].text_basis == "summary"
    lines = docs[0].text.splitlines()
    assert len(lines) == 8 and all("(" in line for line in lines)
    assert docs[0].published is not None and docs[0].published <= datetime(2026, 12, 18, 11, tzinfo=UTC)


def test_glasser_parser_keeps_articles_with_snippets() -> None:
    data = {
        "id": "run-1",
        "status": "COMPLETED",
        "completed_at": "2026-12-18T10:00:00Z",
        "output": {"news": [{"title": "A", "snippet": "text a", "date": "2 hours ago", "source": "X"}]},
    }
    from snowbank_core.sources import SourcePayload

    payload = SourcePayload(source="glasser", resource="r", status=DataStatus.FIXTURE, data=data)
    docs = parse_glasser_news(data, payload, "q")
    assert len(docs) == 1 and docs[0].text == "text a"
    assert docs[0].published == datetime(2026, 12, 18, 8, tzinfo=UTC)


def test_glasser_disabled_without_opt_in(ctx: RunContext) -> None:
    docs, payload = glasser_news(ctx, "a query that was never recorded")
    assert docs == [] and payload.status is DataStatus.UNAVAILABLE
