"""Coinbase Exchange public market data (keyless): product listing, tickers, level-2 books."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from snowbank_core.marketdata.base import (
    MarketRequest,
    OrderBook,
    ParseError,
    levels,
    num,
    projection_marker,
    require,
    when,
)

SOURCE = "coinbase"
BASE = "https://api.exchange.coinbase.com"
BOOK_DEPTH = 100


def product_id(asset: str, quote: str = "USD") -> str:
    return f"{asset.upper()}-{quote.upper()}"


def products() -> MarketRequest:
    return MarketRequest(SOURCE, "products", "GET", f"{BASE}/products", project=project_products)


def ticker(product: str) -> MarketRequest:
    return MarketRequest(SOURCE, f"ticker:{product}", "GET", f"{BASE}/products/{product}/ticker")


def book(product: str, depth: int = BOOK_DEPTH) -> MarketRequest:
    """Aggregated level-2 book; the full book can be ~450 KB, so it is projected to ``depth`` levels a side."""

    def project(data: Any) -> Any:
        return project_book(data, depth)

    return MarketRequest(
        SOURCE,
        f"book:{product}:l2:{depth}",
        "GET",
        f"{BASE}/products/{product}/book",
        params={"level": 2},
        project=project,
    )


def project_products(data: Any) -> Any:
    if not isinstance(data, list):
        return data
    keep = ("id", "base_currency", "quote_currency", "status", "trading_disabled")
    rows = [{k: p.get(k) for k in keep} for p in data if isinstance(p, dict)]
    return {
        "products": sorted(rows, key=lambda p: str(p.get("id"))),
        **projection_marker(f"fields {list(keep)} of every product; other fields dropped"),
    }


def project_book(data: Any, depth: int) -> Any:
    if not isinstance(data, dict):
        return data
    return {
        **{k: v for k, v in data.items() if k not in ("bids", "asks")},
        "bids": (data.get("bids") or [])[:depth],
        "asks": (data.get("asks") or [])[:depth],
        **projection_marker(f"best {depth} aggregated levels per side; deeper levels dropped"),
    }


@dataclass(frozen=True)
class Product:
    id: str
    base: str
    quote: str
    online: bool


def parse_products(data: Any) -> dict[str, Product]:
    rows = data.get("products") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise ParseError("products is not a list")
    out = {}
    for p in rows:
        if isinstance(p, dict) and p.get("id"):
            online = p.get("status") == "online" and not p.get("trading_disabled")
            out[str(p["id"])] = Product(str(p["id"]), str(p.get("base_currency")), str(p.get("quote_currency")), online)
    return out


@dataclass(frozen=True)
class Ticker:
    price: float | None
    bid: float | None
    ask: float | None
    volume_24h: float | None  # base units, rolling 24 h
    time: datetime | None


def parse_ticker(data: Any) -> Ticker:
    require(isinstance(data, dict) and ("price" in data or "bid" in data), "Coinbase ticker has no price")
    return Ticker(
        num(data.get("price")),
        num(data.get("bid")),
        num(data.get("ask")),
        num(data.get("volume")),
        when(data.get("time")),
    )


def parse_book(data: Any) -> OrderBook:
    require(isinstance(data, dict) and "bids" in data and "asks" in data, "Coinbase book has no bids/asks")
    seq = data.get("sequence")
    return OrderBook(
        bids=levels(data.get("bids"), 0, 1, descending=True),
        asks=levels(data.get("asks"), 0, 1, descending=False),
        time=when(data.get("time")),
        sequence=int(seq) if isinstance(seq, int) else None,
    )
