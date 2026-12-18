"""Prediction-market adapters (read-only): Kalshi, Polymarket and 1024EX event markets."""

from __future__ import annotations

import json
from typing import Any

from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from thesislab.adapters.common import MarketSnapshot, as_float, strip_html

KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
EX1024 = "https://api-mainnet.1024ex.com/api/v1"


def _unavailable(venue: str, market_id: str, payload: SourcePayload) -> MarketSnapshot:
    return MarketSnapshot(
        venue=venue,
        market_id=market_id,
        title=None,
        settlement_text=None,
        settlement_sources=[],
        yes_bid=None,
        yes_ask=None,
        last=None,
        volume=None,
        depth_at_ask=None,
        close_time=None,
        strike_type=None,
        floor_strike=None,
        cap_strike=None,
        payload=payload,
    )


# ----------------------------------------------------------------------------------------------
# Kalshi
# ----------------------------------------------------------------------------------------------
def _kalshi_price(market: dict[str, Any], key: str) -> float | None:
    dollars = as_float(market.get(f"{key}_dollars"))
    if dollars is not None:
        return dollars
    cents = as_float(market.get(key))
    return cents / 100 if cents is not None else None


def parse_kalshi_book(book: Any) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Return (yes_bids, no_bids) as (price in dollars, size) sorted best-first."""
    if not isinstance(book, dict):
        return [], []
    ob = book.get("orderbook_fp") or book.get("orderbook") or {}
    yes_raw = ob.get("yes_dollars") or ob.get("yes") or []
    no_raw = ob.get("no_dollars") or ob.get("no") or []

    def norm(rows: list[Any], cents: bool) -> list[tuple[float, float]]:
        out = []
        for row in rows or []:
            if not isinstance(row, list | tuple) or len(row) < 2:
                continue
            p, q = as_float(row[0]), as_float(row[1])
            if p is None or q is None:
                continue
            out.append((p / 100 if cents else p, q))
        return sorted(out, key=lambda r: r[0], reverse=True)

    cents = "yes_dollars" not in ob and "no_dollars" not in ob
    return norm(yes_raw, cents), norm(no_raw, cents)


def parse_kalshi(market_data: Any, book_data: Any, series_data: Any, payload: SourcePayload) -> MarketSnapshot:
    market = (market_data or {}).get("market") if isinstance(market_data, dict) else None
    if not isinstance(market, dict):
        raise ValueError("Kalshi payload has no 'market' object")
    _yes_bids, no_bids = parse_kalshi_book(book_data)
    depth = no_bids[0][1] if no_bids else None
    rules = " ".join(x for x in (market.get("rules_primary"), market.get("rules_secondary")) if x)
    series = (series_data or {}).get("series") if isinstance(series_data, dict) else None
    sources = [f"{s.get('name')} ({s.get('url')})" for s in (series or {}).get("settlement_sources") or []]
    return MarketSnapshot(
        venue="kalshi",
        market_id=str(market.get("ticker")),
        title=market.get("title"),
        settlement_text=rules or None,
        settlement_sources=sources,
        yes_bid=_kalshi_price(market, "yes_bid"),
        yes_ask=_kalshi_price(market, "yes_ask"),
        last=_kalshi_price(market, "last_price"),
        volume=as_float(market.get("volume_fp")) or as_float(market.get("volume")),
        depth_at_ask=depth,
        close_time=parse_timestamp(market.get("close_time")),
        strike_type=market.get("strike_type"),
        floor_strike=as_float(market.get("floor_strike")),
        cap_strike=as_float(market.get("cap_strike")),
        payload=payload,
        # Kalshi's updated_time tracks contract metadata, not the quote; the book is as of retrieval
        source_timestamp=None,
    )


def kalshi_market(ctx: RunContext, ticker: str) -> MarketSnapshot:
    ticker = ticker.strip().upper()

    def live() -> LiveFetch:
        market, res = ctx.http.get_json(f"{KALSHI}/markets/{ticker}", source="kalshi")
        book, _ = ctx.http.get_json(f"{KALSHI}/markets/{ticker}/orderbook", source="kalshi")
        series_ticker = ticker.split("-")[0]
        try:
            series, _ = ctx.http.get_json(f"{KALSHI}/series/{series_ticker}", source="kalshi")
        except Exception:
            series = None
        return LiveFetch(
            data={"market": market, "orderbook": book, "series": series}, endpoint=res.url, latency_ms=res.latency_ms
        )

    payload = ctx.gateway.fetch("kalshi", f"market:{ticker}", live)
    if not payload.ok or not isinstance(payload.data, dict):
        return _unavailable("kalshi", ticker, payload)
    try:
        return parse_kalshi(
            payload.data.get("market"), payload.data.get("orderbook"), payload.data.get("series"), payload
        )
    except ValueError as exc:
        ctx.notice("warning", "malformed_contract", f"Kalshi {ticker}: {exc}", [ticker])
        return _unavailable("kalshi", ticker, payload)


# ----------------------------------------------------------------------------------------------
# Polymarket
# ----------------------------------------------------------------------------------------------
def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def parse_polymarket(gamma: Any, book: Any, payload: SourcePayload, outcome: str | None = None) -> MarketSnapshot:
    markets = gamma if isinstance(gamma, list) else [gamma] if isinstance(gamma, dict) else []
    if not markets:
        raise ValueError("Polymarket market not found")
    m = markets[0]
    outcomes = [str(o) for o in _json_list(m.get("outcomes"))]
    prices = [as_float(p) for p in _json_list(m.get("outcomePrices"))]
    idx = outcomes.index(outcome) if outcome and outcome in outcomes else 0
    bids = sorted(
        ((as_float(b.get("price")), as_float(b.get("size"))) for b in (book or {}).get("bids") or []),
        key=lambda r: r[0] or 0,
        reverse=True,
    )
    asks = sorted(
        ((as_float(a.get("price")), as_float(a.get("size"))) for a in (book or {}).get("asks") or []),
        key=lambda r: r[0] or 0,
    )
    yes_bid = bids[0][0] if bids else as_float(m.get("bestBid")) if idx == 0 else None
    yes_ask = asks[0][0] if asks else as_float(m.get("bestAsk")) if idx == 0 else None
    rules = strip_html(m.get("description"))
    resolution_source = m.get("resolutionSource") or ""
    return MarketSnapshot(
        venue="polymarket",
        market_id=str(m.get("slug") or m.get("id")),
        title=m.get("question"),
        settlement_text=rules or None,
        settlement_sources=[resolution_source] if resolution_source else [],
        yes_bid=yes_bid,
        yes_ask=yes_ask,
        last=as_float(m.get("lastTradePrice")) if idx == 0 else (prices[idx] if idx < len(prices) else None),
        volume=as_float(m.get("volume")),
        depth_at_ask=asks[0][1] if asks else None,
        close_time=parse_timestamp(m.get("endDate")),
        strike_type=None,
        floor_strike=None,
        cap_strike=None,
        payload=payload,
        # the CLOB book carries its own snapshot time; gamma's updatedAt is market metadata
        source_timestamp=parse_timestamp((book or {}).get("timestamp")) if isinstance(book, dict) else None,
    )


def polymarket_market(ctx: RunContext, slug: str, outcome: str | None = None) -> MarketSnapshot:
    def live() -> LiveFetch:
        gamma, res = ctx.http.get_json(f"{GAMMA}/markets", source="polymarket", params={"slug": slug})
        book = None
        if isinstance(gamma, list) and gamma:
            tokens = _json_list(gamma[0].get("clobTokenIds"))
            outcomes = [str(o) for o in _json_list(gamma[0].get("outcomes"))]
            idx = outcomes.index(outcome) if outcome and outcome in outcomes else 0
            if idx < len(tokens):
                try:
                    book, _ = ctx.http.get_json(f"{CLOB}/book", source="polymarket", params={"token_id": tokens[idx]})
                except Exception:
                    book = None
        return LiveFetch(data={"gamma": gamma, "book": book}, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("polymarket", f"market:{slug}:{outcome or 'yes'}", live)
    if not payload.ok or not isinstance(payload.data, dict):
        return _unavailable("polymarket", slug, payload)
    try:
        return parse_polymarket(payload.data.get("gamma"), payload.data.get("book"), payload, outcome)
    except ValueError as exc:
        ctx.notice("warning", "malformed_contract", f"Polymarket {slug}: {exc}", [slug])
        return _unavailable("polymarket", slug, payload)


# ----------------------------------------------------------------------------------------------
# 1024EX event markets
# ----------------------------------------------------------------------------------------------
def parse_1024ex(detail: Any, outcomes: Any, book: Any, payload: SourcePayload, outcome: str | None) -> MarketSnapshot:
    d = (detail or {}).get("data") if isinstance(detail, dict) else None
    if not isinstance(d, dict):
        raise ValueError("1024EX payload has no market detail")
    outs = (outcomes or {}).get("data") or []
    idx = 0
    for o in outs:
        if outcome and str(o.get("label", "")).lower() == outcome.lower():
            idx = int(o.get("outcomeIndex", 0))
    ob = (book or {}).get("data") or {}
    bids = sorted(
        ((as_float(b.get("price")), as_float(b.get("shares"))) for b in ob.get("bids") or []),
        key=lambda r: r[0] or 0,
        reverse=True,
    )
    asks = sorted(
        ((as_float(a.get("price")), as_float(a.get("shares"))) for a in ob.get("asks") or []), key=lambda r: r[0] or 0
    )
    price_e6 = next((as_float(o.get("priceE6")) for o in outs if int(o.get("outcomeIndex", -1)) == idx), None)
    title = " — ".join(x for x in (d.get("collectionName"), d.get("question")) if x)
    return MarketSnapshot(
        venue="1024ex",
        market_id=str(d.get("marketId")),
        title=title or d.get("question"),
        settlement_text=strip_html(d.get("resolutionSpec") or d.get("description")) or None,
        settlement_sources=[str(d.get("oracleType"))] if d.get("oracleType") else [],
        yes_bid=bids[0][0] if bids else None,
        yes_ask=asks[0][0] if asks else None,
        last=price_e6 / 1e6 if price_e6 is not None else None,
        volume=(as_float(d.get("totalVolumeE6")) or 0) / 1e6 if d.get("totalVolumeE6") is not None else None,
        depth_at_ask=asks[0][1] if asks else None,
        close_time=parse_timestamp(d.get("endTime")),
        strike_type=None,
        floor_strike=None,
        cap_strike=None,
        payload=payload,
        source_timestamp=parse_timestamp(ob.get("timestamp") or ob.get("updatedAt")) if isinstance(ob, dict) else None,
    )


def ex1024_market(ctx: RunContext, market_id: str, outcome: str | None = None) -> MarketSnapshot:
    def live() -> LiveFetch:
        detail, res = ctx.http.get_json(f"{EX1024}/prediction/markets/{market_id}", source="1024ex")
        outcomes, _ = ctx.http.get_json(f"{EX1024}/prediction/markets/{market_id}/outcomes", source="1024ex")
        idx = 0
        for o in (outcomes or {}).get("data") or []:
            if outcome and str(o.get("label", "")).lower() == outcome.lower():
                idx = int(o.get("outcomeIndex", 0))
        book, _ = ctx.http.get_json(
            f"{EX1024}/prediction/markets/{market_id}/orderbook", source="1024ex", params={"outcomeIndex": str(idx)}
        )
        return LiveFetch(
            data={"detail": detail, "outcomes": outcomes, "book": book}, endpoint=res.url, latency_ms=res.latency_ms
        )

    payload = ctx.gateway.fetch("1024ex", f"prediction:{market_id}:{outcome or 'yes'}", live)
    if not payload.ok or not isinstance(payload.data, dict):
        return _unavailable("1024ex", market_id, payload)
    try:
        return parse_1024ex(
            payload.data.get("detail"), payload.data.get("outcomes"), payload.data.get("book"), payload, outcome
        )
    except (ValueError, TypeError) as exc:
        ctx.notice("warning", "malformed_contract", f"1024EX {market_id}: {exc}", [market_id])
        return _unavailable("1024ex", market_id, payload)


def fetch_market(ctx: RunContext, venue: str, market_id: str, outcome: str | None = None) -> MarketSnapshot:
    if venue == "kalshi":
        return kalshi_market(ctx, market_id)
    if venue == "polymarket":
        return polymarket_market(ctx, market_id, outcome)
    return ex1024_market(ctx, market_id, outcome)
