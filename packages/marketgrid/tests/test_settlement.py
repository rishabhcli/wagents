"""Settlement-rule interpretation: venue fields first, model readings only with verbatim quotes."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from marketgrid.adapters.common import EventContract
from marketgrid.prompts import RuleQuote, SettlementExtraction
from marketgrid.schemas import Network, Venue
from marketgrid.settlement import build_terms, compare_terms
from snowbank_core.schemas import DataStatus, InferenceSource
from snowbank_core.sources import SourcePayload

pytestmark = pytest.mark.unit

KALSHI_RULES = (
    "If the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before "
    "5 PM EST is above 100000.00 on Dec 18, 2026, then the market resolves to Yes."
)
POLY_RULES = (
    'This market will resolve to "Yes" if the Binance 1 minute candle for BTC/USDT 12:00 in the ET timezone '
    '(noon) on the date specified in the title has a final "Close" price higher than the price specified in '
    'the title. Otherwise, this market will resolve to "No".'
)


def _payload(source: str) -> SourcePayload:
    return SourcePayload(
        source=source,
        resource=f"{source}:test",
        status=DataStatus.FIXTURE,
        data={},
        endpoint=f"https://example.invalid/{source}",
        retrieved_at=datetime(2026, 12, 18, 10, 0, tzinfo=UTC),
    )


def kalshi(**structured: Any) -> EventContract:
    fields: dict[str, Any] = {
        "strike_type": "greater",
        "floor_strike": 100000,
        "settlement_sources": [{"name": "CF Benchmarks", "url": "https://www.cfbenchmarks.com/data/indices/BRTI"}],
        "close_time": "2026-12-18T22:00:00Z",
        "can_close_early": False,
    }
    fields.update(structured)
    return EventContract(
        instrument_id="event:kalshi:KXBTCD-26DEC1817-T99999.99",
        venue=Venue.KALSHI,
        network=None,
        contract_id="KXBTCD-26DEC1817-T99999.99",
        title="Bitcoin price above $100,000 on Dec 18, 2026 at 5pm EST?",
        asset="BTC",
        rules_text=KALSHI_RULES,
        structured=fields,
        payload=_payload("kalshi"),
    )


def polymarket() -> EventContract:
    return EventContract(
        instrument_id="event:polymarket:bitcoin-above-100k-on-december-19",
        venue=Venue.POLYMARKET,
        network=None,
        contract_id="bitcoin-above-100k-on-december-19",
        title="Will the price of Bitcoin be above $100,000 on December 19?",
        asset="BTC",
        rules_text=POLY_RULES,
        structured={
            "event_title": "Bitcoin above ___ on December 19?",
            "strike_from_title": 100000,
            "resolution_source": "https://www.binance.com/en/trade/BTC_USDT",
            "end_date": "2026-12-19T17:00:00Z",
        },
        payload=_payload("polymarket"),
    )


def extraction(quotes: list[tuple[str, str]], **values: Any) -> SettlementExtraction:
    base: dict[str, Any] = {
        "underlying": "BTC",
        "comparison": "above",
        "strike": 100000.0,
        "outcome_condition": "Pays YES if the 60-second BRTI average before 5 PM EST is above 100,000.",
        "settlement_source": "CF Benchmarks' Bitcoin Real-Time Index (BRTI)",
        "settlement_time_iso": "2026-12-18T22:00:00Z",
        "averaging_window_seconds": 60,
    }
    base.update(values)
    return SettlementExtraction(quotes=[RuleQuote(field=f, text=t) for f, t in quotes], **base)  # type: ignore[arg-type]


VERIFIED = [
    ("settlement_source", "CF Benchmarks' Bitcoin Real-Time Index (BRTI)"),
    ("averaging_window", "simple average of the sixty seconds"),
    ("settlement_time", "before 5 PM EST"),
    ("strike", "is above 100000.00"),
]


def test_structured_fields_alone_give_terms_and_a_labelled_template_condition() -> None:
    t = build_terms(kalshi(), None, None)
    assert t.comparison == "above" and t.strike == 100000
    assert t.settlement_source == "CF Benchmarks BRTI"
    assert t.settlement_time == datetime(2026, 12, 18, 22, 0, tzinfo=UTC)
    assert t.extraction == "structured_only"
    assert t.outcome_condition is not None and "not model text" in t.outcome_condition
    assert t.averaging_window_seconds is None  # never guessed without a verified passage
    assert t.rules_sha256 and t.provenance.source == "kalshi"


def test_verified_model_reading_adds_window_and_confirmations() -> None:
    t = build_terms(kalshi(), extraction(VERIFIED), InferenceSource.FIXTURE)
    assert all(q.verified for q in t.quotes)
    assert t.averaging_window_seconds == 60
    assert t.extraction == "structured+model"
    assert any("confirmed by rule text" in c for c in t.consistency_checks)
    assert any("matches venue close/end time" in c for c in t.consistency_checks)
    assert t.ambiguities == []


def test_fabricated_quote_is_rejected_and_its_field_unused() -> None:
    quotes = [("averaging_window", "the five-minute TWAP of BRTI"), *VERIFIED[:1]]
    t = build_terms(kalshi(), extraction(quotes, averaging_window_seconds=300), InferenceSource.FIXTURE)
    assert [q.verified for q in t.quotes] == [False, True]
    assert t.averaging_window_seconds is None
    assert any("not found verbatim" in a for a in t.ambiguities)


def test_strike_and_source_disagreements_become_ambiguities() -> None:
    t = build_terms(
        kalshi(settlement_sources=[{"name": "Coinbase", "url": None}]),
        extraction(VERIFIED, strike=95000.0),
        InferenceSource.FIXTURE,
    )
    assert t.strike == 100000  # the venue field stays authoritative
    assert any("differs from venue strike field" in a for a in t.ambiguities)
    assert any("venue lists source 'Coinbase'" in a for a in t.ambiguities)


def test_time_disagreement_beyond_tolerance_is_reported() -> None:
    t = build_terms(kalshi(), extraction(VERIFIED, settlement_time_iso="2026-12-18T21:00:00Z"), InferenceSource.FIXTURE)
    assert any("differs from the venue close/end time" in a and "by 60 minutes" in a for a in t.ambiguities)
    assert t.settlement_time == datetime(2026, 12, 18, 21, 0, tzinfo=UTC)  # verified rule text wins, flagged


def test_missing_source_and_early_close_are_flagged() -> None:
    t = build_terms(kalshi(settlement_sources=[], can_close_early=True), None, None)
    assert t.settlement_source is None
    assert any("no settlement source" in a for a in t.ambiguities)
    assert any("close early" in a for a in t.ambiguities)


def test_cross_venue_comparison_explains_why_bets_differ() -> None:
    k = build_terms(kalshi(), extraction(VERIFIED), InferenceSource.FIXTURE)
    p = build_terms(polymarket(), None, None)
    assert p.settlement_source == "Binance BTC/USDT" and p.comparison == "above"
    cmp = compare_terms(k, p)
    assert cmp.verdict == "related_with_differences"
    assert cmp.same_source is False and cmp.same_averaging_window is False
    assert cmp.settlement_time_gap_seconds == pytest.approx(19 * 3600)
    text = " ".join(cmp.differences)
    assert "settlement sources differ" in text and "averaging windows differ" in text and "19.00 h" in text


def test_identical_terms_are_equivalent_and_up_down_is_not_comparable() -> None:
    k = build_terms(kalshi(), extraction(VERIFIED), InferenceSource.FIXTURE)
    assert compare_terms(k, k).verdict == "equivalent"
    updown = EventContract(
        instrument_id="event:1024ex-mainnet:1",
        venue=Venue.EX1024,
        network=Network.MAINNET,
        contract_id="1",
        title="BTC up or down in 15 minutes",
        asset="BTC",
        rules_text="Resolves Up if the Chainlink BTC/USD TWAP at end is higher than at start.",
        structured={"end_time": "2026-12-18T22:00:00Z", "outcome_labels": ["Up", "Down"]},
        payload=_payload("1024ex"),
    )
    u = build_terms(updown, None, None)
    assert u.comparison == "up_or_down"
    assert compare_terms(k, u).verdict == "not_comparable"
