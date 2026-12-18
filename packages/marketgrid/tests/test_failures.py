"""Failure behaviour: timeouts, stale data, disagreement, malformed contracts, nulls, no model, no evidence.

Inputs are the real recorded fixtures, or copies of them mutated in a temporary overlay (labelled
synthetic). Network failures use the core test transport; model failures use the core failing provider.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from marketgrid.schemas import MarketGridResponse
from marketgrid.service import MarketGridService
from snowbank_core.config import DataMode, InferenceMode
from snowbank_core.schemas import DataStatus, InferenceSource, ResultStatus
from snowbank_core.testing import FailingProvider, make_settings, mock_transport

pytestmark = pytest.mark.failure

PKG = Path(__file__).resolve().parents[1]
SOURCES = PKG / "fixtures" / "sources"
SCENARIOS = PKG / "fixtures" / "scenarios"
REQUESTS = PKG / "examples" / "requests"
AS_OF = json.loads((REQUESTS / "01_btc_stage_demo.json").read_text(encoding="utf-8"))["as_of"]


def overlay(root: Path, source: str, slug: str, mutate: Callable[[Any], Any]) -> Path:
    record = json.loads((SOURCES / source / f"{slug}.json").read_text(encoding="utf-8"))
    record["data"] = mutate(record["data"])
    record["capture_method"] = "synthetic"
    record["synthetic_reason"] = "test: mutated copy of a real recording"
    record.pop("content_sha256", None)
    target = root / source / f"{slug}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record), encoding="utf-8")
    return root


def run(tmp_path: Path, request: dict[str, Any], **settings: Any) -> MarketGridResponse:
    transport = settings.pop("transport", None)
    provider = settings.pop("provider", None)
    service = MarketGridService(
        make_settings(tmp_path, **settings),
        transport=transport,
        provider_factory=(lambda _model: provider) if provider else None,
    )
    return service.run({"as_of": AS_OF, **request})


def riverbit_btc(data: Any, **changes: Any) -> Any:
    meta, ctxs = data
    i = [u["name"] for u in meta["universe"]].index("BTC")
    ctxs[i].update(changes)
    return data


def test_network_timeouts_make_every_source_unavailable_and_the_verdict_insufficient(tmp_path: Path) -> None:
    response = run(
        tmp_path,
        {"assets": ["BTC"], "fields": ["price", "mark", "funding"], "source_allowlist": ["riverbit", "okx"]},
        data_mode=DataMode.LIVE,
        inference_mode=InferenceMode.OFF,
        transport=mock_transport({"": httpx.ReadTimeout("simulated timeout")}),
    )
    assert response.status is ResultStatus.INSUFFICIENT_EVIDENCE
    assert response.sources and all(s.status is DataStatus.UNAVAILABLE for s in response.sources)
    assert all("timeout" in (s.error or "").lower() for s in response.sources)
    assert not [o for o in response.snapshot if o.value is not None]
    assert response.evidence.sufficient is False and response.evidence.missing
    assert {f.kind for f in response.flags} >= {"unavailable_source"}


def test_null_fields_are_missing_never_zero(tmp_path: Path) -> None:
    root = overlay(
        tmp_path / "overlay",
        "riverbit",
        "testnet_metaAndAssetCtxs",
        lambda d: riverbit_btc(d, funding=None, openInterest=""),
    )
    response = run(
        tmp_path,
        {"assets": ["BTC"], "fields": ["price", "mark", "funding", "open_interest"], "source_allowlist": ["riverbit"]},
        inference_mode=InferenceMode.OFF,
        fixture_overlays=(root,),
    )
    by_field = {o.field: o for o in response.snapshot if o.venue.value == "riverbit"}
    assert by_field["funding_rate"].value is None and by_field["funding_rate"].confidence == 0
    assert by_field["open_interest"].value is None
    assert by_field["mark_price"].value is not None
    missing = {f.subject_ids[0] for f in response.flags if f.kind == "missing_value"}
    assert by_field["funding_rate"].id in missing and by_field["open_interest"].id in missing
    assert not any(d.value == 0 and any("funding" in i for i in d.inputs) for d in response.derived)
    assert by_field["mark_price"].provenance.synthetic is True


def test_stale_feed_scenario_flags_and_excludes_stale_values(tmp_path: Path) -> None:
    response = run(
        tmp_path,
        json.loads((REQUESTS / "01_btc_stage_demo.json").read_text(encoding="utf-8")),
        inference_mode=InferenceMode.OFF,
        fixture_overlays=(SCENARIOS / "stale-binance" / "sources",),
    )
    stale = [f for f in response.flags if f.kind == "stale"]
    assert any("binance" in " ".join(f.subject_ids) for f in stale)
    binance_entries = [e for g in response.comparisons for e in g.entries if e.venue.value == "binance"]
    assert binance_entries and all(not e.included_in_consensus for e in binance_entries)
    assert any(f.kind == "synthetic_data" for f in response.flags)


def test_source_disagreement_is_detected_against_robust_consensus(tmp_path: Path) -> None:
    response = run(
        tmp_path,
        json.loads((REQUESTS / "01_btc_stage_demo.json").read_text(encoding="utf-8")),
        inference_mode=InferenceMode.OFF,
        fixture_overlays=(SCENARIOS / "conflict-okx" / "sources",),
    )
    group = next(g for g in response.comparisons if g.id == "cmp:BTC:price_usd")
    mark = next(e for e in group.entries if e.venue.value == "okx" and e.field == "mark_price")
    assert mark.status == "conflict" and not mark.included_in_consensus
    assert mark.deviation_bps is not None and mark.deviation_bps > 150
    assert "excluded from consensus" in (mark.note or "")
    assert "outlier" in group.consensus_method
    assert all(abs(e.deviation_bps or 0) < 50 for e in group.entries if e.included_in_consensus)
    assert any(f.kind == "conflict" and mark.observation_id in f.subject_ids for f in response.flags)
    assert any(f.kind == "synthetic_data" for f in response.flags)


def test_malformed_contracts_degrade_to_missing_values(tmp_path: Path) -> None:
    def break_markets(data: Any) -> Any:
        for m in data["markets"]:
            m["yes_bid_dollars"] = "not-a-number"
            m["yes_ask_dollars"] = None
            m.pop("floor_strike", None)
        return data

    root = overlay(tmp_path / "overlay", "kalshi", "markets_KXBTCD_open", break_markets)
    response = run(
        tmp_path,
        {"assets": ["BTC"], "fields": ["odds", "settlement_rules"], "source_allowlist": ["kalshi"]},
        inference_mode=InferenceMode.OFF,
        fixture_overlays=(root,),
    )
    assert response.status in (ResultStatus.PARTIAL, ResultStatus.INSUFFICIENT_EVIDENCE)
    odds = [o for o in response.snapshot if o.venue.value == "kalshi" and o.field in ("yes_bid", "yes_ask")]
    assert all(o.value is None for o in odds)
    assert not any(t.strike == 0 for t in response.settlement)


def test_unavailable_inference_falls_back_deterministically_and_says_so(tmp_path: Path) -> None:
    response = run(
        tmp_path,
        {"question": "BTC funding on riverbit vs okx right now?"},
        inference_mode=InferenceMode.LIVE,
        provider=FailingProvider("rate_limited"),
    )
    assert response.intent.parsed_by == "deterministic_fallback"
    assert response.intent.assets == ["BTC"]
    assert response.narrative.text is None and response.narrative.source is InferenceSource.UNAVAILABLE
    assert any(n.code == "inference_unavailable" for n in response.notices)
    assert any(o.value is not None for o in response.snapshot), "data still flows without the model"


def test_no_matching_source_gives_an_explicit_insufficient_evidence_verdict(tmp_path: Path) -> None:
    response = run(
        tmp_path,
        {"assets": ["BTC"], "fields": ["price", "funding"], "source_allowlist": ["glasser"]},
        inference_mode=InferenceMode.OFF,
    )
    assert response.status is ResultStatus.INSUFFICIENT_EVIDENCE
    assert response.evidence.sufficient is False
    missing = " ".join(response.evidence.missing)
    assert "price" in missing and "funding" in missing


def test_fixture_mode_without_a_recording_reports_unavailable_not_invented(tmp_path: Path) -> None:
    response = run(
        tmp_path,
        {"instruments": [{"venue": "kalshi", "symbol": "KXBTCD-26JAN0117-T1"}], "fields": ["odds"]},
        inference_mode=InferenceMode.OFF,
    )
    kalshi = [s for s in response.sources if s.source == "kalshi"]
    assert kalshi and all(s.status is DataStatus.UNAVAILABLE for s in kalshi)
    assert all("no fixture recorded" in (s.error or "") for s in kalshi)
    assert not [o for o in response.snapshot if o.venue.value == "kalshi" and o.value is not None]
    inst = next(i for i in response.instruments if i.venue_symbol == "KXBTCD-26JAN0117-T1")
    assert inst.status == "unavailable"
