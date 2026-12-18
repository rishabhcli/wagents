"""Testnet routing: live sends are recorded; fixture mode replays them and never sends or reads secrets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from positionforge.execution import testnet_exec
from positionforge.execution.testnet import Ex1024TestnetClient
from snowbank_core.config import DataMode
from snowbank_core.runtime import RunContext
from snowbank_core.testing import fixed_clock, make_settings, mock_transport

pytestmark = pytest.mark.integration

KEY, SECRET = "EX1024_TESTNET_API_KEY", "EX1024_TESTNET_API_SECRET"
BODY = {
    "market": "BTC-USDC",
    "side": "buy",
    "type": "limit",
    "size": "0.0003",
    "leverage": 2,
    "timeInForce": "IOC",
    "clientOrderId": "pf-test-01",
    "price": "44737.98",
}
REJECTION = {
    "success": False,
    "error": {
        "code": "TRADE_INSUFFICIENT_MARGIN",
        "codeNum": 13002,
        "message": "Insufficient margin: 6.717407 required, 0.000000 available",
    },
}


class Recording(httpx.BaseTransport):
    def __init__(self, routes: dict[str, Any]) -> None:
        self.inner = mock_transport(routes)
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.inner.handle_request(request)


def _ctx(tmp_path: Path, mode: DataMode, *, record: bool = False) -> RunContext:
    settings = make_settings(tmp_path, data_mode=mode, record_fixtures=record)
    return RunContext.create(
        settings,
        product="positionforge",
        product_version="test",
        schema_version="positionforge.v1",
        package_root=tmp_path,
        clock=fixed_clock("2026-12-18T15:00:00Z"),
    )


def _never() -> Ex1024TestnetClient:
    raise AssertionError("no client may be created in this mode")


def test_order_key_ignores_the_book(tmp_path: Path) -> None:
    a = testnet_exec.order_key("16482e8c3a4d40b4c0f5c700aaaa", 1, "btc_perp_1024ex")
    assert a == "order:16482e8c3a4d40b4c0f5c700:01:btc_perp_1024ex"


def test_live_send_is_recorded_then_replayed_without_sending(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(KEY, "test-key-not-real")
    monkeypatch.setenv(SECRET, "test-secret-not-real")
    transport = Recording({"api-testnet-stable.1024ex.com/api/v1/perp/orders": (400, REJECTION)})
    live = _ctx(tmp_path, DataMode.LIVE, record=True)
    key = testnet_exec.order_key("ab" * 20, 1, "btc_perp_1024ex")

    def client() -> Ex1024TestnetClient:
        return Ex1024TestnetClient(live.settings, live.clock, transport=transport)

    result, how, sent = testnet_exec.send(live, client, key, "/api/v1/perp/orders", BODY, book_live=True)
    assert how == "sent" and sent == BODY and not result.ok and result.status_code == 400
    assert "TRADE_INSUFFICIENT_MARGIN" in (result.error or "")
    (request,) = transport.requests
    assert request.url.host == "api-testnet-stable.1024ex.com" and json.loads(request.content) == BODY
    recorded = list((tmp_path / "fixtures" / "sources" / testnet_exec.ORDERS_SOURCE).glob("*.json"))
    assert len(recorded) == 1
    text = recorded[0].read_text(encoding="utf-8")
    assert "test-secret-not-real" not in text and "test-key-not-real" not in text
    assert json.loads(text)["data"]["sent_body"] == BODY

    monkeypatch.delenv(KEY)
    monkeypatch.delenv(SECRET)
    replay = _ctx(tmp_path, DataMode.FIXTURE)
    again, how2, sent2 = testnet_exec.send(replay, _never, key, "/api/v1/perp/orders", {"price": "1"}, book_live=False)
    assert how2 == "replayed" and sent2 == BODY and again.error == result.error and again.status_code == 400
    assert len(transport.requests) == 1  # the replay sent nothing


def test_fixture_mode_without_a_recording_sends_nothing(tmp_path: Path) -> None:
    ctx = _ctx(tmp_path, DataMode.FIXTURE)
    result, how, sent = testnet_exec.send(ctx, _never, "order:x:01:y", "/api/v1/perp/orders", BODY, book_live=True)
    assert how == "not_sent" and sent is None and not result.ok and "nothing was sent" in (result.error or "")


@pytest.mark.failure
@pytest.mark.parametrize(
    ("mode", "live_book"), [(DataMode.CACHED, True), (DataMode.LIVE, False), (DataMode.AUTO, False)]
)
def test_no_send_against_a_book_that_is_not_live(tmp_path: Path, mode: DataMode, live_book: bool) -> None:
    ctx = _ctx(tmp_path, mode)
    result, how, _ = testnet_exec.send(ctx, _never, "order:x:01:y", "/api/v1/perp/orders", BODY, book_live=live_book)
    assert how == "not_sent" and "live order book" in (result.error or "")


def test_credentials_are_recorded_as_a_boolean_and_replayed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    replay = _ctx(tmp_path, DataMode.FIXTURE)
    assert testnet_exec.credentials_status(replay, "cd" * 20) == (False, "no recording (treated as absent)")
    monkeypatch.setenv(KEY, "test-key-not-real")
    monkeypatch.setenv(SECRET, "test-secret-not-real")
    live = _ctx(tmp_path, DataMode.LIVE, record=True)
    assert testnet_exec.credentials_status(live, "cd" * 20) == (True, "environment")
    files = list((tmp_path / "fixtures" / "sources" / testnet_exec.ORDERS_SOURCE).glob("credentials_*.json"))
    assert len(files) == 1 and json.loads(files[0].read_text())["data"] == {"present": True}
    assert "test-key-not-real" not in files[0].read_text()
    monkeypatch.delenv(KEY)
    monkeypatch.delenv(SECRET)
    assert testnet_exec.credentials_status(_ctx(tmp_path, DataMode.FIXTURE), "cd" * 20) == (
        True,
        "recorded at capture time",
    )
