"""Shared pieces of the market-data layer: request descriptions, number and time parsing.

Everything here is pure. A :class:`MarketRequest` says *what* to fetch (method, URL, query, body,
headers) and gives it a stable ``resource`` key that product gateways use for caching and
fixtures; products decide *how* to fetch it. Parsers turn a raw payload into small typed models
and raise :class:`ParseError` when the payload does not have the documented shape, so a changed
API is reported instead of producing invented numbers.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlencode

from snowbank_core.timeutil import parse_timestamp

# A generic client name; never a person's name or email address.
USER_AGENT = "snowbank/1.0 (market research)"
DEFAULT_HEADERS: dict[str, str] = {"User-Agent": USER_AGENT, "Accept": "application/json"}


class ParseError(ValueError):
    """The payload does not have the documented shape."""


@dataclass(frozen=True)
class MarketRequest:
    """One read-only HTTP request against a public, keyless market-data API."""

    source: str
    resource: str  # stable key: same request -> same key, independent of the clock
    method: Literal["GET", "POST"]
    url: str
    params: dict[str, Any] | None = None
    body: Any = None
    headers: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_HEADERS))
    # Some public documents are megabytes long; ``project`` keeps only the part the parsers read and
    # says so in the payload (``_projection``), so a recording stays a faithful subset of the source.
    project: Callable[[Any], Any] | None = field(default=None, compare=False)
    note: str | None = None

    @property
    def endpoint(self) -> str:
        """URL with its query string (no secrets are ever part of these requests)."""
        if not self.params:
            return self.url
        return f"{self.url}?{urlencode(self.params)}"


def num(raw: Any) -> float | None:
    """Parse a venue number. None, '', NaN, booleans and non-numeric strings are missing, never 0."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int | float):
        return float(raw) if math.isfinite(raw) else None
    if isinstance(raw, str):
        text = raw.strip().replace(",", "")
        if not text:
            return None
        try:
            value = float(text)
        except ValueError:
            return None
        return value if math.isfinite(value) else None
    return None


def when(raw: Any) -> datetime | None:
    """Epoch seconds/ms/us/ns or ISO-8601 -> aware UTC datetime (None when absent or garbage)."""
    return parse_timestamp(raw)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ParseError(message)


def projection_marker(description: str) -> dict[str, str]:
    """The note a projected payload carries so nobody mistakes it for the full document."""
    return {"_projection": description}


@dataclass(frozen=True)
class OrderBook:
    """Price levels best-first: bids descending, asks ascending; (price, size in base units)."""

    bids: list[tuple[float, float]]
    asks: list[tuple[float, float]]
    time: datetime | None = None
    sequence: int | None = None

    @property
    def best_bid(self) -> float | None:
        return self.bids[0][0] if self.bids else None

    @property
    def best_ask(self) -> float | None:
        return self.asks[0][0] if self.asks else None


def levels(rows: Any, price_key: str | int, size_key: str | int, *, descending: bool) -> list[tuple[float, float]]:
    """Clean, sorted book side: levels with a missing or non-positive price or size are dropped."""
    out: list[tuple[float, float]] = []
    for row in rows or []:
        try:
            price, size = num(row[price_key]), num(row[size_key])
        except (KeyError, IndexError, TypeError):
            continue
        if price is not None and size is not None and price > 0 and size > 0:
            out.append((price, size))
    return sorted(out, key=lambda r: -r[0] if descending else r[0])
