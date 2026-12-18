"""Timestamp alignment, staleness, confidence scoring and the instrument registry."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from marketgrid import registry as r
from marketgrid.freshness import assess, confidence
from marketgrid.schemas import InstrumentKind, Network, Venue
from snowbank_core.schemas import DataStatus, Freshness

pytestmark = pytest.mark.unit

AS_OF = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


class TestAssess:
    def test_fresh_and_stale_against_tolerance(self) -> None:
        fresh = assess(AS_OF - timedelta(seconds=30), AS_OF, AS_OF, 60)
        assert fresh.freshness is Freshness.FRESH and fresh.age_seconds == 30 and fresh.basis == "source"
        stale = assess(AS_OF - timedelta(seconds=90), AS_OF, AS_OF, 60)
        assert stale.freshness is Freshness.STALE and stale.age_seconds == 90

    def test_retrieval_time_is_a_labelled_proxy(self) -> None:
        a = assess(None, AS_OF - timedelta(seconds=10), AS_OF, 60)
        assert a.basis == "retrieval_proxy" and a.age_seconds == 10

    def test_no_timestamps_is_unknown(self) -> None:
        a = assess(None, None, AS_OF, 60)
        assert a.freshness is Freshness.UNKNOWN and a.age_seconds is None

    def test_small_future_skew_is_clamped(self) -> None:
        a = assess(AS_OF + timedelta(seconds=30), AS_OF, AS_OF, 60)
        assert a.age_seconds == 0 and a.future_skew_seconds == 30 and a.freshness is Freshness.FRESH

    def test_large_future_skew_is_unknown(self) -> None:
        a = assess(AS_OF + timedelta(minutes=10), AS_OF, AS_OF, 60)
        assert a.freshness is Freshness.UNKNOWN and a.future_skew_seconds == 600

    def test_naive_timestamps_are_treated_as_utc(self) -> None:
        a = assess(datetime(2026, 12, 18, 11, 59), AS_OF, AS_OF, 120)
        assert a.age_seconds == 60


class TestConfidence:
    def test_live_fresh_source_timestamp(self) -> None:
        score, factors = confidence(
            DataStatus.LIVE, synthetic=False, freshness=Freshness.FRESH, basis="source", testnet=False
        )
        assert score == 0.95 and factors == ["live fetch"]

    def test_penalties_multiply(self) -> None:
        score, factors = confidence(
            DataStatus.FIXTURE,
            synthetic=False,
            freshness=Freshness.STALE,
            basis="retrieval_proxy",
            testnet=True,
            conflict=True,
        )
        assert score == pytest.approx(0.80 * 0.45 * 0.85 * 0.60 * 0.50, abs=1e-4)
        assert {"stale", "testnet venue", "conflicts with consensus", "no source timestamp"} <= set(factors)

    def test_synthetic_and_cached_and_unavailable(self) -> None:
        synthetic, _ = confidence(
            DataStatus.FIXTURE, synthetic=True, freshness=Freshness.FRESH, basis="source", testnet=False
        )
        assert synthetic == 0.25
        cached, _ = confidence(
            DataStatus.CACHED,
            synthetic=False,
            freshness=Freshness.FRESH,
            basis="source",
            testnet=False,
            cache_age_s=36_000,
        )
        assert cached == pytest.approx(max(0.40, 0.85 * 0.9**10), abs=1e-4)
        assert confidence(
            DataStatus.UNAVAILABLE, synthetic=False, freshness=Freshness.FRESH, basis="source", testnet=False
        ) == (0.0, ["unavailable"])


class TestRegistry:
    @pytest.mark.parametrize(
        ("token", "asset"),
        [("bitcoin", "BTC"), ("XBT", "BTC"), ("btcusdt", "BTC"), ("ETH-USDC", "ETH"), ("Ether", "ETH"), ("zzz", None)],
    )
    def test_canonical_asset(self, token: str, asset: str | None) -> None:
        assert r.canonical_asset(token) == asset

    def test_assets_in_text_by_first_mention_and_word_tickers(self) -> None:
        assert r.assets_in_text("eth vs btc funding") == ["ETH", "BTC"]
        # 'link' and 'near' are English words: only upper-case tickers count.
        assert r.assets_in_text("send the link near the bitcoin chart") == ["BTC"]
        assert r.assets_in_text("LINK and NEAR perps") == ["LINK", "NEAR"]

    def test_venues_in_text(self) -> None:
        venues = r.venues_in_text("compare Kalshi, polymarket and 1024ex vs riverbit")
        assert {Venue.KALSHI, Venue.POLYMARKET, Venue.EX1024, Venue.RIVERBIT} <= set(venues)
        assert r.venues_in_text("10240 widgets") == []

    def test_symbol_mapping_is_explicit_about_network(self) -> None:
        river = r.perp_symbol(Venue.RIVERBIT, "BTC", None)
        assert river is not None and river.network is Network.TESTNET
        assert river.instrument_id == "BTC-USD:perp:riverbit-testnet"
        ex = r.perp_symbol(Venue.EX1024, "ETH", Network.TESTNET)
        assert ex is not None and ex.venue_symbol == "ETH-USDC" and ex.instrument_id.endswith("1024ex-testnet")
        okx = r.perp_symbol(Venue.OKX, "BTC", None)
        assert okx is not None and okx.venue_symbol == "BTC-USDT-SWAP"
        assert r.perp_symbol(Venue.KALSHI, "BTC", None) is None
        assert r.spot_symbol("BTC").venue_symbol == "BTCUSDT"
        oracle = r.oracle_symbol("BTC")
        assert oracle is not None and oracle.venue_symbol.startswith("0x")
        assert r.event_id(Venue.EX1024, "28357", Network.MAINNET) == "event:1024ex-mainnet:28357"
        assert r.event_id(Venue.KALSHI, "KXBTCD-26DEC1817-T100000") == "event:kalshi:KXBTCD-26DEC1817-T100000"

    @pytest.mark.parametrize(
        ("venue", "symbol", "kind", "asset"),
        [
            (Venue.KALSHI, "KXBTCD-26DEC1817-T100000", InstrumentKind.EVENT_CONTRACT, "BTC"),
            (Venue.KALSHI, "KXETHD", InstrumentKind.EVENT_CONTRACT, "ETH"),
            (Venue.POLYMARKET, "bitcoin-above-on-december-19-2026", InstrumentKind.EVENT_CONTRACT, "BTC"),
            (Venue.EX1024, "28357", InstrumentKind.EVENT_CONTRACT, None),
            (Venue.EX1024, "NVDA-USDC", InstrumentKind.PERPETUAL, "NVDA"),
            (Venue.OKX, "ETH-USDT-SWAP", InstrumentKind.PERPETUAL, "ETH"),
            (Venue.OKX, "ETH-USDT", InstrumentKind.INDEX, "ETH"),
            (Venue.BINANCE, "BTCUSDT", InstrumentKind.SPOT, "BTC"),
            (Venue.CHAINLINK, "ETH/USD", InstrumentKind.ORACLE, "ETH"),
            (Venue.AGENTVERSE, "agent1qxyz", InstrumentKind.AGENT, None),
        ],
    )
    def test_parse_explicit_symbol(self, venue: Venue, symbol: str, kind: InstrumentKind, asset: str | None) -> None:
        assert r.parse_explicit_symbol(venue, symbol) == (kind, asset)

    @pytest.mark.parametrize(
        ("text", "canonical"),
        [
            ("CF Benchmarks Bitcoin Real Time Index (BRTI)", "CF Benchmarks BRTI"),
            ("CF Benchmarks' Ether Real Time Index", "CF Benchmarks ETHUSD_RTI"),
            ("https://www.binance.com/en/trade/BTC_USDT", "Binance BTC/USDT"),
            ("Binance BTC/USDT 1 minute candle", "Binance BTC/USDT"),
            ("Chainlink BTC/USD data stream", "Chainlink"),
            ("  some   other source ", "some other source"),
            (None, None),
        ],
    )
    def test_canonical_source(self, text: str | None, canonical: str | None) -> None:
        assert r.canonical_source(text) == canonical
