"""Operator commands for the 1024EX **testnet** account behind EX1024_TESTNET_API_KEY.

    positionforge testnet status                 # verify HMAC auth, permissions, balance, faucet allowance
    positionforge testnet faucet [--amount USDC] # claim free testnet USDC (documented testnet-only route)

Every request goes through :class:`Ex1024TestnetClient`, which signs it and refuses any host other
than the 1024EX testnet. Output never includes the key, the secret, account ids or wallet addresses.
"""

from __future__ import annotations

from typing import Any

from snowbank_core.config import Settings
from snowbank_core.timeutil import Clock, SystemClock

from positionforge.execution.safety import TESTNET_ORDER_HOST
from positionforge.execution.testnet import Ex1024TestnetClient

INTROSPECT = "/api/v1/accounts/me/api-key/introspect"
OVERVIEW = "/api/v1/accounts/me/overview"
FAUCET_STATUS = "/api/v1/testnet/faucet/status"


def _usdc(e6: Any) -> float | None:
    try:
        return int(str(e6)) / 1_000_000 if e6 not in (None, "") else None
    except ValueError:
        return None


def _error(reply: dict[str, Any]) -> str | None:
    err = reply.get("error")
    if isinstance(err, dict) and (err.get("code") or err.get("message")):
        return f"{err.get('code')}: {err.get('message')}"
    return None


def status(settings: Settings, clock: Clock | None = None) -> dict[str, Any]:
    client = Ex1024TestnetClient(settings, clock or SystemClock())
    try:
        code_i, intro = client.get(INTROSPECT)
        code_o, over = client.get(OVERVIEW)
        code_f, faucet = client.get(FAUCET_STATUS)
    finally:
        client.close()
    perms = (intro.get("data") or {}).get("permissions") or {}
    o = over.get("data") or {}
    f = faucet.get("data") or {}
    return {
        "host": TESTNET_ORDER_HOST,
        "auth": {
            "http_status": code_i,
            "valid": bool((intro.get("data") or {}).get("valid")),
            "can_read": perms.get("canRead"),
            "can_trade": perms.get("canTrade"),
            "can_withdraw": perms.get("canWithdraw"),
            "allowed_markets": perms.get("allowedMarkets"),
            "error": _error(intro),
        },
        "balance": {
            "http_status": code_o,
            "available_usdc": o.get("availableBalance"),
            "balance_usdc": o.get("balance"),
            "total_equity_usdc": o.get("totalEquity"),
            "error": _error(over),
        },
        "faucet": {
            "http_status": code_f,
            "can_claim": f.get("canClaim"),
            "blocked_reason": f.get("blockedReason"),
            "next_claim_in_seconds": f.get("nextClaimInSeconds"),
            "default_claim_usdc": _usdc(f.get("defaultClaimE6")),
            "max_per_claim_usdc": _usdc(f.get("maxPerClaimE6")),
            "window_remaining_usdc": _usdc(f.get("windowRemainingE6")),
            "error": _error(faucet),
        },
    }


def faucet(
    settings: Settings, amount_usdc: float | None, client_request_id: str, clock: Clock | None = None
) -> dict[str, Any]:
    client = Ex1024TestnetClient(settings, clock or SystemClock())
    try:
        code, reply = client.faucet_claim(amount_usdc, client_request_id)
    finally:
        client.close()
    d = reply.get("data") or {}
    return {
        "host": TESTNET_ORDER_HOST,
        "http_status": code,
        "ok": 200 <= code < 300 and reply.get("success") is not False,
        "minted_usdc": _usdc(d.get("amountE6")),
        "idempotent_replay": d.get("idempotentReplay"),
        "next_claim_in_seconds": d.get("nextClaimInSeconds"),
        "note": d.get("note"),
        "error": _error(reply),
    }
