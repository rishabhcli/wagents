"""Pipeline over the recorded snapshot: determinism, detail levels, analysis invariants, model validation."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from marketgrid.adapters import events as ev
from marketgrid.pipeline import Pipeline, deadline_from_text, mask_names
from marketgrid.schemas import MarketField, MarketGridRequest, MarketGridResponse, Network, ParsedIntent, Venue
from marketgrid.service import MarketGridService
from snowbank_core.config import InferenceMode
from snowbank_core.testing import FailingProvider, ScriptedProvider, make_settings

pytestmark = pytest.mark.integration

PKG = Path(__file__).resolve().parents[1]
REQUESTS = PKG / "examples" / "requests"


def request(name: str, **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((REQUESTS / f"{name}.json").read_text(encoding="utf-8"))
    data.update(changes)
    return data


def run(tmp_path: Path, payload: dict[str, Any], **settings: Any) -> MarketGridResponse:
    return MarketGridService(make_settings(tmp_path, **settings), audit=False).run(payload)


def comparable(r: MarketGridResponse) -> dict[str, Any]:
    doc = r.model_dump(mode="json")
    for key in ("request_id", "started_at", "finished_at", "duration_ms", "code_version", "config_fingerprint"):
        doc["metadata"].pop(key)
    return doc


def test_replay_is_deterministic(tmp_path: Path) -> None:
    first = run(tmp_path / "a", request("01_btc_stage_demo"))
    second = run(tmp_path / "b", request("01_btc_stage_demo"))
    assert comparable(first) == comparable(second)


def test_detail_levels(tmp_path: Path) -> None:
    standard = run(tmp_path / "s", request("01_btc_stage_demo"))
    summary = run(tmp_path / "m", request("01_btc_stage_demo", detail="summary"))
    dropped = {"volume_24h", "open_interest", "liquidity"}
    assert any(o.field in dropped for o in standard.snapshot)
    assert not any(o.field in dropped for o in summary.snapshot)
    assert summary.narrative.text == standard.narrative.text  # same facts, same recorded narrative


def test_price_consensus_invariants(tmp_path: Path) -> None:
    r = run(tmp_path, request("01_btc_stage_demo"))
    group = next(g for g in r.comparisons if g.id == "cmp:BTC:price_usd")
    voting = [e for e in group.entries if e.included_in_consensus]
    assert len({e.venue for e in voting}) >= 2 and group.consensus is not None
    for e in group.entries:
        if e.network is Network.TESTNET:
            assert e.status == "non_comparable" and not e.included_in_consensus
        if e.included_in_consensus:
            assert e.status == "agrees" and abs(e.deviation_bps or 0) <= group.tolerance_bps
    perps = {e.instrument_id for e in voting if "perp" in e.instrument_id}
    assert len(perps) == len([e for e in voting if "perp" in e.instrument_id]), "one vote per instrument"


def test_funding_is_normalised_to_one_basis(tmp_path: Path) -> None:
    r = run(tmp_path, request("05_eth_funding_comparison"))
    group = next(g for g in r.comparisons if g.id == "cmp:ETH:funding_apr")
    assert group.deviation_basis == "absolute" and group.units == "fraction per year"
    metrics = {d.id: d for d in r.derived}
    for e in group.entries:
        apr = metrics[f"funding_apr:{e.instrument_id}"]
        assert apr.formula == "rate * (8760 / interval_hours)" and apr.assumptions
        assert metrics[f"funding_8h:{e.instrument_id}"].value is not None
    signs = {e.value > 0 for e in group.entries if e.value and e.network is not Network.TESTNET}
    if len(signs) > 1:
        assert any(a.kind == "funding_divergence" for a in r.anomalies)


def test_event_pricing_is_fee_adjusted_and_referenced(tmp_path: Path) -> None:
    r = run(tmp_path, request("04_prediction_cross_venue"))
    metrics = {d.id: d for d in r.derived}
    kalshi = [t for t in r.settlement if t.venue is Venue.KALSHI]
    assert kalshi
    for t in kalshi:
        ask = next(o for o in r.snapshot if o.id == f"obs:{t.instrument_id}:yes_ask")
        be = metrics[f"breakeven_buy_yes:{t.instrument_id}"]
        assert ask.value is not None and be.value is not None and be.value > ask.value
        assert metrics[f"reference_prob_lognormal:{t.instrument_id}"].assumptions
    assert r.settlement_comparisons and all(c.differences for c in r.settlement_comparisons)
    for t in r.settlement:
        assert t.outcome_condition and t.settlement_source and t.settlement_time
        assert all(q.verified for q in t.quotes if q.field == "settlement_source")


def test_settlement_window_change_against_the_base_snapshot(tmp_path: Path) -> None:
    service = MarketGridService(make_settings(tmp_path))
    base = service.run(request("01_btc_stage_demo"))
    changed = service.run(request("02_btc_settlement_window_change"))
    assert changed.compared_to == base.metadata.request_id
    assert changed.changes and changed.intent.decision_deadline != base.intent.decision_deadline


def test_inference_off_is_deterministic_and_says_so(tmp_path: Path) -> None:
    r = run(tmp_path, request("06_messy_natural_language"), inference_mode=InferenceMode.OFF)
    assert r.intent.parsed_by == "deterministic_fallback"
    assert r.intent.assets == ["BTC"] and Venue.KALSHI in r.intent.venues
    assert r.intent.decision_deadline == datetime(2026, 12, 18, 21, 0, tzinfo=UTC)
    assert 45000.0 in r.intent.strike_hints
    assert r.narrative.text is None
    assert any(o.value is not None for o in r.snapshot)


def test_deadline_rules_and_grounding_masks() -> None:
    as_of = datetime(2026, 12, 18, 10, 0, tzinfo=UTC)
    assert deadline_from_text("answer before 4pm ET", as_of) == (
        datetime(2026, 12, 18, 21, 0, tzinfo=UTC),
        "before 4pm ET",
    )
    assert deadline_from_text("by 09:30 utc", as_of) == (datetime(2026, 12, 19, 9, 30, tzinfo=UTC), "by 09:30 utc")
    assert deadline_from_text("by 4", as_of) is None
    assert mask_names("1024EX settles at 17:00Z") == "EXVENUE settles at 17:00 UTC"


def _pipeline(tmp_path: Path, provider: Any) -> Pipeline:
    service = MarketGridService(
        make_settings(tmp_path, inference_mode=InferenceMode.LIVE),
        provider_factory=lambda _model: provider,
        audit=False,
    )
    req = MarketGridRequest(question="BTC prediction markets on 1024EX today?", as_of="2026-12-18T10:00:00Z")
    return Pipeline(req, service.new_context(), None, "")


def _candidates() -> list[ev.Candidate]:
    return [
        ev.Candidate(Venue.EX1024, Network.MAINNET, "101", "Bitcoin above $45,000 at 5pm?", None, 45000.0, None, {}),
        ev.Candidate(Venue.EX1024, Network.TESTNET, "202", "Will it rain in Paris?", None, None, None, {}),
    ]


INTENT = ParsedIntent(assets=["BTC"], venues=[Venue.EX1024], fields=[], comparison="cross_venue", parsed_by="model")


def test_stale_feed_checks_are_supported_without_accepting_advice(tmp_path: Path) -> None:
    scripted = ScriptedProvider(
        {
            "ParsedRequest": {
                "assets": ["ETH"],
                "venues": ["coinbase", "kraken"],
                "fields": ["price"],
                "instruments": [],
                "unsupported": ["flag any stale feeds", "which feeds should I buy on?", "email me tomorrow"],
            }
        }
    )
    pipe = _pipeline(tmp_path, scripted)
    pipe.req = MarketGridRequest(question="Compare ETH on Coinbase and Kraken. Flag any stale feeds.")
    intent = pipe._intent()
    assert intent.unsupported == ["which feeds should I buy on?", "email me tomorrow"]
    assert any("flag any stale feeds" in note and "stale/conflict" in note for note in intent.notes)


def test_model_contract_matches_are_validated_against_venue_listings(tmp_path: Path) -> None:
    scripted = ScriptedProvider(
        {
            "ContractMatches": {
                "matches": [
                    {"candidate_id": "mainnet:101", "relevance": "direct", "reason": "BTC strike"},
                    {"candidate_id": "mainnet:999", "relevance": "direct", "reason": "invented id"},
                ],
                "unmatched_needs": [],
            }
        }
    )
    pipe = _pipeline(tmp_path, scripted)
    picked = pipe._match(_candidates(), INTENT, "BTC", 3)
    assert [c.contract_id for c in picked] == ["101"]
    assert any(n.code == "model_match_rejected" and "999" in n.message for n in pipe.ctx.notices)


def test_contract_matching_degrades_to_keyword_rules(tmp_path: Path) -> None:
    pipe = _pipeline(tmp_path, FailingProvider("rate_limited"))
    picked = pipe._match(_candidates(), INTENT, "BTC", 3)
    assert [c.contract_id for c in picked] == ["101"]
    assert any(n.code == "contract_match_fallback" for n in pipe.ctx.notices)


def test_oracle_lag_is_not_called_stale_within_tolerance(tmp_path: Path) -> None:
    """Regression: a lagging but in-tolerance oracle was described in a way the narrative read as stale."""
    from marketgrid.adapters.common import Collector
    from marketgrid.analytics import Analyzer
    from marketgrid.registry import oracle_symbol
    from snowbank_core.schemas import DataStatus
    from snowbank_core.sources import SourcePayload

    service = MarketGridService(make_settings(tmp_path), audit=False)
    ctx = service.new_context()
    req = MarketGridRequest(assets=["BTC"], fields=["oracle"], as_of="2026-12-18T10:30:00Z")
    assert req.as_of is not None
    col = Collector(ctx, req, req.as_of)
    payload = SourcePayload(
        source="chainlink",
        resource="t",
        status=DataStatus.FIXTURE,
        data={},
        endpoint="eth_call",
        retrieved_at=req.as_of,
    )
    sym = oracle_symbol("BTC")
    assert sym is not None
    col.observe(
        payload,
        sym,
        field="oracle_price",
        raw=44000.0,
        units="USD",
        market_field=MarketField.ORACLE,
        raw_field="answer",
        source_ts="2026-12-18T10:00:00Z",
    )
    analyzer = Analyzer(col, [], [], [], {MarketField.ORACLE})
    analyzer.a.consensus["BTC"] = 44200.0
    analyzer._oracles()
    lag = next(a for a in analyzer.a.anomalies if a.kind == "oracle_lag")
    assert "not stale" in lag.description and "3900s freshness tolerance" in lag.description
    ctx.close()
