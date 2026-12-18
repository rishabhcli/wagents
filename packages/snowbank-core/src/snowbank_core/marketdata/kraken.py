"""Kraken public REST (keyless): ticker and order-book depth.

Kraken names bitcoin XBT and dogecoin XDG; responses are keyed by Kraken's internal pair name
(``XXBTZUSD``, ``XETHZUSD``, ``SOLUSD``), which the parsers verify when given an asset. Errors come back
with HTTP 200 and a non-empty ``error`` list.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from snowbank_core.marketdata.base import MarketRequest, OrderBook, ParseError, levels, num, when

SOURCE = "kraken"
BASE = "https://api.kraken.com/0/public"
_KRAKEN_BASE = {"BTC": "XBT", "DOGE": "XDG"}


def pair(asset: str, quote: str = "USD") -> str:
    return f"{_KRAKEN_BASE.get(asset.upper(), asset.upper())}{quote.upper()}"


def ticker(pair_name: str) -> MarketRequest:
    return MarketRequest(SOURCE, f"ticker:{pair_name}", "GET", f"{BASE}/Ticker", params={"pair": pair_name})


def depth(pair_name: str, count: int = 100) -> MarketRequest:
    return MarketRequest(
        SOURCE, f"depth:{pair_name}:{count}", "GET", f"{BASE}/Depth", params={"pair": pair_name, "count": count}
    )


def _single(data: Any, asset: str | None = None) -> tuple[str, Any]:
    if not isinstance(data, dict):
        raise ParseError("Kraken response is not an object")
    if data.get("error"):
        raise ParseError(f"Kraken error: {data['error']}")
    result = data.get("result")
    if not isinstance(result, dict) or len(result) != 1:
        raise ParseError("Kraken result does not hold exactly one pair")
    key = next(iter(result))
    if asset:
        base = _KRAKEN_BASE.get(asset.upper(), asset.upper())
        if key not in {f"{base}USD", f"X{base}ZUSD", f"{base}ZUSD", f"X{base}USD"}:
            raise ParseError(f"Expected a Kraken {base}/USD pair, received {key}")
    return key, result[key]


def check(data: Any) -> None:
    """Raise when Kraken reports an error (for use before a payload is accepted)."""
    _single(data)


@dataclass(frozen=True)
class Ticker:
    pair_key: str
    ask: float | None
    bid: float | None
    last: float | None
    volume_24h: float | None  # base units, rolling 24 h (v[1])
    vwap_24h: float | None
    open: float | None  # today's opening price (UTC day)
    high_24h: float | None
    low_24h: float | None


def parse_ticker(data: Any, asset: str | None = None) -> Ticker:
    key, t = _single(data, asset)

    def first(field: str, i: int = 0) -> float | None:
        value = t.get(field)
        if isinstance(value, list) and len(value) > i:
            return num(value[i])
        return num(value)

    return Ticker(
        key, first("a"), first("b"), first("c"), first("v", 1), first("p", 1), first("o"), first("h", 1), first("l", 1)
    )


def parse_depth(data: Any, asset: str | None = None) -> tuple[str, OrderBook]:
    """Book with the latest level timestamp as its time (Kraken timestamps each level, not the book)."""
    key, d = _single(data, asset)
    bids, asks = d.get("bids") or [], d.get("asks") or []
    stamps = [r[2] for r in [*bids, *asks] if isinstance(r, list) and len(r) > 2]
    newest = max((s for s in (when(x) for x in stamps) if s is not None), default=None)
    return key, OrderBook(levels(bids, 0, 1, descending=True), levels(asks, 0, 1, descending=False), newest)
