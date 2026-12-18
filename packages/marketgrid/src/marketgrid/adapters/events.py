"""Event-contract adapters: Kalshi, Polymarket (Gamma + CLOB) and 1024EX prediction markets.

Discovery functions return lightweight candidate records; ``collect_*`` functions fetch quotes,
books and rule text for chosen contracts and register :class:`EventContract` records.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from snowbank_core.timeutil import parse_timestamp

from marketgrid.adapters.common import Book, Collector, EventContract, num, require_success_envelope
from marketgrid.registry import ASSETS, VenueSymbol, event_id
from marketgrid.schemas import InstrumentKind, MarketField, Network, Venue

F = MarketField
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
EX1024_BASE = {
    Network.MAINNET: "https://api-mainnet.1024ex.com",
    Network.TESTNET: "https://api-testnet-stable.1024ex.com",
}
ET = ZoneInfo("America/New_York")


@dataclass
class Candidate:
    venue: Venue
    network: Network | None
    contract_id: str
    title: str
    close_time: datetime | None
    strike: float | None
    asset: str | None
    raw: dict[str, Any]
    group_key: str | None = None
    listing_resource: str | None = None


def _side(rows: Any, price_key: str | int, size_key: str | int, *, best_high: bool) -> list[tuple[float, float]]:
    """Clean, sorted book side: drops levels with missing/non-positive price or size."""
    out: list[tuple[float, float]] = []
    for row in rows or []:
        try:
            price, size = num(row[price_key]), num(row[size_key])
        except (KeyError, IndexError, TypeError):
            continue
        if price is not None and size is not None and price > 0 and size > 0:
            out.append((price, size))
    return sorted(out, key=lambda r: -r[0] if best_high else r[0])


def _event_symbol(venue: Venue, contract_id: str, asset: str | None, network: Network | None) -> VenueSymbol:
    return VenueSymbol(
        venue,
        InstrumentKind.EVENT_CONTRACT,
        network or Network.MAINNET,
        contract_id,
        asset,
        "probability",
        event_id(venue, contract_id, network),
    )


# =============================================================================================
# Kalshi
# =============================================================================================
def kalshi_series_candidates(col: Collector, series: str) -> list[Candidate]:
    payload = col.get_json(
        "kalshi",
        f"markets:{series}:open",
        f"{KALSHI}/markets",
        params={"series_ticker": series, "status": "open", "limit": 1000},
    )
    if not payload.ok:
        return []
    out = []
    for m in (payload.data or {}).get("markets", []) or []:
        asset = next((a.symbol for a in ASSETS.values() if series in a.kalshi_series), None)
        out.append(
            Candidate(
                Venue.KALSHI,
                Network.MAINNET,
                m.get("ticker", ""),
                m.get("title", ""),
                parse_timestamp(m.get("close_time")),
                num(m.get("floor_strike")),
                asset,
                m,
                group_key=f"kalshi:{m.get('event_ticker')}",
                listing_resource=f"markets:{series}:open",
            )
        )
    return out


def kalshi_market_candidate(col: Collector, ticker: str) -> Candidate | None:
    payload = col.get_json("kalshi", f"market:{ticker}", f"{KALSHI}/markets/{ticker}")
    if not payload.ok:
        return None
    m = (payload.data or {}).get("market") or {}
    series = ticker.split("-")[0]
    asset = next((a.symbol for a in ASSETS.values() if series in a.kalshi_series), None)
    return Candidate(
        Venue.KALSHI,
        Network.MAINNET,
        m.get("ticker", ticker),
        m.get("title", ""),
        parse_timestamp(m.get("close_time")),
        num(m.get("floor_strike")),
        asset,
        m,
        group_key=f"kalshi:{m.get('event_ticker')}",
        listing_resource=f"market:{ticker}",
    )


def collect_kalshi(col: Collector, cand: Candidate, requested_by: str, resolution: str = "discovery") -> None:
    m = cand.raw
    ticker = cand.contract_id
    sym = _event_symbol(Venue.KALSHI, ticker, cand.asset, Network.MAINNET)
    listing = col._memo.get(("kalshi", cand.listing_resource or ""))
    if listing is None:
        listing = col.get_json("kalshi", f"market:{ticker}", f"{KALSHI}/markets/{ticker}")
    title = f"{m.get('title', '')} — {m.get('yes_sub_title') or m.get('subtitle') or ticker}".strip(" —")
    col.register(sym, status="resolved", resolution=resolution, requested_by=requested_by, title=title)
    raw_prefix = (
        f"markets[ticker={ticker}]"
        if cand.listing_resource and cand.listing_resource.startswith("markets:")
        else "market"
    )
    ts = None  # Kalshi market objects carry no quote timestamp; retrieval time is used and labelled as a proxy
    note = f"no quote timestamp in Kalshi market object (updated_time {m.get('updated_time')} tracks metadata changes)"
    yes_bid = col.observe(
        listing,
        sym,
        field="yes_bid",
        raw=m.get("yes_bid_dollars"),
        units="probability (USD per $1 contract)",
        market_field=F.ODDS,
        raw_field=f"{raw_prefix}.yes_bid_dollars",
        source_ts=ts,
        note=note,
    )
    yes_ask = col.observe(
        listing,
        sym,
        field="yes_ask",
        raw=m.get("yes_ask_dollars"),
        units="probability (USD per $1 contract)",
        market_field=F.ODDS,
        raw_field=f"{raw_prefix}.yes_ask_dollars",
        source_ts=ts,
        note=note,
    )
    last = col.observe(
        listing,
        sym,
        field="last_price",
        raw=m.get("last_price_dollars"),
        units="probability (USD per $1 contract)",
        market_field=F.ODDS,
        raw_field=f"{raw_prefix}.last_price_dollars",
        source_ts=ts,
        note=note,
    )
    col.observe(
        listing,
        sym,
        field="volume_24h",
        raw=m.get("volume_24h_fp"),
        units="contracts",
        market_field=F.VOLUME,
        raw_field=f"{raw_prefix}.volume_24h_fp",
        source_ts=ts,
        note=note,
    )
    col.observe(
        listing,
        sym,
        field="open_interest",
        raw=m.get("open_interest_fp"),
        units="contracts",
        market_field=F.OPEN_INTEREST,
        raw_field=f"{raw_prefix}.open_interest_fp",
        source_ts=ts,
        note=note,
    )
    book_p = col.get_json("kalshi", f"orderbook:{ticker}", f"{KALSHI}/markets/{ticker}/orderbook")
    if book_p.ok:
        ob = (book_p.data or {}).get("orderbook_fp") or {}
        # Kalshi publishes resting bids for YES and for NO; a NO bid at p is a YES offer at 1 - p.
        bids = [(p, q) for p, q in _side(ob.get("yes_dollars"), 0, 1, best_high=True) if p < 1]
        asks = sorted(
            ((round(1 - p, 6), q) for p, q in _side(ob.get("no_dollars"), 0, 1, best_high=True) if p < 1),
            key=lambda r: r[0],
        )
        col.books.append(
            Book(
                sym.instrument_id,
                Venue.KALSHI,
                Network.MAINNET,
                bids,
                asks,
                "probability",
                "contracts",
                None,
                book_p,
                "orderbook_fp.yes_dollars / 1 - orderbook_fp.no_dollars",
            )
        )
    event_ticker = m.get("event_ticker")
    event_p = (
        col.get_json("kalshi", f"event:{event_ticker}", f"{KALSHI}/events/{event_ticker}") if event_ticker else None
    )
    event = (event_p.data or {}).get("event", {}) if event_p is not None and event_p.ok else {}
    rules = "\n\n".join(part for part in (m.get("rules_primary"), m.get("rules_secondary")) if part)
    structured = {
        "strike_type": m.get("strike_type"),
        "floor_strike": m.get("floor_strike"),
        "cap_strike": m.get("cap_strike"),
        "close_time": m.get("close_time"),
        "expected_expiration_time": m.get("expected_expiration_time"),
        "latest_expiration_time": m.get("latest_expiration_time"),
        "can_close_early": m.get("can_close_early"),
        "settlement_timer_seconds": m.get("settlement_timer_seconds"),
        "event_ticker": event_ticker,
        "event_sub_title": event.get("sub_title"),
        "settlement_sources": event.get("settlement_sources") or [],
    }
    col.contracts[sym.instrument_id] = EventContract(
        sym.instrument_id,
        Venue.KALSHI,
        Network.MAINNET,
        ticker,
        title,
        cand.asset,
        rules,
        structured,
        listing,
        close_time=parse_timestamp(m.get("close_time")),
        yes_bid_id=yes_bid.id,
        yes_ask_id=yes_ask.id,
        last_id=last.id,
        group_key=cand.group_key,
        source_url=(structured["settlement_sources"][0].get("url") if structured["settlement_sources"] else None),
    )


# =============================================================================================
# Polymarket
# =============================================================================================
def polymarket_daily_slug(asset: str, day: datetime) -> str | None:
    info = ASSETS.get(asset)
    if info is None or not info.polymarket_name:
        return None
    local = day.astimezone(ET)
    return f"{info.polymarket_name}-above-on-{local.strftime('%B').lower()}-{local.day}-{local.year}"


def _strike_from_title(text: str | None) -> float | None:
    if not text:
        return None
    match = re.search(r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*([kKmM])?", text.replace("$", ""))
    if not match:
        return None
    value = float(match.group(1).replace(",", ""))
    mult = {"k": 1e3, "m": 1e6}.get((match.group(2) or "").lower(), 1.0)
    return value * mult


def polymarket_event_candidates(col: Collector, slug: str, asset: str | None) -> list[Candidate]:
    payload = col.get_json("polymarket", f"event:{slug}", f"{GAMMA}/events", params={"slug": slug})
    if not payload.ok or not isinstance(payload.data, list) or not payload.data:
        return []
    event = payload.data[0]
    out = []
    for m in event.get("markets", []) or []:
        if m.get("closed") or not m.get("active", True):
            continue
        out.append(
            Candidate(
                Venue.POLYMARKET,
                Network.MAINNET,
                str(m.get("id")),
                m.get("question", ""),
                parse_timestamp(m.get("endDate")),
                _strike_from_title(m.get("groupItemTitle")),
                asset,
                {
                    **m,
                    "_event": {
                        k: event.get(k) for k in ("slug", "title", "description", "endDate", "resolutionSource")
                    },
                },
                group_key=f"polymarket:{slug}",
                listing_resource=f"event:{slug}",
            )
        )
    return out


def polymarket_search_candidates(col: Collector, query: str) -> list[Candidate]:
    payload = col.get_json(
        "polymarket",
        f"search:{query.lower()}",
        f"{GAMMA}/public-search",
        params={"q": query, "events_status": "active", "limit_per_type": 10},
    )
    if not payload.ok or not isinstance(payload.data, dict):
        return []
    out = []
    for ev in payload.data.get("events", []) or []:
        for m in ev.get("markets", []) or []:
            if m.get("closed"):
                continue
            out.append(
                Candidate(
                    Venue.POLYMARKET,
                    Network.MAINNET,
                    str(m.get("id")),
                    m.get("question", ""),
                    parse_timestamp(m.get("endDate")),
                    _strike_from_title(m.get("groupItemTitle")),
                    None,
                    {
                        **m,
                        "_event": {
                            k: ev.get(k) for k in ("slug", "title", "description", "endDate", "resolutionSource")
                        },
                    },
                    group_key=f"polymarket:{ev.get('slug')}",
                    listing_resource=f"search:{query.lower()}",
                )
            )
    return out


def collect_polymarket(col: Collector, cand: Candidate, requested_by: str, resolution: str = "discovery") -> None:
    m = cand.raw
    sym = _event_symbol(Venue.POLYMARKET, cand.contract_id, cand.asset, Network.MAINNET)
    listing = col._memo.get(("polymarket", cand.listing_resource or ""))
    if listing is None:
        return
    col.register(sym, status="resolved", resolution=resolution, requested_by=requested_by, title=m.get("question"))
    ts = m.get("updatedAt")
    note = "Gamma market summary; updatedAt used as source timestamp"
    prefix = f"markets[id={cand.contract_id}]"
    yes_bid = col.observe(
        listing,
        sym,
        field="gamma_best_bid",
        raw=m.get("bestBid"),
        units="probability (USDC per share)",
        market_field=F.ODDS,
        raw_field=f"{prefix}.bestBid",
        source_ts=ts,
        note=note,
    )
    yes_ask = col.observe(
        listing,
        sym,
        field="gamma_best_ask",
        raw=m.get("bestAsk"),
        units="probability (USDC per share)",
        market_field=F.ODDS,
        raw_field=f"{prefix}.bestAsk",
        source_ts=ts,
        note=note,
    )
    last = col.observe(
        listing,
        sym,
        field="last_price",
        raw=m.get("lastTradePrice"),
        units="probability (USDC per share)",
        market_field=F.ODDS,
        raw_field=f"{prefix}.lastTradePrice",
        source_ts=ts,
        note=note,
    )
    col.observe(
        listing,
        sym,
        field="volume_24h",
        raw=m.get("volume24hr"),
        units="USDC",
        market_field=F.VOLUME,
        raw_field=f"{prefix}.volume24hr",
        source_ts=ts,
        note=note,
    )
    col.observe(
        listing,
        sym,
        field="liquidity",
        raw=m.get("liquidity"),
        units="USDC",
        market_field=F.LIQUIDITY,
        raw_field=f"{prefix}.liquidity",
        source_ts=ts,
        note=note,
    )
    try:
        tokens = json.loads(m.get("clobTokenIds") or "[]")
    except (TypeError, json.JSONDecodeError):
        tokens = []
    if tokens:
        bp = col.get_json("polymarket-clob", f"book:{tokens[0]}", f"{CLOB}/book", params={"token_id": tokens[0]})
        if bp.ok and isinstance(bp.data, dict):
            bids = _side(bp.data.get("bids"), "price", "size", best_high=True)
            asks = _side(bp.data.get("asks"), "price", "size", best_high=False)
            book_ts = bp.data.get("timestamp")
            if bids:
                yes_bid = col.observe(
                    bp,
                    sym,
                    field="yes_bid",
                    raw=bids[0][0],
                    units="probability (USDC per share)",
                    market_field=F.ODDS,
                    raw_field="bids[best].price",
                    source_ts=book_ts,
                    note="CLOB order book for the YES token",
                )
            if asks:
                yes_ask = col.observe(
                    bp,
                    sym,
                    field="yes_ask",
                    raw=asks[0][0],
                    units="probability (USDC per share)",
                    market_field=F.ODDS,
                    raw_field="asks[best].price",
                    source_ts=book_ts,
                    note="CLOB order book for the YES token",
                )
            col.books.append(
                Book(
                    sym.instrument_id,
                    Venue.POLYMARKET,
                    Network.MAINNET,
                    bids,
                    asks,
                    "probability",
                    "shares",
                    parse_timestamp(bp.data.get("timestamp")),
                    bp,
                    "bids/asks (YES token)",
                )
            )
    ev = m.get("_event") or {}
    rules = m.get("description") or ev.get("description") or ""
    structured = {
        "end_date": m.get("endDate"),
        "group_item_title": m.get("groupItemTitle"),
        "strike_from_title": cand.strike,
        "resolution_source": m.get("resolutionSource") or ev.get("resolutionSource") or None,
        "fees_enabled": m.get("feesEnabled"),
        "taker_base_fee": m.get("takerBaseFee"),
        "neg_risk": m.get("negRisk"),
        "event_slug": ev.get("slug"),
        "event_title": ev.get("title"),
        "order_price_min_tick_size": m.get("orderPriceMinTickSize"),
    }
    col.contracts[sym.instrument_id] = EventContract(
        sym.instrument_id,
        Venue.POLYMARKET,
        Network.MAINNET,
        cand.contract_id,
        m.get("question", ""),
        cand.asset,
        rules,
        structured,
        listing,
        close_time=parse_timestamp(m.get("endDate")),
        yes_bid_id=yes_bid.id,
        yes_ask_id=yes_ask.id,
        last_id=last.id,
        group_key=cand.group_key,
        source_url=f"https://polymarket.com/event/{ev.get('slug')}" if ev.get("slug") else None,
    )


# =============================================================================================
# 1024EX prediction markets
# =============================================================================================
def ex1024_search_candidates(col: Collector, network: Network, query: str) -> list[Candidate]:
    base = f"{EX1024_BASE[network]}/api/v1/prediction"
    payload = col.get_json(
        "1024ex",
        f"{network.value}:prediction:search:{query.lower()}",
        f"{base}/search",
        params={"q": query, "limit": 50},
        check=require_success_envelope,
    )
    if not payload.ok:
        return []
    out = []
    for m in (payload.data or {}).get("data", []) or []:
        if str(m.get("status", "")).upper() not in {"ACTIVE", "OPEN", ""}:
            continue
        question = m.get("question") or ""
        desc = m.get("description") or ""
        title = desc if ("___" in question or len(question) < 25) and desc else question
        out.append(
            Candidate(
                Venue.EX1024,
                network,
                str(m.get("marketId")),
                title,
                parse_timestamp(m.get("endTime")),
                None,
                None,
                m,
                group_key=None,
                listing_resource=f"{network.value}:prediction:search:{query.lower()}",
            )
        )
    return out


def collect_ex1024_market(col: Collector, cand: Candidate, requested_by: str, resolution: str = "discovery") -> None:
    network = cand.network or Network.MAINNET
    base = f"{EX1024_BASE[network]}/api/v1/prediction/markets/{cand.contract_id}"
    sym = _event_symbol(Venue.EX1024, cand.contract_id, cand.asset, network)
    dp = col.get_json(
        "1024ex", f"{network.value}:prediction:market:{cand.contract_id}", base, check=require_success_envelope
    )
    if not dp.ok:
        col.register(sym, status="unavailable", resolution=resolution, requested_by=requested_by, note=dp.error)
        return
    d = (dp.data or {}).get("data") or {}
    question = d.get("question") or cand.title
    desc = d.get("description") or ""
    title = desc if ("___" in question or len(question) < 25) and desc else question
    col.register(
        sym,
        status="resolved",
        resolution=resolution,
        requested_by=requested_by,
        title=f"{title} (1024EX {network.value})",
    )
    op = col.get_json(
        "1024ex",
        f"{network.value}:prediction:outcomes:{cand.contract_id}",
        f"{base}/outcomes",
        check=require_success_envelope,
    )
    labels: list[str] = []
    if op.ok:
        ots = ((op.data or {}).get("meta") or {}).get("timestamp")
        for o in sorted((op.data or {}).get("data") or [], key=lambda o: o.get("outcomeIndex", 0)):
            label = str(o.get("label") or o.get("outcomeIndex"))
            labels.append(label)
            col.observe(
                op,
                sym,
                field=f"outcome_price:{label}",
                raw=o.get("priceE6"),
                units="probability",
                market_field=F.ODDS,
                raw_field=f"data[outcomeIndex={o.get('outcomeIndex')}].priceE6",
                source_ts=ots,
                scale=1e-6,
                note="priceE6 / 1e6; response time used as timestamp",
            )
    bp = col.get_json(
        "1024ex",
        f"{network.value}:prediction:orderbook:{cand.contract_id}:0",
        f"{base}/orderbook",
        params={"outcomeIndex": 0},
        check=require_success_envelope,
    )
    yes_bid_id = yes_ask_id = None
    if bp.ok:
        bd = (bp.data or {}).get("data") or {}
        bts = bd.get("lastUpdated") or ((bp.data or {}).get("meta") or {}).get("timestamp")
        bids = _side(bd.get("bids"), "price", "shares", best_high=True)
        asks = _side(bd.get("asks"), "price", "shares", best_high=False)
        first = labels[0] if labels else "outcome 0"
        yes_bid_id = col.observe(
            bp,
            sym,
            field="yes_bid",
            raw=bids[0][0] if bids else None,
            units=f"probability ({first})",
            market_field=F.ODDS,
            raw_field="data.bids[0].price",
            source_ts=bts,
        ).id
        yes_ask_id = col.observe(
            bp,
            sym,
            field="yes_ask",
            raw=asks[0][0] if asks else None,
            units=f"probability ({first})",
            market_field=F.ODDS,
            raw_field="data.asks[0].price",
            source_ts=bts,
        ).id
        col.books.append(
            Book(
                sym.instrument_id,
                Venue.EX1024,
                network,
                bids,
                asks,
                "probability",
                "shares",
                parse_timestamp(bts),
                bp,
                "data.bids/asks (outcome 0)",
            )
        )
    sp = col.get_json(
        "1024ex",
        f"{network.value}:prediction:stats:{cand.contract_id}",
        f"{base}/stats",
        check=require_success_envelope,
    )
    if sp.ok:
        st = (sp.data or {}).get("data") or {}
        sts = ((sp.data or {}).get("meta") or {}).get("timestamp")
        col.observe(
            sp,
            sym,
            field="volume_24h",
            raw=st.get("volume24hE6"),
            units="USDC",
            market_field=F.VOLUME,
            raw_field="data.volume24hE6",
            source_ts=sts,
            scale=1e-6,
        )
        col.observe(
            sp,
            sym,
            field="total_volume",
            raw=st.get("totalVolumeE6"),
            units="USDC",
            market_field=F.VOLUME,
            raw_field="data.totalVolumeE6",
            source_ts=sts,
            scale=1e-6,
        )
    structured = {
        "market_type": d.get("marketType"),
        "num_outcomes": d.get("numOutcomes"),
        "outcome_labels": labels,
        "end_time": d.get("endTime"),
        "resolution_time": d.get("resolutionTime"),
        "finalization_deadline": d.get("finalizationDeadline"),
        "oracle_type": d.get("oracleType"),
        "challenge_duration_seconds": d.get("challengeDurationSeconds"),
        "creator_fee_bps": d.get("creatorFeeBps"),
        "status": d.get("status"),
        "question": question,
        "description": desc,
    }
    col.contracts[sym.instrument_id] = EventContract(
        sym.instrument_id,
        Venue.EX1024,
        network,
        cand.contract_id,
        title,
        cand.asset,
        d.get("resolutionSpec") or "",
        structured,
        dp,
        close_time=parse_timestamp(d.get("endTime")),
        yes_bid_id=yes_bid_id,
        yes_ask_id=yes_ask_id,
        group_key=None,
        source_url=d.get("url"),
    )


# =============================================================================================
# selection helpers (deterministic)
# =============================================================================================
def choose_expiry(cands: list[Candidate], deadline: datetime | None, as_of: datetime) -> datetime | None:
    times = sorted({c.close_time for c in cands if c.close_time is not None})
    if not times:
        return None
    floor = deadline or (as_of + timedelta(minutes=10))
    after = [t for t in times if t >= floor]
    return after[0] if after else times[-1]


def nearest_strikes(cands: list[Candidate], spot: float | None, n: int) -> list[Candidate]:
    with_strike = [c for c in cands if c.strike is not None]
    if spot is None or not with_strike:
        return sorted(cands, key=lambda c: c.contract_id)[:n]
    return sorted(with_strike, key=lambda c: (abs((c.strike or 0) - spot), c.contract_id))[:n]
