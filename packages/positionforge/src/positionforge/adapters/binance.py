"""Binance reference prices via the official public mirror ``data-api.binance.vision``.

``api.binance.com`` and ``fapi.binance.com`` answer 451 from this build location (see
docs/research/venue-apis.md); the mirror serves the same spot market data. Binance is a
reference source only: PositionForge never trades it.
"""

from __future__ import annotations

import math
from itertools import pairwise
from typing import Any

from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from positionforge.adapters.common import (
    BINANCE_SYMBOLS,
    AdapterResult,
    book_view,
    default_fee_model,
    normalize_underlying,
    observed,
    to_float,
    unavailable_snapshot,
)
from positionforge.schemas import InstrumentKind, InstrumentRef, InstrumentSnapshot, Observed

SOURCE = "binance"
BASE = "https://data-api.binance.vision/api/v3"
HOURS_PER_YEAR = 24 * 365


def _get(ctx: RunContext, path: str, params: dict[str, Any]) -> LiveFetch:
    data, result = ctx.http.get_json(BASE + path, source=SOURCE, params=params)
    return LiveFetch(data=data, endpoint=result.url, latency_ms=result.latency_ms)


def book_ticker(ctx: RunContext, symbol: str) -> SourcePayload:
    return ctx.gateway.fetch(
        SOURCE, f"bookTicker:{symbol}", lambda: _get(ctx, "/ticker/bookTicker", {"symbol": symbol})
    )


def klines(ctx: RunContext, symbol: str, interval: str = "1h", limit: int = 168) -> SourcePayload:
    return ctx.gateway.fetch(
        SOURCE,
        f"klines:{symbol}:{interval}:{limit}",
        lambda: _get(ctx, "/klines", {"symbol": symbol, "interval": interval, "limit": limit}),
    )


def reference_spot(ctx: RunContext, underlying: str) -> Observed | None:
    symbol = BINANCE_SYMBOLS.get(underlying, f"{underlying}USDT")
    payload = book_ticker(ctx, symbol)
    if not payload.ok or not isinstance(payload.data, dict):
        return None
    bid = to_float(payload.data.get("bidPrice"))
    ask = to_float(payload.data.get("askPrice"))
    if bid is None or ask is None or bid <= 0 or ask <= 0:
        return None
    return observed(
        payload,
        (bid + ask) / 2,
        "USDT",
        raw_field="bidPrice/askPrice",
        raw_value=f"{payload.data.get('bidPrice')}/{payload.data.get('askPrice')}",
        note=f"{symbol} best bid/ask mid",
    )


def realized_vol(ctx: RunContext, underlying: str) -> tuple[float | None, str, SourcePayload]:
    """Annualised close-to-close realised vol from 168 hourly candles (7 days)."""
    symbol = BINANCE_SYMBOLS.get(underlying, f"{underlying}USDT")
    payload = klines(ctx, symbol)
    if not payload.ok or not isinstance(payload.data, list):
        return None, "unavailable", payload
    raw = [to_float(row[4]) for row in payload.data if isinstance(row, list) and len(row) > 5]
    closes: list[float] = [c for c in raw if c is not None and c > 0]
    if len(closes) < 24:
        return None, f"only {len(closes)} candles", payload
    rets = [math.log(b / a) for a, b in pairwise(closes)]
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    first = parse_timestamp(payload.data[0][0])
    last = parse_timestamp(payload.data[-1][6])
    window = f"{symbol} 1h closes {first.isoformat() if first else '?'} to {last.isoformat() if last else '?'} ({len(closes)} candles)"
    return math.sqrt(var * HOURS_PER_YEAR), window, payload


def load(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    fee = default_fee_model(ref.venue, InstrumentKind.REFERENCE)
    symbol = ref.symbol.strip().upper()
    payload = book_ticker(ctx, symbol)
    if not payload.ok or not isinstance(payload.data, dict):
        return AdapterResult(
            unavailable_snapshot(ref, InstrumentKind.REFERENCE, f"Binance {symbol} unavailable: {payload.error}", fee)
        )
    bid = to_float(payload.data.get("bidPrice"))
    ask = to_float(payload.data.get("askPrice"))
    books = [
        book_view(
            payload,
            side_label="spot",
            bids=[(bid or 0.0, to_float(payload.data.get("bidQty")) or 0.0)],
            asks=[(ask or 0.0, to_float(payload.data.get("askQty")) or 0.0)],
            source_timestamp=None,
            raw_field="bookTicker",
        )
    ]
    mid = (bid + ask) / 2 if bid and ask else None
    snap = InstrumentSnapshot(
        id=ref.id,
        venue=ref.venue,
        symbol=symbol,
        kind=InstrumentKind.REFERENCE,
        display_name=f"Binance {symbol} spot (reference only)",
        underlying=normalize_underlying(symbol),
        status="reference",
        tradable=False,
        reference_price=observed(payload, mid, "USDT", raw_field="bidPrice/askPrice"),
        books=books,
        fee_model=fee,
        data_status=payload.status,
        issues=["reference only: Binance is never traded by PositionForge"],
    )
    return AdapterResult(snapshot=snap)
