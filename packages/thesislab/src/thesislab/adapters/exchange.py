"""Exchange adapters: Binance public mirror candles, Riverbit testnet perps, 1024EX perps and
OKX public funding (reference). All read-only."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from thesislab.adapters.common import FundingSnapshot, Series, as_float

BINANCE = "https://data-api.binance.vision/api/v3"
RIVERBIT = "https://pre-api.riverbit.io/info"
EX1024_PERP = "https://api-mainnet.1024ex.com/api/v1/perp/markets"
OKX = "https://www.okx.com/api/v5/public"


def parse_binance_klines(data: Any) -> list[tuple[datetime, float]]:
    if not isinstance(data, list):
        raise ValueError("Binance klines payload must be a list")
    points: list[tuple[datetime, float]] = []
    for row in data:
        if not isinstance(row, list) or len(row) < 7:
            continue
        close_time = parse_timestamp(row[6])
        close = as_float(row[4])
        if close_time is not None and close is not None and close > 0:
            points.append((close_time, close))
    points.sort(key=lambda p: p[0])
    return points


def binance_klines(ctx: RunContext, symbol: str, interval: str = "1d", limit: int = 1000) -> Series:
    sym = symbol.strip().upper()

    def live() -> LiveFetch:
        data, res = ctx.http.get_json(
            f"{BINANCE}/klines", source="binance", params={"symbol": sym, "interval": interval, "limit": str(limit)}
        )
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("binance", f"klines:{sym}:{interval}:{limit}", live)
    points: list[tuple[datetime, float]] = []
    if payload.ok:
        try:
            points = parse_binance_klines(payload.data)
        except ValueError as exc:
            ctx.notice("warning", "binance_unparseable", f"Binance {sym}: {exc}", [sym])
    freq = {"1h": "hourly", "1d": "daily", "1w": "weekly"}.get(interval, interval)
    return Series(
        source="binance",
        series_id=f"{sym}:{interval}",
        name=f"Binance {sym} {interval} close",
        unit="USDT",
        frequency=freq,
        points=points,
        payload=payload,
        raw_field="close",
    )


# ----------------------------------------------------------------------------------------------
# Riverbit testnet (Hyperliquid-style info API)
# ----------------------------------------------------------------------------------------------
def parse_riverbit_ctx(data: Any, coin: str) -> dict[str, float | None]:
    if not isinstance(data, list) or len(data) != 2:
        raise ValueError("metaAndAssetCtxs must be [meta, ctxs]")
    universe = data[0].get("universe") or []
    names = [u.get("name") for u in universe]
    if coin not in names:
        raise ValueError(f"{coin} not listed on Riverbit testnet (listed: {', '.join(n for n in names if n)})")
    ctx_row = data[1][names.index(coin)]
    return {
        "mark": as_float(ctx_row.get("markPx")),
        "oracle": as_float(ctx_row.get("oraclePx")),
        "funding": as_float(ctx_row.get("funding")),
        "open_interest": as_float(ctx_row.get("openInterest")),
        "interval_hours": as_float(ctx_row.get("fundingIntervalHours")),
        "next_funding_ms": as_float(ctx_row.get("nextFundingTime")),
    }


def parse_riverbit_funding(data: Any) -> list[tuple[datetime, float]]:
    if not isinstance(data, list):
        raise ValueError("fundingHistory must be a list")
    out = []
    for row in data:
        t = parse_timestamp(row.get("time"))
        r = as_float(row.get("fundingRate"))
        if t is not None and r is not None:
            out.append((t, r))
    return sorted(out)


def riverbit_funding(ctx: RunContext, coin: str, as_of: datetime) -> FundingSnapshot:
    coin = coin.strip().upper()
    start_ms = int((as_of - timedelta(days=30)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)

    def live() -> LiveFetch:
        meta, res = ctx.http.post_json(RIVERBIT, source="riverbit", json_body={"type": "metaAndAssetCtxs"})
        # fundingHistory returns at most 500 rows from startTime: page forward until the window reaches as_of
        hist: list[Any] = []
        cursor = start_ms
        for _ in range(4):
            page, _res = ctx.http.post_json(
                RIVERBIT, source="riverbit", json_body={"type": "fundingHistory", "coin": coin, "startTime": cursor}
            )
            rows = page if isinstance(page, list) else []
            hist.extend(rows)
            times = [int(r["time"]) for r in rows if isinstance(r, dict) and str(r.get("time", "")).isdigit()]
            if len(rows) < 500 or not times or max(times) >= as_of.timestamp() * 1000 - 2 * 3600 * 1000:
                break
            cursor = max(times) + 1
        return LiveFetch(
            data={"ctx": meta, "history": hist},
            endpoint=f"{res.url} (POST metaAndAssetCtxs, fundingHistory)",
            latency_ms=res.latency_ms,
        )

    payload = ctx.gateway.fetch("riverbit", f"funding:{coin}:from={start_ms}", live)
    return _funding_from(ctx, "riverbit", coin, payload, parse_riverbit_ctx, parse_riverbit_funding)


def _funding_from(
    ctx: RunContext, venue: str, symbol: str, payload: SourcePayload, parse_ctx: Any, parse_hist: Any
) -> FundingSnapshot:
    snap = FundingSnapshot(venue, symbol, None, None, [], None, None, payload)
    if not payload.ok or not isinstance(payload.data, dict):
        return snap
    try:
        c = parse_ctx(payload.data.get("ctx"), symbol)
        snap.current_rate = c.get("funding")
        snap.interval_hours = c.get("interval_hours")
        snap.mark_price = c.get("mark")
        snap.open_interest = c.get("open_interest")
        snap.history = parse_hist(payload.data.get("history"))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        ctx.notice("warning", f"{venue}_unparseable", f"{venue} {symbol}: {exc}", [symbol])
    return snap


# ----------------------------------------------------------------------------------------------
# 1024EX perps
# ----------------------------------------------------------------------------------------------
def parse_ex1024_perp_ctx(data: Any, market: str) -> dict[str, float | None]:
    d = (data or {}).get("data") if isinstance(data, dict) else None
    if not isinstance(d, dict):
        raise ValueError(f"1024EX ticker for {market} missing")
    return {
        "mark": as_float(d.get("markPrice")),
        "funding": as_float(d.get("fundingRate")),
        "open_interest": as_float(d.get("openInterest")),
        "interval_hours": 8.0,
    }


def parse_ex1024_funding_hist(data: Any) -> list[tuple[datetime, float]]:
    rows = (data or {}).get("data") if isinstance(data, dict) else None
    if isinstance(rows, dict):
        rows = rows.get("items") or rows.get("history") or []
    out = []
    for row in rows or []:
        t = parse_timestamp(row.get("fundingTime") or row.get("time") or row.get("timestamp"))
        r = as_float(row.get("fundingRate") or row.get("rate"))
        if t is not None and r is not None:
            out.append((t, r))
    return sorted(out)


def ex1024_funding(ctx: RunContext, market: str) -> FundingSnapshot:
    market = market.strip().upper()

    def live() -> LiveFetch:
        ticker, res = ctx.http.get_json(f"{EX1024_PERP}/{market}/ticker", source="1024ex")
        hist, _ = ctx.http.get_json(f"{EX1024_PERP}/{market}/funding-history", source="1024ex")
        return LiveFetch(data={"ctx": ticker, "history": hist}, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("1024ex", f"perp-funding:{market}", live)
    return _funding_from(ctx, "1024ex", market, payload, parse_ex1024_perp_ctx, parse_ex1024_funding_hist)


# ----------------------------------------------------------------------------------------------
# OKX public funding (reference venue; Binance futures is geo-blocked here)
# ----------------------------------------------------------------------------------------------
def parse_okx_ctx(data: Any, inst: str) -> dict[str, float | None]:
    rows = (data or {}).get("data") if isinstance(data, dict) else None
    if not rows:
        raise ValueError(f"OKX funding for {inst} missing")
    row = rows[0]
    return {"funding": as_float(row.get("fundingRate")), "interval_hours": 8.0, "mark": None, "open_interest": None}


def parse_okx_hist(data: Any) -> list[tuple[datetime, float]]:
    rows = (data or {}).get("data") if isinstance(data, dict) else None
    out = []
    for row in rows or []:
        t = parse_timestamp(row.get("fundingTime"))
        r = as_float(row.get("realizedRate") or row.get("fundingRate"))
        if t is not None and r is not None:
            out.append((t, r))
    return sorted(out)


def okx_funding(ctx: RunContext, inst: str) -> FundingSnapshot:
    inst = inst.strip().upper()

    def live() -> LiveFetch:
        cur, res = ctx.http.get_json(f"{OKX}/funding-rate", source="okx", params={"instId": inst})
        hist, _ = ctx.http.get_json(
            f"{OKX}/funding-rate-history", source="okx", params={"instId": inst, "limit": "100"}
        )
        return LiveFetch(data={"ctx": cur, "history": hist}, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("okx", f"funding:{inst}", live)
    return _funding_from(ctx, "okx", inst, payload, parse_okx_ctx, parse_okx_hist)
