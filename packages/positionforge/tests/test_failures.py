"""Failure modes and runtime routing: outages, malformed payloads, stale books, no model, testnet routing.

Live-mode runs here use the core ``mock_transport`` serving *recorded* venue payloads (or errors), so
the real adapter, pipeline and order-routing code paths execute without touching a network.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from positionforge.schemas import PositionForgeResponse
from positionforge.service import PositionForgeService
from snowbank_core.config import DataMode, InferenceMode
from snowbank_core.testing import FailingProvider, make_settings, mock_transport

pytestmark = pytest.mark.failure

PKG = Path(__file__).resolve().parents[1]
REQUESTS = PKG / "examples" / "requests"
OUTPUTS = PKG / "examples" / "outputs"
SOURCES = PKG / "fixtures" / "sources"


class Recording(httpx.BaseTransport):
    def __init__(self, routes: dict[str, Any]) -> None:
        self.inner = mock_transport(routes)
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.inner.handle_request(request)


def recorded_routes(*venues: str) -> dict[str, Any]:
    """URL -> recorded JSON for GET endpoints, most specific first (the mock matches substrings)."""
    routes: dict[str, Any] = {}
    for venue in venues:
        for path in (SOURCES / venue).glob("*.json"):
            rec = json.loads(path.read_text(encoding="utf-8"))
            if rec.get("endpoint", "").startswith("https://") and " " not in rec["endpoint"]:
                routes[rec["endpoint"]] = rec["data"]
    return dict(sorted(routes.items(), key=lambda kv: -len(kv[0])))


def captured_at(venue: str, name: str) -> datetime:
    rec = json.loads((SOURCES / venue / name).read_text(encoding="utf-8"))
    return datetime.fromisoformat(rec["captured_at"].replace("Z", "+00:00"))


def example(stem: str, **changes: Any) -> dict[str, Any]:
    payload = json.loads((REQUESTS / f"{stem}.json").read_text(encoding="utf-8"))
    payload.update(changes)
    return payload


def run(
    tmp_path: Path,
    payload: dict[str, Any],
    *,
    data: DataMode,
    inference: InferenceMode = InferenceMode.OFF,
    transport: httpx.BaseTransport | None = None,
    provider: Any = None,
) -> PositionForgeResponse:
    settings = make_settings(tmp_path, data_mode=data, inference_mode=inference)
    factory = (lambda _model: provider) if provider is not None else None
    service = PositionForgeService(settings, transport=transport, provider_factory=factory, audit=False)
    return service.run(payload)


def test_every_venue_timing_out_gives_insufficient_evidence(tmp_path: Path) -> None:
    transport = Recording({"https://": httpx.ConnectTimeout("simulated timeout")})
    r = run(tmp_path, example("low_liquidity_cap"), data=DataMode.LIVE, transport=transport)
    assert r.status.value == "insufficient_evidence" and r.decision == "no_position"
    assert not r.orders and not r.fills
    assert {n.code for n in r.notices} >= {"instrument_unavailable"}
    assert all(s.data_status.value == "unavailable" for s in r.instruments)


def test_reference_outage_falls_back_and_is_reported(tmp_path: Path) -> None:
    routes = {"data-api.binance.vision": httpx.ReadTimeout("simulated timeout"), **recorded_routes("1024ex_testnet")}
    as_of = captured_at("1024ex_testnet", "perp_BTC-USDC_orderbook.json") + timedelta(seconds=5)
    r = run(
        tmp_path, example("low_liquidity_cap", as_of=as_of.isoformat()), data=DataMode.LIVE, transport=Recording(routes)
    )
    codes = {n.code for n in r.notices}
    assert r.status.value == "partial"
    assert "reference_price_fallback" in codes or "volatility_unobserved" in codes
    ref = next(s for s in r.instruments if s.id == "btc_reference")
    assert ref.data_status.value == "unavailable"


def test_malformed_contract_payloads_do_not_crash(tmp_path: Path) -> None:
    routes = {
        "trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99/orderbook": {"orderbook_fp": "not-a-book"},
        "trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99": {"market": {"ticker": 7, "close_time": "soon"}},
        "trade-api/v2/series": {"series": None},
        **recorded_routes("binance"),
    }
    payload = example("event_contracts_only")
    payload["instruments"] = [i for i in payload["instruments"] if i["venue"] in ("kalshi", "binance")]
    payload["probability_views"] = [
        v for v in payload["probability_views"] if v["instrument_id"] == "kalshi_btc_44500_5pm"
    ]
    payload["allowed_venues"] = ["kalshi"]
    r = run(tmp_path, payload, data=DataMode.LIVE, transport=Recording(routes))
    kalshi = next(s for s in r.instruments if s.id == "kalshi_btc_44500_5pm")
    assert kalshi.data_status.value == "unavailable" or not kalshi.tradable or kalshi.terms is None
    assert r.decision in ("no_position", "rejected") and not r.fills


def test_stale_books_are_not_traded(tmp_path: Path) -> None:
    payload = example("low_liquidity_cap")
    as_of = datetime.fromisoformat(payload["as_of"].replace("Z", "+00:00")) + timedelta(hours=3)
    r = run(tmp_path, {**payload, "as_of": as_of.isoformat()}, data=DataMode.FIXTURE)
    assert "stale_book" in {n.code for n in r.notices}
    assert r.decision == "no_position" and not r.orders


def test_unavailable_model_keeps_the_deterministic_result(tmp_path: Path) -> None:
    provider = FailingProvider("throttled")
    r = run(
        tmp_path, example("low_liquidity_cap"), data=DataMode.FIXTURE, inference=InferenceMode.LIVE, provider=provider
    )
    committed = PositionForgeResponse.model_validate_json((OUTPUTS / "low_liquidity_cap.json").read_text())
    assert r.status.value == "partial" and r.narrative.source.value == "unavailable"
    assert "inference_unavailable" in {n.code for n in r.notices}
    assert [(a.instrument_id, a.size) for a in r.allocation] == [
        (a.instrument_id, a.size) for a in committed.allocation
    ]
    assert r.metrics is not None and committed.metrics is not None
    assert r.metrics.pnl.expected == pytest.approx(committed.metrics.pnl.expected)


def test_low_liquidity_and_excessive_drawdown_outcomes() -> None:
    low = PositionForgeResponse.model_validate_json((OUTPUTS / "low_liquidity_cap.json").read_text())
    (line,) = low.allocation
    assert "liquidity" in line.binding_constraints and line.size <= line.caps["liquidity"] + 1e-9
    dd = PositionForgeResponse.model_validate_json((OUTPUTS / "excessive_drawdown_rejected.json").read_text())
    assert dd.decision == "rejected" and not dd.fills
    assert any("largest compliant scale" in reason for reason in dd.rejection_reasons)
    assert all(o.execution_mode.value == "plan_only" for o in dd.orders)


def test_testnet_without_credentials_refuses_and_sends_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EX1024_TESTNET_API_KEY", raising=False)
    monkeypatch.delenv("EX1024_TESTNET_API_SECRET", raising=False)
    routes = recorded_routes("1024ex_testnet", "binance")
    transport = Recording(routes)
    as_of = captured_at("1024ex_testnet", "perp_BTC-USDC_orderbook.json") + timedelta(seconds=5)
    r = run(tmp_path, example("testnet_without_key", as_of=as_of.isoformat()), data=DataMode.LIVE, transport=transport)
    assert r.decision == "rejected" and r.rejection_reasons[0].startswith("REFUSED: testnet execution needs")
    assert all(req.method == "GET" for req in transport.requests)
    fallback = example("testnet_without_key", as_of=as_of.isoformat())
    fallback["execution"] = {**fallback["execution"], "allow_paper_fallback": True}
    r2 = run(tmp_path, fallback, data=DataMode.LIVE, transport=transport)
    assert r2.execution_mode.value == "paper" and "testnet_credentials_missing" in {n.code for n in r2.notices}
    assert all(req.method == "GET" for req in transport.requests)


def test_testnet_orders_reach_only_the_testnet_host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Runtime routing: with credentials, the 1024EX testnet order is the only network order; Kalshi is paper."""
    monkeypatch.setenv("EX1024_TESTNET_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EX1024_TESTNET_API_SECRET", "test-secret-not-real")
    reply = {
        "success": True,
        "data": {"orderId": "t-1", "status": "filled", "filledSize": "0.0003", "avgFillPrice": "44700.5"},
    }
    routes = {
        "https://api-testnet-stable.1024ex.com/api/v1/perp/orders": reply,
        **recorded_routes("1024ex_testnet", "kalshi", "binance"),
    }
    transport = Recording(routes)
    as_of = captured_at("kalshi", "orderbook_KXBTCD-26DEC1817-T44499.99.json") + timedelta(seconds=5)
    payload = example("testnet_order", as_of=as_of.isoformat())
    payload["instruments"].insert(
        1, {"id": "kalshi_btc_44500_5pm", "venue": "kalshi", "symbol": "KXBTCD-26DEC1817-T44499.99"}
    )
    payload["fixed_positions"].append({"instrument_id": "kalshi_btc_44500_5pm", "side": "no", "size": 5})
    payload["execution"] = {**payload["execution"], "max_quote_age_seconds": 3600}
    payload["limits"] = {**payload["limits"], "max_concentration_pct": 1.0, "max_position_pct": 1.0}
    r = run(tmp_path, payload, data=DataMode.LIVE, transport=transport)
    posts = [req for req in transport.requests if req.method != "GET"]
    assert [(p.url.host, p.url.path) for p in posts] == [("api-testnet-stable.1024ex.com", "/api/v1/perp/orders")]
    assert not any("mainnet" in str(req.url) for req in transport.requests)
    by_id = {o.instrument_id: o for o in r.orders}
    assert by_id["btc_perp_1024ex"].execution_mode.value == "testnet" and by_id["btc_perp_1024ex"].submission == "sent"
    assert by_id["kalshi_btc_44500_5pm"].execution_mode.value == "paper"
    assert by_id["kalshi_btc_44500_5pm"].submission == "simulated"
    testnet_fill = next(f for f in r.fills if f.instrument_id == "btc_perp_1024ex")
    assert testnet_fill.execution_mode.value == "testnet" and testnet_fill.price == pytest.approx(44700.5)
