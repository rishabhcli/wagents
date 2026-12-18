"""Failure-mode tests: missing inference, provider errors, timeouts, missing evidence, unknown or mismatched
markets, unsupported mechanisms, no demonstrated skill, and the paid-source guards."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from snowbank_core.config import DataMode, InferenceMode
from snowbank_core.inference.base import LLMProvider
from snowbank_core.schemas import InferenceSource, ResultStatus
from snowbank_core.sources import DataStatus
from snowbank_core.testing import FailingProvider, make_settings, mock_transport
from thesislab import adapters as ad
from thesislab.adapters.glasser import glasser_news
from thesislab.schemas import ThesisResponse
from thesislab.service import ThesisLabService
from tl_helpers import load_request

pytestmark = pytest.mark.failure


def run(tmp_path: Path, payload: dict[str, Any], **settings: Any) -> ThesisResponse:
    service = ThesisLabService(make_settings(tmp_path, **settings), audit=False)
    return service.run(payload)


def family(resp: ThesisResponse, name: str) -> Any:
    return next(f for f in resp.signal_families if f.family == name)


def check(resp: ThesisResponse, name: str) -> Any:
    return next(c for c in resp.decision.checks if c.name == name)


# --------------------------------------------------------------------------- inference failures
def test_inference_off_keeps_the_numbers_and_withholds_prose(tmp_path: Path) -> None:
    resp = run(tmp_path, load_request("btc_threshold_kalshi"), inference_mode=InferenceMode.OFF)
    assert resp.probability is not None and resp.probability.lower < resp.probability.upper
    assert resp.narrative.text is None and resp.narrative.source is InferenceSource.UNAVAILABLE
    assert resp.evidence == []
    assert "structural checks only" in check(resp, "same_event").detail
    assert resp.status is ResultStatus.PARTIAL
    assert resp.decision.action == "no_position"


def test_provider_errors_degrade_to_unavailable(tmp_path: Path) -> None:
    provider = FailingProvider("rate_limited")

    def factory(_model_id: str | None) -> LLMProvider:
        return provider

    service = ThesisLabService(
        make_settings(tmp_path, inference_mode=InferenceMode.LIVE, inference_max_retries=0),
        provider_factory=factory,
        audit=False,
    )
    resp = service.run(load_request("macro_cpi_kalshi"))
    assert provider.calls >= 2  # framing and at least one extraction were attempted
    sources = {c.source for c in resp.metadata.inference.calls}
    assert sources == {InferenceSource.UNAVAILABLE}
    assert all(c.error for c in resp.metadata.inference.calls)
    assert resp.probability is not None  # deterministic families still produce a range
    assert resp.narrative.text is None
    assert any(n.code == "extraction_unavailable" for n in resp.notices)


def test_http_timeouts_are_reported_not_hidden(tmp_path: Path) -> None:
    transport = mock_transport({"kalshi.com": httpx.ReadTimeout("simulated timeout")})
    service = ThesisLabService(make_settings(tmp_path, data_mode=DataMode.LIVE), transport=transport, audit=False)
    ctx = service.new_context(None)
    try:
        snap = ad.kalshi_market(ctx, "KXCPI-26DEC-T-0.1")
    finally:
        ctx.close()
    assert snap.payload.status is DataStatus.UNAVAILABLE
    assert snap.payload.error and "timeout" in snap.payload.error.lower()
    assert snap.yes_bid is None and snap.yes_ask is None


# --------------------------------------------------------------------------- evidence and markets
def test_insufficient_evidence_returns_no_probability_and_no_position(tmp_path: Path) -> None:
    resp = run(tmp_path, load_request("insufficient_evidence_testnet_token"))
    assert resp.status is ResultStatus.INSUFFICIENT_EVIDENCE
    assert resp.probability is None and resp.forecast_record is None
    assert resp.decision.action == "no_position" and resp.decision.contracts == 0
    assert resp.narrative.grounding == "not_applicable"
    assert not (tmp_path / ".snowbank" / "thesislab" / "forecasts.jsonl").exists()


def test_unknown_market_blocks_the_paper_decision(tmp_path: Path) -> None:
    payload = load_request("btc_threshold_kalshi")
    payload["sources"]["markets"][0]["market_id"] = "KXBTCD-NOT-RECORDED"
    payload["decision"]["market"]["market_id"] = "KXBTCD-NOT-RECORDED"
    resp = run(tmp_path, payload, inference_mode=InferenceMode.OFF)
    assert family(resp, "prediction_market").status == "unavailable"
    assert resp.decision.action == "no_position"
    assert any("unavailable" in r for r in resp.decision.reasons)
    assert any(s.source == "kalshi" and s.status is DataStatus.UNAVAILABLE for s in resp.sources)


def test_a_market_on_a_different_date_is_context_only(tmp_path: Path) -> None:
    resp = run(tmp_path, load_request("energy_natgas_weather"))
    pm = family(resp, "prediction_market")
    assert pm.status == "unavailable" and "different time" in (pm.reason or "")
    same = check(resp, "same_event")
    assert not same.passed and "2026-12-31" in same.detail
    assert resp.decision.action == "no_position"
    assert resp.market_comparison is not None and resp.market_comparison.market.same_event is False
    assert not any("yes_bid" in i.metric or "yes_ask" in i.metric for i in resp.invalidation_conditions)


def test_physical_family_refuses_unsupported_mechanisms(tmp_path: Path) -> None:
    payload = load_request("btc_threshold_kalshi")
    payload["sources"]["families"].append("physical")
    payload["context"]["physical_system"] = "bitcoin mining electricity demand"
    resp = run(tmp_path, payload, inference_mode=InferenceMode.OFF)
    phys = family(resp, "physical_constraints")
    assert phys.status == "not_applicable" and "natural-gas" in (phys.reason or "")
    assert phys.log_likelihood_ratio is None


def test_no_demonstrated_skill_means_no_trade_against_the_market(tmp_path: Path) -> None:
    # without the market estimator the model disagrees with the Kalshi price, but its walk-forward advantage
    # over the base rate is within noise, so ThesisLab reports the disagreement and does not trade on it
    resp = run(tmp_path, load_request("btc_threshold_ablation"))
    skill = check(resp, "demonstrated_skill")
    assert not skill.passed and "not significant" in skill.detail
    assert resp.decision.action == "no_position"
    assert resp.market_comparison is not None
    assert resp.walk_forward and not any(w.skill_significant for w in resp.walk_forward)


def test_stale_official_prints_are_flagged(tmp_path: Path) -> None:
    resp = run(tmp_path, load_request("energy_natgas_weather"))
    stale = [n for n in resp.notices if n.code == "stale_price"]
    assert stale and "NG.RNGWHHD.D" in stale[0].message


# --------------------------------------------------------------------------- paid source guards
def _glasser_service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, routes: dict[str, Any]) -> ThesisLabService:
    monkeypatch.setenv("GLASSER_API_KEY", "test-placeholder-not-a-real-key")
    monkeypatch.setenv("SNOWBANK_GLASSER_ALLOW_RUNS", "1")
    return ThesisLabService(
        make_settings(tmp_path, data_mode=DataMode.LIVE), transport=mock_transport(routes), audit=False
    )


def test_glasser_refuses_runs_once_the_budget_is_spent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _glasser_service(tmp_path, monkeypatch, {"glasser.ai": RuntimeError("network must not be used")})
    ledger = service.settings.home / "thesislab" / "glasser_spend.json"
    ledger.parent.mkdir(parents=True)
    ledger.write_text(json.dumps({"runs": [{"run_id": "r", "charge_usd": 0.24, "query": "q"}]}), encoding="utf-8")
    ctx = service.new_context(None)
    try:
        docs, payload = glasser_news(ctx, "natural gas")
    finally:
        ctx.close()
    assert docs == [] and payload.status is DataStatus.UNAVAILABLE
    assert payload.error and "budget" in payload.error and "network must not be used" not in payload.error


def test_glasser_refuses_a_price_above_the_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    routes = {
        "/v1/endpoints/inspect": {"price": {"rule": {"type": "flat", "amount_usd": "0.10"}}},
        "/v1/runs": RuntimeError("paid run attempted"),
    }
    service = _glasser_service(tmp_path, monkeypatch, routes)
    ctx = service.new_context(None)
    try:
        docs, payload = glasser_news(ctx, "natural gas")
    finally:
        ctx.close()
    assert docs == [] and payload.status is DataStatus.UNAVAILABLE
    assert payload.error and "above the $0.05 cap" in payload.error
    assert not (service.settings.home / "thesislab" / "glasser_spend.json").exists()


def test_glasser_is_off_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GLASSER_API_KEY", "test-placeholder-not-a-real-key")
    monkeypatch.delenv("SNOWBANK_GLASSER_ALLOW_RUNS", raising=False)
    service = ThesisLabService(
        make_settings(tmp_path, data_mode=DataMode.LIVE),
        transport=mock_transport({"glasser.ai": RuntimeError("network must not be used")}),
        audit=False,
    )
    ctx = service.new_context(None)
    try:
        _, payload = glasser_news(ctx, "natural gas")
    finally:
        ctx.close()
    assert payload.status is DataStatus.UNAVAILABLE and payload.error and "ALLOW_RUNS" in payload.error
