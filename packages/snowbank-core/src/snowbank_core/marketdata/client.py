"""Run the public request builders through a product's gateway, including replay and recording."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from snowbank_core.errors import SourceFetchError
from snowbank_core.marketdata import MarketRequest, ParseError, edgar, fetch_json, yahoo
from snowbank_core.marketdata import hyperliquid as hl
from snowbank_core.marketdata.calendar import NEW_YORK
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload

type Fetch = Callable[[str, str, Callable[[], LiveFetch] | None], SourcePayload]
_BAD_DATA = (ValueError, TypeError, LookupError, AttributeError, OverflowError)
_sec_lock = threading.Lock()
_next_sec_request = 0.0


def _pace_sec() -> None:
    global _next_sec_request
    with _sec_lock:
        time.sleep(max(0, _next_sec_request - time.monotonic()))
        _next_sec_request = time.monotonic() + 0.15


def read[T](
    ctx: RunContext, request: MarketRequest, parse: Callable[[Any], T], *, fetch: Fetch | None = None
) -> tuple[SourcePayload, T | None]:
    """Validate before caching (HTTP 200 can carry an error) and on replay.

    A product may supply a memoizing wrapper around its own gateway. Only the raw, optionally
    projected payload goes through that wrapper. Parsed results can depend on the analysis clock.
    """
    parsed: T | None = None

    def live() -> LiveFetch:
        nonlocal parsed
        if request.source == edgar.SOURCE:
            _pace_sec()
        try:
            data, url = fetch_json(request, ctx.http)
            parsed = parse(data)
        except _BAD_DATA as exc:
            raise SourceFetchError(f"Invalid {request.resource}: {str(exc)[:180]}", source=request.source) from exc
        return LiveFetch(data, url)

    payload = (fetch or ctx.gateway.fetch)(request.source, request.resource, live)
    if payload.ok and parsed is None:
        try:
            parsed = parse(payload.data)
        except _BAD_DATA as exc:
            ctx.notice("warning", "invalid_market_data", f"{request.source} {request.resource}: {str(exc)[:180]}")
    return payload, parsed


def daily_chart(
    ctx: RunContext, symbol: str, *, fetch: Fetch | None = None
) -> tuple[SourcePayload, yahoo.Chart | None]:
    def parse(raw: Any) -> yahoo.Chart:
        chart = yahoo.parse_chart(raw)
        if chart.symbol.upper() != symbol.upper() or chart.currency != "USD":
            raise ParseError(f"Expected {symbol} in USD")
        if symbol.endswith("-USD"):
            if chart.asset_class != "crypto":
                raise ParseError("Expected a crypto pair")
        elif chart.asset_class not in ("equity", "etf", "index") or chart.exchange_timezone != "America/New_York":
            raise ParseError("Expected a US equity, ETF or index")
        return chart

    return read(ctx, yahoo.chart(symbol), parse, fetch=fetch)


def company_data(
    ctx: RunContext, ticker: str, as_of: datetime, *, fetch: Fetch | None = None
) -> tuple[tuple[SourcePayload, edgar.CompanyFacts | None], tuple[SourcePayload, edgar.CompanyFilings | None]]:
    mapping, tickers = read(ctx, edgar.company_tickers(), edgar.parse_company_tickers, fetch=fetch)
    ref = (tickers or {}).get(ticker.upper())
    if not ref:
        ctx.notice("warning", "edgar_ticker_missing", f"No SEC issuer mapping available for {ticker}")
        return (mapping, None), (mapping, None)
    # XBRL filed dates do not give an intraday release time. Admit only prior filing days.
    cutoff = as_of.astimezone(NEW_YORK).date() - timedelta(days=1)

    def facts(raw: Any) -> edgar.CompanyFacts:
        result = edgar.parse_company_facts(raw, through=cutoff)
        if result.cik != ref.cik:
            raise ParseError("Company facts CIK mismatch")
        return result

    def filings(raw: Any) -> edgar.CompanyFilings:
        reports = edgar.parse_submissions(raw, forms={"10-K", "10-Q", "8-K", "20-F", "6-K"}, through=cutoff)
        if reports.cik != ref.cik:
            raise ParseError("Submissions CIK mismatch")
        return reports

    return (
        read(ctx, edgar.company_facts(ref.cik), facts, fetch=fetch),
        read(ctx, edgar.submissions(ref.cik), filings, fetch=fetch),
    )


def perp_closes(
    ctx: RunContext, coin: str, as_of: datetime, interval: str, count: int, label: str, *, fetch: Fetch | None = None
) -> tuple[SourcePayload, list[tuple[datetime, float]]]:
    """Return the latest contiguous, completed candles for this contract and bar size."""
    step = {"1h": timedelta(hours=1), "1d": timedelta(days=1)}[interval]
    start = as_of - step * (count + 1)
    request = hl.candle_snapshot(
        coin, interval, int(start.timestamp() * 1000), int(as_of.timestamp() * 1000), label=label
    )

    def parse(data: Any) -> list[hl.Candle]:
        rows = hl.parse_candles(data)
        if not rows or any(not isinstance(r, dict) or r.get("s") != coin or r.get("i") != interval for r in data):
            raise ParseError(f"Expected {coin} {interval} candles")
        return rows

    p, candles = read(ctx, request, parse, fetch=fetch)
    completed = hl.completed(candles or [], min(as_of, p.retrieved_at or as_of))
    by_end = {
        c.close_time: c.close
        for c in completed
        if c.close_time
        and c.close
        and c.close > 0
        and c.open_time
        and c.close_time + timedelta(milliseconds=1) == c.open_time + step
    }
    points: list[tuple[datetime, float]] = []
    for ts, price in sorted(by_end.items(), reverse=True):
        if len(points) == count or (points and points[-1][0] - ts != step):
            break
        points.append((ts, price))
    return p, list(reversed(points))


def settled_funding(
    ctx: RunContext, coin: str, as_of: datetime, *, fetch: Fetch | None = None
) -> tuple[SourcePayload, list[tuple[datetime, float]]]:
    """One week of realized rates only. Do not backfill with the current or predicted rate."""
    end = int(as_of.timestamp() * 1000)

    def parse(data: Any) -> list[hl.FundingPoint]:
        rows = hl.parse_funding_history(data)
        if any(not isinstance(r, dict) or r.get("coin") != coin for r in data):
            raise ParseError(f"Expected {coin} funding history")
        return rows

    p, rows = read(ctx, hl.funding_history(coin, end - 7 * 86400000, end, label="7d"), parse, fetch=fetch)
    cutoff = min(as_of, p.retrieved_at or as_of)
    return p, sorted(
        {
            x.time: x.rate
            for x in rows or []
            if x.time and x.rate is not None and as_of - timedelta(days=7) <= x.time <= cutoff
        }.items()
    )
