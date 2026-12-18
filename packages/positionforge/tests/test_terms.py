"""Settlement-term merging: model values need verbatim quotes; venue precedence; buyer overrides."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from positionforge.prompts import QuoteDraft, TermsDraft
from positionforge.schemas import ContractTerms, ContractTermsInput, Venue
from positionforge.terms import merge_terms, same_source

pytestmark = pytest.mark.unit

RULE = (
    "If the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST "
    "is above 44999.99 at 5 PM EST on Dec 18, 2026, then the market resolves to Yes."
)
CLOSE = datetime(2026, 12, 18, 22, 0, tzinfo=UTC)


def draft(**kw: object) -> TermsDraft:
    values: dict[str, object] = {
        "underlying": "BTC",
        "reference_index": "CF Benchmarks' Bitcoin Real-Time Index (BRTI)",
        "settlement_source": "CF Benchmarks",
        "comparator": "above",
        "strike": 44999.99,
        "strike_upper": None,
        "settlement_time_utc": "2026-12-18T22:00:00Z",
        "averaging_window_seconds": 60,
        "early_close_possible": None,
        "ambiguities": [],
        "quotes": [
            QuoteDraft(field="strike", quote="is above 44999.99 at 5 PM EST"),
            QuoteDraft(field="reference_index", quote="CF Benchmarks' Bitcoin Real-Time Index (BRTI)"),
            QuoteDraft(field="settlement_source", quote="CF Benchmarks' Bitcoin Real-Time Index"),
            QuoteDraft(field="underlying", quote="Bitcoin Real-Time Index"),
            QuoteDraft(field="comparator", quote="is above 44999.99"),
            QuoteDraft(field="settlement_time", quote="at 5 PM EST on Dec 18, 2026"),
            QuoteDraft(field="averaging_window_seconds", quote="the simple average of the sixty seconds"),
        ],
    }
    values.update(kw)
    return TermsDraft(**values)  # type: ignore[arg-type]


def test_same_source_is_loose_containment() -> None:
    assert same_source("CF Benchmarks", "CF Benchmarks BRTI (https://www.cfbenchmarks.com)")
    assert not same_source("Binance", "CF Benchmarks")
    assert not same_source(None, "x")


def test_verified_model_terms_are_used() -> None:
    t = merge_terms(Venue.POLYMARKET, None, draft(), RULE, None, "fixture")
    assert t.strike == 44999.99 and t.comparator == "above" and t.settlement_time == CLOSE
    assert t.averaging_window_seconds == 60 and t.terms_source == "structured+model"
    assert all(q.verified for q in t.quotes)


def test_unquoted_or_invented_values_are_dropped() -> None:
    fake = draft(strike=45500.0, quotes=[QuoteDraft(field="strike", quote="is above 45500 at 5 PM")])
    t = merge_terms(Venue.POLYMARKET, None, fake, RULE, None, "fixture")
    assert t.strike is None  # the quote is not in the rule text
    assert any("strike" in a and "dropped" in a for a in t.ambiguities)
    assert t.quotes[0].verified is False
    absent = draft(strike=50000.0, quotes=[QuoteDraft(field="strike", quote="is above 44999.99 at 5 PM EST")])
    t2 = merge_terms(Venue.POLYMARKET, None, absent, RULE, None, "fixture")
    assert t2.strike is None and any("does not appear in the rule text" in a for a in t2.ambiguities)


def test_kalshi_structured_fields_take_precedence_and_conflicts_are_flagged() -> None:
    structured = ContractTerms(
        underlying="BTC",
        strike=44999.99,
        comparator="above",
        settlement_time=CLOSE,
        settlement_source="CF Benchmarks",
        terms_source="structured_fields",
    )
    late = draft(settlement_time_utc="2026-12-18T22:05:00Z")
    t = merge_terms(Venue.KALSHI, structured, late, RULE, None, "fixture")
    assert t.settlement_time == CLOSE
    assert any(a.startswith("settlement_time: structured") for a in t.ambiguities)
    other = merge_terms(Venue.POLYMARKET, structured, late, RULE, None, "fixture")
    assert other.settlement_time == datetime(2026, 12, 18, 22, 5, tzinfo=UTC)  # model first elsewhere


def test_without_a_draft_only_structured_fields_remain() -> None:
    t = merge_terms(Venue.POLYMARKET, None, None, RULE, None, None)
    assert t.terms_source == "structured_fields" and t.strike is None
    assert "no settlement time could be established" in t.ambiguities


def test_buyer_overrides_win_and_are_recorded() -> None:
    user = ContractTermsInput(strike=45000.0, reference_index="Binance BTC/USDT 1m close")
    t = merge_terms(Venue.POLYMARKET, None, draft(), RULE, user, "fixture")
    assert t.strike == 45000.0 and t.reference_index == "Binance BTC/USDT 1m close"
    assert t.terms_source == "user_override"
    assert any(a.startswith("buyer override strike=45000.0") for a in t.ambiguities)
