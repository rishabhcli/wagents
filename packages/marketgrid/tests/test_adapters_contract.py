"""Adapters parse the venues' real recorded payloads into labelled, provenance-carrying observations."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from marketgrid.adapters import events as ev
from marketgrid.adapters import other, perps
from marketgrid.adapters.common import Collector
from marketgrid.registry import parse_explicit_symbol
from marketgrid.schemas import MarketField, MarketGridRequest, Network, ObservedValue, Venue
from marketgrid.service import MarketGridService
from snowbank_core.schemas import DataStatus
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.contract

PKG = Path(__file__).resolve().parents[1]
AS_OF = json.loads((PKG / "examples" / "requests" / "01_btc_stage_demo.json").read_text(encoding="utf-8"))["as_of"]
ALL = set(MarketField)


@pytest.fixture
def col(tmp_path: Path) -> Iterator[Collector]:
    service = MarketGridService(make_settings(tmp_path), audit=False)
    ctx = service.new_context()
    request = MarketGridRequest(question="contract test", as_of=AS_OF)
    assert request.as_of is not None
    yield Collector(ctx, request, request.as_of)
    ctx.close()


def raw(source: str, slug: str) -> Any:
    """The recorded payload exactly as the venue returned it."""
    return json.loads((PKG / "fixtures" / "sources" / source / f"{slug}.json").read_text(encoding="utf-8"))["data"]


def obs(col: Collector, instrument: str, field: str) -> ObservedValue:
    return col.observations[f"obs:{instrument}:{field}"]


def assert_provenance(o: ObservedValue) -> None:
    p = o.provenance
    assert p.data_status is DataStatus.FIXTURE and p.fixture_id and p.retrieved_at is not None
    assert p.endpoint or p.document
    assert p.raw_field and o.units and o.symbol.venue_symbol and o.symbol.canonical_id == o.instrument_id
    assert 0 <= o.confidence <= 0.8


def test_riverbit_testnet_perp(col: Collector) -> None:
    perps.riverbit_perp(col, "BTC", ALL, "test")
    inst = "BTC-USD:perp:riverbit-testnet"
    meta, ctxs = raw("riverbit", "testnet_metaAndAssetCtxs")
    ctx = ctxs[[u["name"] for u in meta["universe"]].index("BTC")]
    mark = obs(col, inst, "mark_price")
    assert mark.value == float(ctx["markPx"]) and mark.network is Network.TESTNET
    assert "testnet venue" in mark.confidence_factors
    assert obs(col, inst, "oracle_price").value == float(ctx["oraclePx"])
    funding = next(f for f in col.funding if f.instrument_id == inst)
    assert funding.rate == pytest.approx(float(ctx["funding"])) and funding.interval_hours == 1
    series = next(c for c in col.candles if c.instrument_id == inst)
    assert len(series.closes) == 48, "the in-progress hourly candle is excluded"
    assert series.times[-1] < datetime.fromisoformat(AS_OF.replace("Z", "+00:00"))
    book = next(b for b in col.books if b.instrument_id == inst)
    assert book.bids[0][0] < book.asks[0][0]
    for o in col.observations.values():
        assert_provenance(o)


def test_binance_mirror_spot_and_unavailable_futures(col: Collector) -> None:
    perps.binance_spot(col, "BTC", ALL, "test")
    inst = "BTC-USDT:spot:binance"
    assert obs(col, inst, "best_bid").value is not None and obs(col, inst, "best_ask").value is not None
    assert obs(col, inst, "last_price").provenance.endpoint.startswith("https://data-api.binance.vision")  # type: ignore[union-attr]
    assert len(next(c for c in col.candles if c.instrument_id == inst).closes) == 48
    futures = col.instruments["BTC-USDT:perp:binance"]
    assert futures.status == "unavailable" and "451" in (futures.note or "")


def test_okx_funding_interval_is_derived_not_assumed(col: Collector) -> None:
    perps.okx_perp(col, "BTC", ALL, "test")
    funding = next(f for f in col.funding if f.venue is Venue.OKX)
    assert funding.interval_hours == 8 and "fundingTime" in funding.interval_basis
    assert obs(col, "BTC-USDT:perp:okx", "mark_price").value == float(
        raw("okx", "mark_BTC-USDT-SWAP")["data"][0]["markPx"]
    )
    assert obs(col, "BTC-USDT:index:okx", "index_price").value == float(
        raw("okx", "index_BTC-USDT")["data"][0]["idxPx"]
    )


def test_1024ex_perp_flags_its_internal_index(col: Collector) -> None:
    perps.ex1024_perp(col, "BTC", Network.MAINNET, ALL, "test")
    inst = "BTC-USDC:perp:1024ex-mainnet"
    assert obs(col, inst, "index_price").value == obs(col, inst, "mark_price").value
    assert any(f.kind == "self_referential_index" for f in col.flags)
    funding = next(f for f in col.funding if f.instrument_id == inst)
    assert funding.interval_hours == 8


def test_chainlink_feed_is_identified_and_decoded(col: Collector) -> None:
    perps.chainlink_oracle(col, "BTC", ALL, "test")
    o = obs(col, "BTC-USD:oracle:chainlink-ethereum", "oracle_price")
    spot = float(raw("binance", "spot_24hr_BTCUSDT")["lastPrice"])
    assert o.value is not None and abs(o.value / spot - 1) < 0.01, "decoded answer is a BTC/USD price"
    assert o.source_timestamp is not None and o.timestamp_basis == "source"
    assert o.age_seconds is not None and 0 <= o.age_seconds < 3600


def test_kalshi_ladder_quotes_and_book(col: Collector) -> None:
    cands = ev.kalshi_series_candidates(col, "KXBTCD")
    assert cands and all(c.venue is Venue.KALSHI and c.strike for c in cands)
    cand = next(c for c in cands if c.contract_id == "KXBTCD-26DEC1817-T44999.99")
    ev.collect_kalshi(col, cand, "test")
    inst = "event:kalshi:KXBTCD-26DEC1817-T44999.99"
    market = next(m for m in raw("kalshi", "markets_KXBTCD_open")["markets"] if m["ticker"] == cand.contract_id)
    assert obs(col, inst, "yes_bid").value == float(market["yes_bid_dollars"])
    assert obs(col, inst, "yes_ask").value == float(market["yes_ask_dollars"])
    assert obs(col, inst, "yes_bid").timestamp_basis == "retrieval_proxy"
    contract = col.contracts[inst]
    assert "CF Benchmarks" in json.dumps(contract.structured) and contract.rules_text
    book = next(b for b in col.books if b.instrument_id == inst)
    assert book.price_units == "probability" and 0 < book.bids[0][0] < book.asks[0][0] < 1


def test_polymarket_daily_event_and_clob_book(col: Collector) -> None:
    cands = ev.polymarket_event_candidates(col, "bitcoin-above-on-december-19-2026", "BTC")
    assert cands and {c.strike for c in cands} >= {44000.0, 46000.0}
    cand = next(c for c in cands if c.strike == 44000.0)
    ev.collect_polymarket(col, cand, "test")
    inst = f"event:polymarket:{cand.contract_id}"
    bid, ask = obs(col, inst, "yes_bid"), obs(col, inst, "yes_ask")
    assert bid.value is not None and ask.value is not None and bid.value < ask.value
    assert bid.timestamp_basis == "source", "CLOB books carry their own timestamp"
    assert col.contracts[inst].rules_text


def test_1024ex_prediction_market(col: Collector) -> None:
    cand = ev.Candidate(Venue.EX1024, Network.MAINNET, "28357", "28357", None, None, "BTC", {})
    ev.collect_ex1024_market(col, cand, "test")
    inst = "event:1024ex-mainnet:28357"
    assert col.instruments[inst].status == "resolved"
    assert obs(col, inst, "yes_bid").value is not None
    assert "all time high" in col.contracts[inst].title.lower()


def test_agentverse_listing_and_insights(col: Collector) -> None:
    payload, agents = other.agentverse_search(col, "BTC price data", limit=5)
    assert payload.ok and len(agents) == 5
    top = max(agents, key=lambda a: a.get("total_interactions") or 0)
    other.agentverse_listing(col, payload, top, "test")
    other.agentverse_insights(col, str(top["address"]), "test", top.get("name"))
    inst = f"agent:agentverse:{top['address']}"
    assert obs(col, inst, "listing_total_interactions").value == top["total_interactions"]
    assert obs(col, inst, "avg_response_time").value is None  # null stays missing
    assert col.extras["agent_listing"][inst]["unresponsive"] is True


def test_glasser_equity_quote_replays_without_spending(col: Collector) -> None:
    other.glasser_reference(col, "NVDA", "test")
    quote = obs(col, "NVDA-USD:quote:glasser-anyapi", "last_price")
    assert quote.value == pytest.approx(137.77)
    assert quote.source_timestamp is not None, "the provider's asOfUtc is the quote time"
    assert "paid Glasser run" in (quote.provenance.note or "")
    assert not (col.ctx.settings.home / "marketgrid" / "glasser_spend.json").exists()


@pytest.mark.parametrize(
    "bad", [{"currency": "EUR"}, {"symbol": "TSLA"}, {"asOfUtc": None}, {"exchange": "NYSE"}, {"price": False}]
)
def test_glasser_rejects_other_listings_and_missing_fields(bad: dict[str, Any]) -> None:
    run = raw("glasser", "run_anyapi_google_finance.quote_NVDA_NASDAQ")
    run["output"]["output"]["data"]["items"][0].update(bad)
    run["output"]["unrelated"] = {"price": 27}
    assert other._stock_quote(run, "NVDA", "NASDAQ") is None


def test_glasser_explicit_listing() -> None:
    assert parse_explicit_symbol(Venue.GLASSER, "NVDA:NASDAQ")[1] == "NVDA"
    assert parse_explicit_symbol(Venue.GLASSER, "NVDA:NYSE")[1] is None
    assert parse_explicit_symbol(Venue.GLASSER, "BTC")[1] is None


def test_quote_stress_is_offline_fresh_and_independent_of_consensus(tmp_path: Path) -> None:
    app = MarketGridService(make_settings(tmp_path))
    request = {
        "instruments": [{"venue": "glasser", "symbol": "NVDA"}, {"venue": "riverbit", "symbol": "NVDA"}],
        "source_allowlist": ["glasser", "riverbit"],
        "fields": ["price", "mark"],
        "reference_notional_usd": 5000,
        "as_of": "2026-12-18T10:34:19Z",
    }
    report = app.run(request, chat=True)
    assert len([s for s in report.sources if s.resource.startswith("run:")]) == 1
    assert all(c.consensus is None for c in report.comparisons)
    assert {o.field: o.value for o in report.snapshot if o.venue is Venue.GLASSER} == pytest.approx(
        {"day_low": 130.35, "day_high": 138.46, "previous_close": 123.279999, "last_price": 137.770004}
    )
    metrics = {d.id: d for d in report.derived}
    stress = metrics["glasser_day_low_pnl:NVDA-USD:perp:riverbit-testnet"]
    assert stress.value == pytest.approx(-201.90)
    assert "closed" in stress.note and "fixture" in stress.note
    assert stress.inputs[-1].endswith("glasser-anyapi:day_low")
    assert any("Glasser stress" in r.label for r in app.chat_summary(report).rows)
    stale = app.run({**request, "freshness": {"per_field": {"price": 5}}}, chat=True)
    assert not any(d.id.startswith("glasser_day_") for d in stale.derived)
    assert not (app.settings.home / "marketgrid" / "glasser_spend.json").exists()
