"""Perpetual, spot, index and oracle adapters: Riverbit testnet, 1024EX perps, Binance, OKX, Chainlink.

Endpoints are the ones verified in docs/research/venue-apis.md. Every number becomes an
:class:`ObservedValue`; nulls stay missing.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from snowbank_core.errors import SourceFetchError
from snowbank_core.timeutil import parse_timestamp

from marketgrid.adapters.common import (
    Book,
    CandleSeries,
    Collector,
    FundingInfo,
    num,
    require_success_envelope,
)
from marketgrid.metrics import interval_from_daily
from marketgrid.registry import ASSETS, VenueSymbol, okx_index_symbol, oracle_symbol, perp_symbol, spot_symbol
from marketgrid.schemas import FeedFlag, InstrumentKind, MarketField, Network, Venue

F = MarketField

RIVERBIT_INFO = "https://pre-api.riverbit.io/info"
EX1024_BASE = {
    Network.MAINNET: "https://api-mainnet.1024ex.com",
    Network.TESTNET: "https://api-testnet-stable.1024ex.com",
}
BINANCE_MIRROR = "https://data-api.binance.vision/api/v3"
BINANCE_FUTURES = "https://fapi.binance.com/fapi/v1"
OKX = "https://www.okx.com/api/v5"
ETH_RPC_DEFAULT = "https://ethereum-rpc.publicnode.com"


def _levels(rows: Any, price_key: str | int, size_key: str | int) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for row in rows or []:
        try:
            price = num(row[price_key])
            size = num(row[size_key])
        except (KeyError, IndexError, TypeError):
            continue
        if price is not None and size is not None and price > 0 and size > 0:
            out.append((price, size))
    return out


def _wants(fields: set[MarketField], *candidates: MarketField) -> bool:
    return any(c in fields for c in candidates)


# =============================================================================================
# Riverbit (testnet, Hyperliquid-style /info)
# =============================================================================================
def riverbit_perp(col: Collector, asset: str, fields: set[MarketField], requested_by: str) -> None:
    sym = perp_symbol(Venue.RIVERBIT, asset, Network.TESTNET)
    assert sym is not None
    payload = col.post_json("riverbit", "testnet:metaAndAssetCtxs", RIVERBIT_INFO, {"type": "metaAndAssetCtxs"})
    if not payload.ok:
        col.register(sym, status="unavailable", resolution="registry", requested_by=requested_by, note=payload.error)
        return
    data = payload.data
    try:
        universe = data[0]["universe"]
        ctxs = data[1]
    except (KeyError, IndexError, TypeError):
        col.register(
            sym,
            status="unavailable",
            resolution="registry",
            requested_by=requested_by,
            note="metaAndAssetCtxs payload did not match the documented [meta, ctxs] shape",
        )
        return
    index = next((i for i, a in enumerate(universe) if str(a.get("name", "")).upper() == asset), None)
    if index is None or index >= len(ctxs):
        col.register(
            sym,
            status="unresolved",
            resolution="registry",
            requested_by=requested_by,
            note=f"Riverbit testnet does not list {asset}",
        )
        return
    meta, ctx = universe[index], ctxs[index]
    col.register(
        sym,
        status="resolved",
        resolution="registry",
        requested_by=requested_by,
        title=f"{asset} perpetual (Riverbit testnet, max leverage {meta.get('maxLeverage')}x)",
    )
    base = f"[1][{index}]"
    units = "USD (testnet collateral)"
    if _wants(fields, F.MARK, F.PRICE):
        col.observe(
            payload,
            sym,
            field="mark_price",
            raw=ctx.get("markPx"),
            units=units,
            market_field=F.MARK,
            raw_field=f"{base}.markPx",
        )
        col.observe(
            payload,
            sym,
            field="mid_price",
            raw=ctx.get("midPx"),
            units=units,
            market_field=F.PRICE,
            raw_field=f"{base}.midPx",
        )
    if _wants(fields, F.ORACLE, F.PRICE, F.MARK):
        col.observe(
            payload,
            sym,
            field="oracle_price",
            raw=ctx.get("oraclePx"),
            units=units,
            market_field=F.ORACLE,
            raw_field=f"{base}.oraclePx",
            note="Riverbit's oracle/index price for the perp",
        )
    if F.FUNDING in fields:
        interval = num(ctx.get("fundingIntervalHours"))
        obs = col.observe(
            payload,
            sym,
            field="funding_rate",
            raw=ctx.get("funding"),
            units=f"rate per {interval or '?'}h interval",
            market_field=F.FUNDING,
            raw_field=f"{base}.funding",
        )
        col.funding.append(
            FundingInfo(
                sym.instrument_id,
                Venue.RIVERBIT,
                Network.TESTNET,
                asset,
                obs.id,
                obs.value,
                interval,
                "fundingIntervalHours field",
            )
        )
    if F.OPEN_INTEREST in fields:
        col.observe(
            payload,
            sym,
            field="open_interest",
            raw=ctx.get("openInterest"),
            units=f"{asset} (contracts)",
            market_field=F.OPEN_INTEREST,
            raw_field=f"{base}.openInterest",
        )
    if F.VOLUME in fields:
        vol = col.observe(
            payload,
            sym,
            field="volume_24h_notional",
            raw=ctx.get("dayNtlVlm"),
            units=units,
            market_field=F.VOLUME,
            raw_field=f"{base}.dayNtlVlm",
        )
        if vol.value == 0:
            col.flag(
                FeedFlag(
                    id=f"flag:zero_volume:{vol.id}",
                    kind="zero_volume",
                    severity="info",
                    subject_ids=[vol.id],
                    message="Riverbit reports zero 24h notional volume",
                )
            )
    if _wants(fields, F.ORDER_BOOK, F.LIQUIDITY, F.PRICE):
        book_payload = col.post_json(
            "riverbit", f"testnet:l2Book:{asset}", RIVERBIT_INFO, {"type": "l2Book", "coin": asset}
        )
        if book_payload.ok and isinstance(book_payload.data, dict):
            levels = book_payload.data.get("levels") or [[], []]
            bids = _levels(levels[0] if levels else [], "px", "sz")
            asks = _levels(levels[1] if len(levels) > 1 else [], "px", "sz")
            ts = book_payload.data.get("time")
            book = Book(
                sym.instrument_id,
                Venue.RIVERBIT,
                Network.TESTNET,
                bids,
                asks,
                units,
                asset,
                parse_timestamp(ts),
                book_payload,
                "levels",
            )
            if bids:
                book.bid_obs_id = col.observe(
                    book_payload,
                    sym,
                    field="best_bid",
                    raw=bids[0][0],
                    units=units,
                    market_field=F.ORDER_BOOK,
                    raw_field="levels[0][0].px",
                    source_ts=ts,
                ).id
            if asks:
                book.ask_obs_id = col.observe(
                    book_payload,
                    sym,
                    field="best_ask",
                    raw=asks[0][0],
                    units=units,
                    market_field=F.ORDER_BOOK,
                    raw_field="levels[1][0].px",
                    source_ts=ts,
                ).id
            col.books.append(book)
    if F.VOLATILITY in fields:
        end_ms = int(col.as_of.timestamp() * 1000)
        hours = col.request.volatility_lookback_hours
        start_ms = int((col.as_of - timedelta(hours=hours)).timestamp() * 1000)
        body = {
            "type": "candleSnapshot",
            "req": {"coin": asset, "interval": "1h", "startTime": start_ms, "endTime": end_ms},
        }
        cp = col.post_json("riverbit", f"testnet:candles:{asset}:1h:{hours}h", RIVERBIT_INFO, body)
        _candles_from_rows(
            col,
            cp,
            sym,
            rows=cp.data if isinstance(cp.data, list) else [],
            t_key="t",
            close_key="c",
            close_time_key="T",
        )


def _candles_from_rows(
    col: Collector, payload: Any, sym: Any, *, rows: list[Any], t_key: Any, close_key: Any, close_time_key: Any
) -> None:
    """Hourly closes for realised volatility. The in-progress candle is excluded: its 'close' is a partial-hour
    price and its close time lies in the future, so only completed candles enter the series."""
    if not payload.ok or not rows:
        return
    times, closes = [], []
    last_index, last_close_time, skipped_open = -1, None, False
    retrieved = payload.retrieved_at
    for i, row in enumerate(rows):
        try:
            t = parse_timestamp(row[t_key])
            c = num(row[close_key])
            close_time = parse_timestamp(row[close_time_key])
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        if t is None or c is None or c <= 0:
            continue
        if close_time is not None and retrieved is not None and close_time > retrieved:
            skipped_open = True
            continue
        times.append(t)
        closes.append(c)
        last_index, last_close_time = i, close_time
    if len(closes) < 3:
        return
    obs = col.observe(
        payload,
        sym,
        field="candle_last_close_1h",
        raw=closes[-1],
        units=sym.quote or "USD",
        market_field=F.VOLATILITY,
        raw_field=f"[{last_index}].{close_key}",
        source_ts=last_close_time,
        note="last completed 1h candle; the in-progress candle is excluded" if skipped_open else None,
    )
    col.candles.append(CandleSeries(sym.instrument_id, sym.venue, 3600, times, closes, payload, obs.id))


# =============================================================================================
# 1024EX perps
# =============================================================================================
def ex1024_perp(col: Collector, asset: str, network: Network, fields: set[MarketField], requested_by: str) -> None:
    sym = perp_symbol(Venue.EX1024, asset, network)
    assert sym is not None
    base_url = f"{EX1024_BASE[network]}/api/v1/perp/markets/{sym.venue_symbol}"
    src = "1024ex"
    tp = col.get_json(
        src, f"{network.value}:perp:ticker:{sym.venue_symbol}", f"{base_url}/ticker", check=require_success_envelope
    )
    if not tp.ok:
        col.register(sym, status="unavailable", resolution="registry", requested_by=requested_by, note=tp.error)
        return
    t = (tp.data or {}).get("data") or {}
    ts = ((tp.data or {}).get("meta") or {}).get("timestamp")
    col.register(
        sym,
        status="resolved",
        resolution="registry",
        requested_by=requested_by,
        title=f"{sym.venue_symbol} perpetual (1024EX {network.value})",
    )
    units = "USDC"
    note = "timestamp is the 1024EX response time (meta.timestamp)"
    if _wants(fields, F.PRICE, F.MARK):
        col.observe(
            tp,
            sym,
            field="last_price",
            raw=t.get("lastPrice"),
            units=units,
            market_field=F.PRICE,
            raw_field="data.lastPrice",
            source_ts=ts,
            note=note,
        )
        col.observe(
            tp,
            sym,
            field="mark_price",
            raw=t.get("markPrice"),
            units=units,
            market_field=F.MARK,
            raw_field="data.markPrice",
            source_ts=ts,
            note=note,
        )
        col.observe(
            tp,
            sym,
            field="best_bid",
            raw=t.get("bid"),
            units=units,
            market_field=F.PRICE,
            raw_field="data.bid",
            source_ts=ts,
            note=note,
        )
        col.observe(
            tp,
            sym,
            field="best_ask",
            raw=t.get("ask"),
            units=units,
            market_field=F.PRICE,
            raw_field="data.ask",
            source_ts=ts,
            note=note,
        )
    if _wants(fields, F.ORACLE, F.PRICE, F.MARK):
        col.observe(
            tp,
            sym,
            field="index_price",
            raw=t.get("indexPrice"),
            units=units,
            market_field=F.ORACLE,
            raw_field="data.indexPrice",
            source_ts=ts,
            note=note,
        )
        ip = col.get_json(
            src,
            f"{network.value}:perp:index:{sym.venue_symbol}",
            f"{base_url}/index-price",
            check=require_success_envelope,
        )
        if ip.ok:
            comps = ((ip.data or {}).get("data") or {}).get("components") or []
            names = sorted({str(c.get("exchange")) for c in comps if isinstance(c, dict)})
            col.extras.setdefault("index_components", {})[sym.instrument_id] = names
            if names and all("internal" in n.lower() or "1024" in n.lower() for n in names):
                col.flag(
                    FeedFlag(
                        id=f"flag:self_index:{sym.instrument_id}",
                        kind="self_referential_index",
                        severity="warning",
                        subject_ids=[f"obs:{sym.instrument_id}:index_price"],
                        message=f"1024EX {network.value} {sym.venue_symbol} index has a single component {names}; "
                        "it is not an external reference price",
                    )
                )
    if F.VOLUME in fields:
        vol = col.observe(
            tp,
            sym,
            field="volume_24h",
            raw=t.get("volume24h"),
            units=f"{asset} (base)",
            market_field=F.VOLUME,
            raw_field="data.volume24h",
            source_ts=ts,
            note=note,
        )
        if vol.value == 0:
            col.flag(
                FeedFlag(
                    id=f"flag:zero_volume:{vol.id}",
                    kind="zero_volume",
                    severity="info",
                    subject_ids=[vol.id],
                    message=f"1024EX {network.value} reports 0 24h volume for {sym.venue_symbol}; the market "
                    "may be inactive or the field unpopulated",
                )
            )
    if F.OPEN_INTEREST in fields:
        col.observe(
            tp,
            sym,
            field="open_interest",
            raw=t.get("openInterest"),
            units=f"{asset} (base)",
            market_field=F.OPEN_INTEREST,
            raw_field="data.openInterest",
            source_ts=ts,
            note=note,
        )
    if F.FUNDING in fields:
        fp = col.get_json(
            src,
            f"{network.value}:perp:funding:{sym.venue_symbol}",
            f"{base_url}/funding-rate",
            check=require_success_envelope,
        )
        if fp.ok:
            fd = (fp.data or {}).get("data") or {}
            fts = ((fp.data or {}).get("meta") or {}).get("timestamp")
            rate = num(fd.get("fundingRate"))
            daily = num(fd.get("fundingRateDaily"))
            interval = interval_from_daily(rate, daily)
            obs = col.observe(
                fp,
                sym,
                field="funding_rate",
                raw=fd.get("fundingRate"),
                units=f"rate per {interval or '?'}h interval",
                market_field=F.FUNDING,
                raw_field="data.fundingRate",
                source_ts=fts,
                note=note,
            )
            col.observe(
                fp,
                sym,
                field="funding_rate_daily",
                raw=fd.get("fundingRateDaily"),
                units="rate per 24h",
                market_field=F.FUNDING,
                raw_field="data.fundingRateDaily",
                source_ts=fts,
                note=note,
            )
            basis = "inferred from fundingRateDaily / fundingRate" if interval else "unknown (daily rate missing)"
            col.funding.append(
                FundingInfo(sym.instrument_id, Venue.EX1024, network, asset, obs.id, obs.value, interval, basis)
            )
    if _wants(fields, F.ORDER_BOOK, F.LIQUIDITY):
        bp = col.get_json(
            src,
            f"{network.value}:perp:orderbook:{sym.venue_symbol}",
            f"{base_url}/orderbook",
            check=require_success_envelope,
        )
        if bp.ok:
            bd = (bp.data or {}).get("data") or {}
            bts = bd.get("timestamp") or ((bp.data or {}).get("meta") or {}).get("timestamp")
            col.books.append(
                Book(
                    sym.instrument_id,
                    Venue.EX1024,
                    network,
                    _levels(bd.get("bids"), 0, 1),
                    _levels(bd.get("asks"), 0, 1),
                    units,
                    asset,
                    parse_timestamp(bts),
                    bp,
                    "data.bids/asks",
                )
            )


# =============================================================================================
# Binance (official public mirror; api.binance.com and fapi.binance.com are geo-blocked here)
# =============================================================================================
def binance_spot(col: Collector, asset: str, fields: set[MarketField], requested_by: str) -> None:
    info = ASSETS.get(asset)
    sym = spot_symbol(asset)
    if info is not None and info.asset_class != "crypto":
        col.register(
            sym,
            status="unresolved",
            resolution="registry",
            requested_by=requested_by,
            note=f"Binance spot does not list {asset} (equity)",
        )
        return
    s = sym.venue_symbol
    tp = col.get_json("binance", f"spot:24hr:{s}", f"{BINANCE_MIRROR}/ticker/24hr", params={"symbol": s})
    if not tp.ok:
        col.register(sym, status="unavailable", resolution="registry", requested_by=requested_by, note=tp.error)
        return
    t = tp.data or {}
    col.register(
        sym,
        status="resolved",
        resolution="registry",
        requested_by=requested_by,
        title=f"{s} spot (Binance, via data-api.binance.vision)",
    )
    ts = t.get("closeTime")
    if _wants(fields, F.PRICE, F.MARK, F.ORACLE):
        col.observe(
            tp,
            sym,
            field="last_price",
            raw=t.get("lastPrice"),
            units="USDT",
            market_field=F.PRICE,
            raw_field="lastPrice",
            source_ts=ts,
            note="24h ticker; closeTime used as source timestamp",
        )
        if col.ctx.chat:
            if "priceChangePercent" in t:
                col.observe(
                    tp,
                    sym,
                    field="change_24h",
                    raw=t["priceChangePercent"],
                    scale=0.01,
                    units="fraction",
                    market_field=F.PRICE,
                    raw_field="priceChangePercent",
                    source_ts=ts,
                )
            for key, raw_fld in (("day_low", "lowPrice"), ("day_high", "highPrice")):
                if raw_fld in t:
                    col.observe(
                        tp,
                        sym,
                        field=key,
                        raw=t[raw_fld],
                        units="USDT",
                        market_field=F.PRICE,
                        raw_field=raw_fld,
                        source_ts=ts,
                    )
        bt = col.get_json(
            "binance", f"spot:bookTicker:{s}", f"{BINANCE_MIRROR}/ticker/bookTicker", params={"symbol": s}
        )
        if bt.ok:
            b = bt.data or {}
            col.observe(
                bt,
                sym,
                field="best_bid",
                raw=b.get("bidPrice"),
                units="USDT",
                market_field=F.PRICE,
                raw_field="bidPrice",
                note="bookTicker carries no timestamp",
            )
            col.observe(
                bt,
                sym,
                field="best_ask",
                raw=b.get("askPrice"),
                units="USDT",
                market_field=F.PRICE,
                raw_field="askPrice",
                note="bookTicker carries no timestamp",
            )
    if F.VOLUME in fields:
        col.observe(
            tp,
            sym,
            field="volume_24h_quote",
            raw=t.get("quoteVolume"),
            units="USDT",
            market_field=F.VOLUME,
            raw_field="quoteVolume",
            source_ts=ts,
        )
    if _wants(fields, F.ORDER_BOOK, F.LIQUIDITY):
        dp = col.get_json(
            "binance", f"spot:depth:{s}:100", f"{BINANCE_MIRROR}/depth", params={"symbol": s, "limit": 100}
        )
        if dp.ok and isinstance(dp.data, dict):
            col.books.append(
                Book(
                    sym.instrument_id,
                    Venue.BINANCE,
                    Network.MAINNET,
                    _levels(dp.data.get("bids"), 0, 1),
                    _levels(dp.data.get("asks"), 0, 1),
                    "USDT",
                    asset,
                    None,
                    dp,
                    "bids/asks",
                )
            )
    if F.VOLATILITY in fields:
        limit = min(1000, col.request.volatility_lookback_hours + 1)
        end_ms = int(col.as_of.timestamp() * 1000)
        kp = col.get_json(
            "binance",
            f"spot:klines:{s}:1h:{limit}",
            f"{BINANCE_MIRROR}/klines",
            params={"symbol": s, "interval": "1h", "limit": limit, "endTime": end_ms},
        )
        rows = kp.data if isinstance(kp.data, list) else []
        _candles_from_rows(col, kp, sym, rows=rows, t_key=0, close_key=4, close_time_key=6)
    if F.FUNDING in fields:
        fsym = VenueSymbol(
            Venue.BINANCE, InstrumentKind.PERPETUAL, Network.MAINNET, s, asset, "USDT", f"{asset}-USDT:perp:binance"
        )
        fp = col.get_json(
            "binance-futures", f"premiumIndex:{s}", f"{BINANCE_FUTURES}/premiumIndex", params={"symbol": s}
        )
        if not fp.ok:
            col.register(
                fsym,
                status="unavailable",
                resolution="registry",
                requested_by=requested_by,
                note=f"{fp.error or 'unavailable'}; fapi.binance.com returned HTTP 451 (location restriction) "
                "when verified on 2026-12-18, so Binance funding is unavailable from this deployment",
            )
        else:
            d = fp.data or {}
            col.register(
                fsym,
                status="resolved",
                resolution="registry",
                requested_by=requested_by,
                title=f"{s} USD-M perpetual (Binance)",
            )
            obs = col.observe(
                fp,
                fsym,
                field="funding_rate",
                raw=d.get("lastFundingRate"),
                units="rate per 8h interval",
                market_field=F.FUNDING,
                raw_field="lastFundingRate",
                source_ts=d.get("time"),
            )
            col.funding.append(
                FundingInfo(
                    fsym.instrument_id,
                    Venue.BINANCE,
                    Network.MAINNET,
                    asset,
                    obs.id,
                    obs.value,
                    8.0,
                    "Binance USD-M standard 8h interval",
                )
            )


# =============================================================================================
# OKX public (funding, mark, ticker, index)
# =============================================================================================
def _okx_check(data: Any) -> None:
    if not isinstance(data, dict) or str(data.get("code")) != "0" or not data.get("data"):
        raise SourceFetchError(f"OKX error code {data.get('code') if isinstance(data, dict) else '?'}", source="okx")


def okx_perp(col: Collector, asset: str, fields: set[MarketField], requested_by: str) -> None:
    sym = perp_symbol(Venue.OKX, asset, Network.MAINNET)
    assert sym is not None
    inst = sym.venue_symbol
    tp = col.get_json("okx", f"ticker:{inst}", f"{OKX}/market/ticker", params={"instId": inst}, check=_okx_check)
    if not tp.ok:
        col.register(sym, status="unavailable", resolution="registry", requested_by=requested_by, note=tp.error)
        return
    col.register(
        sym, status="resolved", resolution="registry", requested_by=requested_by, title=f"{inst} perpetual swap (OKX)"
    )
    t = (tp.data or {}).get("data", [{}])[0]
    if _wants(fields, F.PRICE, F.MARK):
        for fld, key in (("last_price", "last"), ("best_bid", "bidPx"), ("best_ask", "askPx")):
            col.observe(
                tp,
                sym,
                field=fld,
                raw=t.get(key),
                units="USDT",
                market_field=F.PRICE,
                raw_field=f"data[0].{key}",
                source_ts=t.get("ts"),
            )
        mp = col.get_json(
            "okx",
            f"mark:{inst}",
            f"{OKX}/public/mark-price",
            params={"instType": "SWAP", "instId": inst},
            check=_okx_check,
        )
        if mp.ok:
            m = (mp.data or {}).get("data", [{}])[0]
            col.observe(
                mp,
                sym,
                field="mark_price",
                raw=m.get("markPx"),
                units="USDT",
                market_field=F.MARK,
                raw_field="data[0].markPx",
                source_ts=m.get("ts"),
            )
    if F.VOLUME in fields:
        col.observe(
            tp,
            sym,
            field="volume_24h_base",
            raw=t.get("volCcy24h"),
            units=f"{asset} (base)",
            market_field=F.VOLUME,
            raw_field="data[0].volCcy24h",
            source_ts=t.get("ts"),
        )
    if F.FUNDING in fields:
        fp = col.get_json(
            "okx", f"funding:{inst}", f"{OKX}/public/funding-rate", params={"instId": inst}, check=_okx_check
        )
        if fp.ok:
            f = (fp.data or {}).get("data", [{}])[0]
            nxt, prev = num(f.get("fundingTime")), num(f.get("prevFundingTime"))
            interval = (nxt - prev) / 3_600_000 if nxt and prev and nxt > prev else None
            obs = col.observe(
                fp,
                sym,
                field="funding_rate",
                raw=f.get("fundingRate"),
                units=f"rate per {interval or '?'}h interval",
                market_field=F.FUNDING,
                raw_field="data[0].fundingRate",
                source_ts=f.get("ts"),
                note="current-period rate; settles at fundingTime",
            )
            col.funding.append(
                FundingInfo(
                    sym.instrument_id,
                    Venue.OKX,
                    Network.MAINNET,
                    asset,
                    obs.id,
                    obs.value,
                    interval,
                    "fundingTime - prevFundingTime",
                )
            )
    if _wants(fields, F.ORACLE, F.PRICE):
        isym = okx_index_symbol(asset)
        ixp = col.get_json(
            "okx",
            f"index:{isym.venue_symbol}",
            f"{OKX}/market/index-tickers",
            params={"instId": isym.venue_symbol},
            check=_okx_check,
        )
        if ixp.ok:
            col.register(
                isym,
                status="resolved",
                resolution="registry",
                requested_by=requested_by,
                title=f"{isym.venue_symbol} index (OKX)",
            )
            ix = (ixp.data or {}).get("data", [{}])[0]
            col.observe(
                ixp,
                isym,
                field="index_price",
                raw=ix.get("idxPx"),
                units="USDT",
                market_field=F.ORACLE,
                raw_field="data[0].idxPx",
                source_ts=ix.get("ts"),
            )


# =============================================================================================
# Chainlink feeds via public Ethereum JSON-RPC
# =============================================================================================
LATEST_ROUND_DATA = "0xfeaf968c"
DESCRIPTION = "0x7284e416"
DECIMALS = "0x313ce567"


def _rpc_check(data: Any) -> None:
    if not isinstance(data, dict) or "result" not in data or not str(data.get("result", "")).startswith("0x"):
        err = data.get("error") if isinstance(data, dict) else None
        raise SourceFetchError(f"eth_call failed: {err}", source="chainlink")


def _words(hexdata: str) -> list[int]:
    body = hexdata[2:]
    return [int(body[i : i + 64], 16) for i in range(0, len(body), 64) if len(body[i : i + 64]) == 64]


def _decode_string(hexdata: str) -> str:
    body = bytes.fromhex(hexdata[2:])
    if len(body) < 64:
        return ""
    length = int.from_bytes(body[32:64], "big")
    return body[64 : 64 + length].decode("utf-8", errors="replace")


def chainlink_oracle(col: Collector, asset: str, fields: set[MarketField], requested_by: str) -> None:
    sym = oracle_symbol(asset)
    if sym is None:
        return
    secret = col.ctx.settings.secret("ETH_RPC_URL")
    rpc = secret.get_secret_value() if secret else ETH_RPC_DEFAULT

    def call(data: str, resource: str) -> Any:
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "eth_call",
            "params": [{"to": sym.venue_symbol, "data": data}, "latest"],
        }
        return col.post_json("chainlink", resource, rpc, body, check=_rpc_check)

    desc_p = call(DESCRIPTION, f"ethereum:{sym.venue_symbol}:description")
    dec_p = call(DECIMALS, f"ethereum:{sym.venue_symbol}:decimals")
    round_p = call(LATEST_ROUND_DATA, f"ethereum:{sym.venue_symbol}:latestRoundData")
    if not round_p.ok:
        col.register(sym, status="unavailable", resolution="registry", requested_by=requested_by, note=round_p.error)
        return
    description = _decode_string(desc_p.data["result"]) if desc_p.ok else ""
    if desc_p.ok and asset not in description.upper().replace(" ", "").split("/")[0]:
        col.register(
            sym,
            status="unresolved",
            resolution="registry",
            requested_by=requested_by,
            note=f"feed description '{description}' does not match {asset}; feed not used",
        )
        return
    decimals = _words(dec_p.data["result"])[0] if dec_p.ok and _words(dec_p.data["result"]) else 8
    words = _words(round_p.data["result"])
    if len(words) < 5:
        col.register(
            sym,
            status="unavailable",
            resolution="registry",
            requested_by=requested_by,
            note="latestRoundData returned a malformed result",
        )
        return
    round_id, answer, _started, updated_at, _answered = words[:5]
    if answer >= 2**255:  # int256 negative answers are invalid for price feeds
        answer = answer - 2**256
    col.register(
        sym,
        status="resolved",
        resolution="registry",
        requested_by=requested_by,
        title=f"Chainlink {description or asset + ' / USD'} (Ethereum mainnet, {sym.venue_symbol})",
    )
    col.observe(
        round_p,
        sym,
        field="oracle_price",
        raw=answer,
        units="USD",
        market_field=F.ORACLE,
        raw_field="latestRoundData.answer",
        source_ts=updated_at,
        scale=10.0**-decimals,
        note=f"roundId {round_id}; decimals {decimals}; updates on deviation threshold or heartbeat",
    )
