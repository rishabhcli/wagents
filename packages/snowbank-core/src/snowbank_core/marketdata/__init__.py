"""Keyless public market data shared by the Snowbank products.

Each source module offers pure **request builders** (returning :class:`MarketRequest`: method, URL,
query, body, headers and a stable ``resource`` key for gateways and fixtures) and **parsers** into
small typed models. Products fetch through their own gateway so every
value keeps its provenance, freshness and live/cached/fixture label.

Modules: :mod:`.hyperliquid` (also Riverbit's testnet API), :mod:`.deribit`, :mod:`.coinbase`,
:mod:`.kraken`, :mod:`.context` (CoinGecko, DefiLlama stablecoins, Fear & Greed), :mod:`.yahoo`,
:mod:`.edgar`, :mod:`.calendar` (NYSE 2026-2027 sessions) and :mod:`.stats`.

Products use :func:`.client.read` to validate data through their source gateway.
"""

from __future__ import annotations

from typing import Any

from snowbank_core.marketdata.base import (
    DEFAULT_HEADERS,
    USER_AGENT,
    MarketRequest,
    OrderBook,
    ParseError,
    num,
)

__all__ = ["DEFAULT_HEADERS", "USER_AGENT", "MarketRequest", "OrderBook", "ParseError", "fetch_json", "num"]


def fetch_json(request: MarketRequest, http: Any) -> tuple[Any, str]:
    """Run ``request`` with a :class:`snowbank_core.http.HttpFetcher`; returns (payload, sanitised URL).

    The request's projection, if any, is applied before the payload is returned.
    """
    if request.method == "POST":
        data, result = http.post_json(
            request.url, source=request.source, json_body=request.body, headers=request.headers
        )
    else:
        data, result = http.get_json(request.url, source=request.source, params=request.params, headers=request.headers)
    if request.project is not None:
        data = request.project(data)
    return data, result.url
