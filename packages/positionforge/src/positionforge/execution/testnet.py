"""1024EX **testnet** order client (HMAC-SHA256), per https://www.1024ex.com/skills/raw/00-quickstart/sign-requests.md

    X-API-KEY:   the testnet API key
    X-TIMESTAMP: UTC milliseconds (must be within +/-30 s of the server clock)
    X-SIGNATURE: lowercase hex HMAC_SHA256(secret, X-TIMESTAMP || METHOD || PATH || BODY)

PATH excludes the query string; BODY is the exact bytes sent. The secret is used as raw ASCII bytes.
Credentials come only from ``EX1024_TESTNET_API_KEY`` / ``EX1024_TESTNET_API_SECRET`` via
``Settings.secret`` and are never logged. Every request URL is checked against the order-host
allowlist (testnet only) before it is sent.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass, field
from typing import Any

import httpx
from snowbank_core.config import Settings
from snowbank_core.errors import SnowbankError
from snowbank_core.redaction import redact_text
from snowbank_core.timeutil import Clock

from positionforge.execution.safety import TESTNET_ORDER_HOST, assert_order_url_allowed

BASE_URL = f"https://{TESTNET_ORDER_HOST}"
KEY_ENV = "EX1024_TESTNET_API_KEY"
SECRET_ENV = "EX1024_TESTNET_API_SECRET"  # noqa: S105 - env var name, not a secret


class TestnetUnavailable(SnowbankError):
    """Testnet execution cannot run (no credentials, or the venue refused)."""

    code = "testnet_unavailable"


def sign(secret: str, timestamp_ms: int | str, method: str, path: str, body: str | bytes) -> str:
    body_text = body.decode("utf-8") if isinstance(body, bytes) else body
    payload = f"{timestamp_ms}{method.upper()}{path}{body_text}"
    return hmac.new(secret.encode("ascii"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def compact_json(body: dict[str, Any]) -> str:
    return json.dumps(body, separators=(",", ":"), ensure_ascii=False)


def credentials_present(settings: Settings) -> bool:
    return settings.has_secret(KEY_ENV) and settings.has_secret(SECRET_ENV)


@dataclass
class SubmitResult:
    ok: bool
    status_code: int
    venue_order_id: str | None
    status: str | None
    filled: float | None
    error: str | None
    request_id: str | None
    avg_price: float | None = None
    raw: dict[str, Any] = field(default_factory=dict)  # the venue's JSON reply (never contains secrets)


def _num(value: Any) -> float | None:
    try:
        return float(value) if value is not None and value != "" else None
    except (TypeError, ValueError):
        return None


def parse_submit(status_code: int, data: dict[str, Any]) -> SubmitResult:
    """Interpret a 1024EX order reply (live or replayed from a recording)."""
    meta = data.get("meta") or {}
    if status_code >= 400 or data.get("success") is False or status_code == 0:
        err = data.get("error") or {}
        message = redact_text(f"{err.get('code')}: {err.get('message')}") if err else f"HTTP {status_code}"
        return SubmitResult(False, status_code, None, None, None, message, meta.get("requestId"), raw=data)
    d = data.get("data") or {}
    filled = _num(d.get("filledSize", d.get("filledQty", d.get("filledAmount"))))
    return SubmitResult(
        ok=True,
        status_code=status_code,
        venue_order_id=str(d.get("orderId")) if d.get("orderId") is not None else None,
        status=str(d.get("status")) if d.get("status") is not None else None,
        filled=filled,
        error=str(d.get("rejectReason")) if d.get("rejectReason") else None,
        request_id=meta.get("requestId"),
        avg_price=_num(d.get("avgFillPrice", d.get("avgPrice"))),
        raw=data,
    )


class Ex1024TestnetClient:
    """Signed client for the 1024EX testnet. Every request is checked against the testnet allowlist."""

    def __init__(self, settings: Settings, clock: Clock, *, transport: httpx.BaseTransport | None = None) -> None:
        key = settings.secret(KEY_ENV)
        secret = settings.secret(SECRET_ENV)
        if key is None or secret is None:
            raise TestnetUnavailable(
                f"1024EX testnet credentials are not configured ({KEY_ENV} / {SECRET_ENV} missing)"
            )
        self._key = key
        self._secret = secret
        self._clock = clock
        self._last_ts = 0
        self._client = httpx.Client(timeout=settings.http_timeout_s, transport=transport)

    def close(self) -> None:
        self._client.close()

    def _headers(self, method: str, path: str, body: str) -> dict[str, str]:
        # each signature is accepted once: never reuse a timestamp
        ts = max(int(self._clock.now().timestamp() * 1000), self._last_ts + 1)
        self._last_ts = ts
        headers = {
            "X-API-KEY": self._key.get_secret_value(),
            "X-TIMESTAMP": str(ts),
            "X-SIGNATURE": sign(self._secret.get_secret_value(), ts, method, path, body),
        }
        if body:
            headers["Content-Type"] = "application/json"
        return headers

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        """Signed request to the testnet host only. Returns (HTTP status, JSON reply); 0 on network error."""
        url = BASE_URL + path
        assert_order_url_allowed(url)
        raw = compact_json(body) if body is not None else ""
        try:
            resp = self._client.request(
                method, url, content=raw.encode("utf-8") if raw else None, headers=self._headers(method, path, raw)
            )
        except httpx.HTTPError as exc:
            return 0, {"success": False, "error": {"code": "NETWORK", "message": type(exc).__name__}}
        try:
            data = resp.json()
        except ValueError:
            data = {}
        return resp.status_code, data if isinstance(data, dict) else {"data": data}

    def get(self, path: str) -> tuple[int, dict[str, Any]]:
        return self.request("GET", path)

    def submit(self, path: str, body: dict[str, Any]) -> SubmitResult:
        status, data = self.request("POST", path, body)
        return parse_submit(status, data)

    def faucet_claim(self, amount_usdc: float | None, client_request_id: str) -> tuple[int, dict[str, Any]]:
        """Claim free testnet USDC into this key's own account (documented testnet-only route)."""
        body: dict[str, Any] = {"clientRequestId": client_request_id[:64]}
        if amount_usdc is not None:
            body["amountE6"] = str(round(amount_usdc * 1_000_000))
        return self.request("POST", "/api/v1/testnet/faucet/claim", body)


def perp_order_body(
    *,
    market: str,
    side: str,
    order_type: str,
    price: float | None,
    size: float,
    leverage: int,
    client_order_id: str,
    time_in_force: str,
    reduce_only: bool = False,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "market": market,
        "side": "buy" if side in ("buy", "long") else "sell",
        "type": order_type,
        "size": f"{size:.8f}".rstrip("0").rstrip("."),
        "leverage": leverage,
        "timeInForce": time_in_force,
        "clientOrderId": client_order_id,
    }
    if order_type == "limit" and price is not None:
        body["price"] = f"{price:.8f}".rstrip("0").rstrip(".")
    if reduce_only:
        body["reduceOnly"] = True
    return body


TIF_CODES = {"GTC": 0, "GTD": 1, "IOC": 2, "FOK": 3}


def prediction_order_body(
    *,
    market_id: str,
    outcome_index: int,
    price: float,
    amount: int,
    client_order_id: str,
    time_in_force: str,
    buy: bool = True,
) -> dict[str, Any]:
    price_e6 = round(price * 1000) * 1000  # 0.1 cent grid, multiple of 1000
    price_e6 = max(1000, min(999000, price_e6))
    return {
        "marketId": int(market_id),
        "side": 0 if buy else 1,
        "outcomeIndex": outcome_index,
        "priceE6": price_e6,
        "amount": int(amount),
        "orderType": TIF_CODES.get(time_in_force, 2),
        "execType": "limit",
        "clientOrderId": client_order_id,
    }
