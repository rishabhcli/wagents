"""Execution safety: the only places an order may go.

* Execution modes: ``paper`` and ``testnet``. Anything else raises :class:`ExecutionForbidden`.
* Network order submission is allowed only to hosts in :data:`ALLOWED_ORDER_HOSTS` (the 1024EX
  testnet). There is no mainnet order route anywhere in PositionForge.
* Riverbit, Kalshi, Polymarket and 1024EX mainnet positions are simulated (paper) against books
  observed from their public read-only APIs.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from snowbank_core.errors import ExecutionForbidden

ALLOWED_MODES = frozenset({"paper", "testnet"})
TESTNET_ORDER_HOST = "api-testnet-stable.1024ex.com"
ALLOWED_ORDER_HOSTS = frozenset({TESTNET_ORDER_HOST})
FORBIDDEN_MODE_WORDS = ("live", "real", "mainnet", "prod", "production")


def check_mode(mode: str) -> str:
    normalized = (mode or "").strip().lower()
    if normalized not in ALLOWED_MODES:
        hint = (
            " (real-money execution is not implemented)" if any(w in normalized for w in FORBIDDEN_MODE_WORDS) else ""
        )
        raise ExecutionForbidden(
            f"execution mode '{mode}' is not allowed{hint}; PositionForge executes only 'paper' or 'testnet'"
        )
    return normalized


def assert_order_url_allowed(url: str) -> None:
    """Refuse any order submission that does not target the 1024EX testnet over HTTPS."""
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_ORDER_HOSTS:
        raise ExecutionForbidden(
            f"order submission to '{parts.hostname or url}' is forbidden; only {sorted(ALLOWED_ORDER_HOSTS)} "
            "(1024EX testnet) may receive orders"
        )
