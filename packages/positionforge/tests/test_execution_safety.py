"""Execution safety: paper/testnet only, testnet-only order host, HMAC signing per the 1024EX scheme.

No test here sends anything over a network: order submission is exercised against the core
``mock_transport`` and every request it receives is inspected.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from positionforge.execution import testnet
from positionforge.execution.safety import ALLOWED_ORDER_HOSTS, assert_order_url_allowed, check_mode
from positionforge.execution.testnet import (
    Ex1024TestnetClient,
    compact_json,
    perp_order_body,
    prediction_order_body,
    sign,
)
from positionforge.execution.testnet import TestnetUnavailable as Unavailable
from snowbank_core.errors import ExecutionForbidden
from snowbank_core.testing import fixed_clock, make_settings, mock_transport

pytestmark = [pytest.mark.unit]

SRC = Path(__file__).resolve().parents[1] / "src" / "positionforge"
KEY, SECRET = "EX1024_TESTNET_API_KEY", "EX1024_TESTNET_API_SECRET"


class Recording(httpx.BaseTransport):
    """Wraps the core mock transport and keeps every request it receives."""

    def __init__(self, routes: dict[str, Any]) -> None:
        self.inner = mock_transport(routes)
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.inner.handle_request(request)


@pytest.mark.parametrize("mode", ["paper", "testnet", " PAPER ", "Testnet"])
def test_paper_and_testnet_modes_are_allowed(mode: str) -> None:
    assert check_mode(mode) in {"paper", "testnet"}


@pytest.mark.failure
@pytest.mark.parametrize("mode", ["live", "mainnet", "real", "production", "prod", "", "sim", "paper-live"])
def test_every_other_mode_raises_execution_forbidden(mode: str) -> None:
    with pytest.raises(ExecutionForbidden) as exc:
        check_mode(mode)
    if mode in {"live", "mainnet", "real", "production", "prod", "paper-live"}:
        assert "real-money execution is not implemented" in str(exc.value)


def test_order_host_allowlist_is_the_1024ex_testnet_only() -> None:
    assert frozenset({"api-testnet-stable.1024ex.com"}) == ALLOWED_ORDER_HOSTS
    assert_order_url_allowed("https://api-testnet-stable.1024ex.com/api/v1/perp/orders")


@pytest.mark.failure
@pytest.mark.parametrize(
    "url",
    [
        "https://api-mainnet.1024ex.com/api/v1/perp/orders",
        "https://api-mainnet.1024ex.com/api/v1/prediction/orders",
        "http://api-testnet-stable.1024ex.com/api/v1/perp/orders",
        "https://api-testnet-stable.1024ex.com.attacker.example/api/v1/perp/orders",
        "https://attacker.example/?h=api-testnet-stable.1024ex.com",
        "https://pre-api.riverbit.io/exchange",
        "https://api.elections.kalshi.com/trade-api/v2/portfolio/orders",
        "https://clob.polymarket.com/order",
        "wss://api-testnet-stable.1024ex.com/ws",
    ],
)
def test_order_submission_anywhere_else_is_forbidden(url: str) -> None:
    with pytest.raises(ExecutionForbidden):
        assert_order_url_allowed(url)


def test_hmac_signature_known_answer_vectors() -> None:
    # Vectors from the documented scheme: HMAC_SHA256(secret, TIMESTAMP || METHOD || PATH || BODY), hex.
    assert sign("my_secret_key", 1735084800000, "GET", "/api/v1/perp/markets", "") == (
        "215b741326540c060ce5dead77933dca7d6f528ae78faa17f71d12c6b1bb7474"
    )
    body = '{"market":"BTC-USDC","side":"buy","type":"limit","price":"95000","size":"0.1"}'
    assert sign("my_secret_key", "1735084800000", "post", "/api/v1/perp/orders", body.encode()) == (
        "c7e2ef2926b9b7d247cf0736e68150b9aff657b14dc7471cfda4bb8aa482fc53"
    )
    assert compact_json({"a": 1, "b": "x"}) == '{"a":1,"b":"x"}'


def test_order_bodies_follow_the_venue_formats() -> None:
    perp = perp_order_body(
        market="BTC-USDC",
        side="long",
        order_type="limit",
        price=44365.3951,
        size=0.0123,
        leverage=2,
        client_order_id="pf-1",
        time_in_force="IOC",
    )
    assert perp == {
        "market": "BTC-USDC",
        "side": "buy",
        "type": "limit",
        "size": "0.0123",
        "leverage": 2,
        "timeInForce": "IOC",
        "clientOrderId": "pf-1",
        "price": "44365.3951",
    }
    pred = prediction_order_body(
        market_id="990160426", outcome_index=1, price=0.4567, amount=12, client_order_id="pf-2", time_in_force="IOC"
    )
    assert pred["priceE6"] == 457000 and pred["priceE6"] % 1000 == 0 and pred["orderType"] == 2
    assert (
        prediction_order_body(
            market_id="1", outcome_index=0, price=0.0001, amount=1, client_order_id="x", time_in_force="GTC"
        )["priceE6"]
        == 1000
    )


@pytest.mark.failure
def test_testnet_client_refuses_without_credentials(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(KEY, raising=False)
    monkeypatch.delenv(SECRET, raising=False)
    with pytest.raises(Unavailable, match="credentials are not configured"):
        Ex1024TestnetClient(make_settings(tmp_path), fixed_clock("2026-12-18T12:00:00Z"))


def test_testnet_client_signs_and_sends_only_to_the_testnet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(KEY, "test-key-not-real")
    monkeypatch.setenv(SECRET, "test-secret-not-real")
    transport = Recording(
        {
            "api-testnet-stable.1024ex.com/api/v1/perp/orders": {
                "success": True,
                "data": {"orderId": 77, "status": "FILLED", "filledQty": "0.01"},
                "meta": {"requestId": "r1"},
            }
        }
    )
    clock = fixed_clock("2026-12-18T12:00:00Z")
    client = Ex1024TestnetClient(make_settings(tmp_path), clock, transport=transport)
    body = perp_order_body(
        market="BTC-USDC",
        side="buy",
        order_type="limit",
        price=44000.0,
        size=0.01,
        leverage=2,
        client_order_id="pf-test",
        time_in_force="IOC",
    )
    result = client.submit("/api/v1/perp/orders", body)
    client.close()
    assert result.ok and result.venue_order_id == "77" and result.filled == pytest.approx(0.01)
    (request,) = transport.requests
    assert request.method == "POST" and request.url.host == "api-testnet-stable.1024ex.com"
    assert request.url.scheme == "https" and request.url.path == "/api/v1/perp/orders"
    ts = request.headers["X-TIMESTAMP"]
    assert abs(int(ts) - int(datetime(2026, 12, 18, 12, tzinfo=UTC).timestamp() * 1000)) <= 30_000
    assert request.headers["X-API-KEY"] == "test-key-not-real"
    expected = sign("test-secret-not-real", ts, "POST", "/api/v1/perp/orders", request.content)
    assert request.headers["X-SIGNATURE"] == expected


@pytest.mark.failure
def test_testnet_client_cannot_be_repointed_at_mainnet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(KEY, "test-key-not-real")
    monkeypatch.setenv(SECRET, "test-secret-not-real")
    monkeypatch.setattr(testnet, "BASE_URL", "https://api-mainnet.1024ex.com")
    transport = Recording({})
    client = Ex1024TestnetClient(make_settings(tmp_path), fixed_clock("2026-12-18T12:00:00Z"), transport=transport)
    with pytest.raises(ExecutionForbidden):
        client.submit("/api/v1/perp/orders", {"market": "BTC-USDC"})
    client.close()
    assert transport.requests == []  # refused before anything was sent


@pytest.mark.failure
def test_venue_errors_are_reported_without_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(KEY, "test-key-not-real")
    monkeypatch.setenv(SECRET, "test-secret-not-real")
    transport = Recording(
        {"/api/v1/perp/orders": (401, {"success": False, "error": {"code": "AUTH", "message": "bad sig"}})}
    )
    client = Ex1024TestnetClient(make_settings(tmp_path), fixed_clock("2026-12-18T12:00:00Z"), transport=transport)
    result = client.submit("/api/v1/perp/orders", {"market": "BTC-USDC"})
    client.close()
    assert not result.ok and result.status_code == 401 and "bad sig" in (result.error or "")
    assert "test-secret-not-real" not in (result.error or "")


def test_no_source_file_has_another_order_route() -> None:
    """Static guard: the only network POSTs are Riverbit's read-only /info and the testnet order client."""
    posts: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"\.(post|post_json|put|patch|delete|request)\(", text):
            posts.append(f"{path.relative_to(SRC)}:{text[: match.start()].count(chr(10)) + 1}")
        for url in re.findall(r"https?://[^\s\"'`)]+", text):
            if re.search(r"/(orders?|exchange|portfolio)(\b|/)", url):
                assert "api-testnet-stable.1024ex.com" in url, f"order-like URL outside the testnet: {url} in {path}"
    files = {p.split(":")[0] for p in posts}
    assert files == {"adapters/riverbit.py", "execution/testnet.py", "execution/testnet_exec.py"}, posts
    # testnet_exec only calls the signed, allowlisted Ex1024TestnetClient; it has no HTTP client of its own
    routed = (SRC / "execution" / "testnet_exec.py").read_text(encoding="utf-8")
    assert "import httpx" not in routed and "client().request(" in routed
    client_src = (SRC / "execution" / "testnet.py").read_text(encoding="utf-8")
    assert client_src.count("self._client.request(") == 1
    assert "assert_order_url_allowed(url)" in client_src.split("self._client.request(")[0].rsplit("def request", 1)[1]
    riverbit = (SRC / "adapters" / "riverbit.py").read_text(encoding="utf-8")
    assert 'INFO_URL = "https://pre-api.riverbit.io/info"' in riverbit
    assert "/exchange" not in riverbit
