"""1024EX perpetuals and binary event contracts (public REST, testnet and mainnet).

Mainnet is read-only for PositionForge (paper simulation). Testnet orders are handled by
``positionforge.execution.testnet`` and only with a configured HMAC key.
"""

from __future__ import annotations

import re
from typing import Any

from snowbank_core.errors import SourceFetchError
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from positionforge.adapters.common import (
    AdapterResult,
    book_view,
    default_fee_model,
    normalize_underlying,
    observed,
    to_float,
    unavailable_snapshot,
    worst_status,
)
from positionforge.schemas import ContractTerms, InstrumentKind, InstrumentRef, InstrumentSnapshot, Venue

BASES = {
    Venue.EX1024_TESTNET: "https://api-testnet-stable.1024ex.com",
    Venue.EX1024_MAINNET: "https://api-mainnet.1024ex.com",
}
PERP_RE = re.compile(r"^[A-Z0-9]{1,12}-USDC$")


def is_perp_symbol(symbol: str) -> bool:
    return bool(PERP_RE.match(symbol.strip().upper()))


def _source(venue: Venue) -> str:
    return venue.value


def _get(ctx: RunContext, venue: Venue, path: str, params: dict[str, Any] | None = None) -> LiveFetch:
    url = BASES[venue] + path
    data, result = ctx.http.get_json(url, source=_source(venue), params=params)
    if isinstance(data, dict) and data.get("success") is False:
        err = data.get("error") or {}
        raise SourceFetchError(
            f"1024EX error {err.get('code')}: {err.get('message')}", source=_source(venue), endpoint=result.url
        )
    return LiveFetch(data=data, endpoint=result.url, latency_ms=result.latency_ms)


def _fetch(
    ctx: RunContext, venue: Venue, resource: str, path: str, params: dict[str, Any] | None = None
) -> SourcePayload:
    return ctx.gateway.fetch(_source(venue), resource, lambda: _get(ctx, venue, path, params))


def _data(payload: SourcePayload) -> Any:
    raw = payload.data
    if isinstance(raw, dict) and "data" in raw and "success" in raw:
        return raw.get("data")
    return raw


# ------------------------------------------------------------------------------------------
# perpetuals
# ------------------------------------------------------------------------------------------
def load_perp(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    venue = ref.venue
    market = ref.symbol.strip().upper()
    fee = default_fee_model(venue, InstrumentKind.PERPETUAL)
    spec_p = _fetch(ctx, venue, f"perp:{market}:spec", f"/api/v1/perp/markets/{market}")
    ticker_p = _fetch(ctx, venue, f"perp:{market}:ticker", f"/api/v1/perp/markets/{market}/ticker")
    book_p = _fetch(ctx, venue, f"perp:{market}:orderbook", f"/api/v1/perp/markets/{market}/orderbook")
    if not ticker_p.ok:
        return AdapterResult(
            unavailable_snapshot(ref, InstrumentKind.PERPETUAL, f"ticker unavailable: {ticker_p.error}", fee)
        )
    spec = _data(spec_p) if spec_p.ok else {}
    tick = _data(ticker_p) or {}
    if not isinstance(tick, dict) or not isinstance(spec, dict):
        return AdapterResult(unavailable_snapshot(ref, InstrumentKind.PERPETUAL, "malformed 1024EX perp payload", fee))
    issues: list[str] = []
    books = []
    if book_p.ok and isinstance(_data(book_p), dict):
        b = _data(book_p)
        bids = [(to_float(x[0]) or 0.0, to_float(x[1]) or 0.0) for x in b.get("bids") or [] if len(x) >= 2]
        asks = [(to_float(x[0]) or 0.0, to_float(x[1]) or 0.0) for x in b.get("asks") or [] if len(x) >= 2]
        books.append(
            book_view(
                book_p,
                side_label="perp",
                bids=bids,
                asks=asks,
                source_timestamp=parse_timestamp(b.get("timestamp")),
                raw_field="data.bids/asks",
            )
        )
        mode = b.get("liquidityMode")
        if mode and mode != "normal":
            issues.append(f"1024EX liquidityMode={mode}: {b.get('liquidityModeReason')}")
    else:
        issues.append(f"order book unavailable: {book_p.error}")
    if spec.get("sessionDegraded"):
        issues.append("sessionDegraded=true: new risk may be capped by the venue")
    funding_ms = to_float(spec.get("fundingInterval"))
    interval_h = funding_ms / 3_600_000 if funding_ms else 8.0
    if not funding_ms:
        issues.append("fundingInterval not published; 8h assumed")
    status = str(spec.get("status") or "unknown")
    tradable_flag = bool(spec.get("tradable", True))
    base = str(spec.get("baseAsset") or market.split("-")[0])
    mark = to_float(tick.get("markPrice"))
    min_notional_e6 = to_float(spec.get("minNotionalE6"))
    snap = InstrumentSnapshot(
        id=ref.id,
        venue=venue,
        symbol=market,
        kind=InstrumentKind.PERPETUAL,
        display_name=f"1024EX {'testnet' if venue is Venue.EX1024_TESTNET else 'mainnet'} {market} perpetual",
        underlying=normalize_underlying(base),
        status=status,
        tradable=ref.tradable and status == "active" and tradable_flag and mark is not None and bool(books),
        reference_price=observed(ticker_p, mark, "USDC", raw_field="data.markPrice", raw_value=tick.get("markPrice")),
        oracle_price=observed(ticker_p, to_float(tick.get("indexPrice")), "USDC", raw_field="data.indexPrice"),
        funding_rate=observed(
            ticker_p,
            to_float(tick.get("fundingRate")),
            "fraction_per_interval",
            raw_field="data.fundingRate",
            note=f"interval {interval_h:g}h",
        ),
        funding_interval_hours=interval_h,
        open_interest=observed(ticker_p, to_float(tick.get("openInterest")), base, raw_field="data.openInterest"),
        volume_24h=observed(ticker_p, to_float(tick.get("volume24h")), base, raw_field="data.volume24h"),
        books=books,
        tick_size=to_float(spec.get("tickSize")),
        lot_size=to_float(spec.get("stepSize")),
        min_size=to_float(spec.get("minOrderSize")),
        min_notional=(min_notional_e6 / 1e6) if min_notional_e6 else None,
        max_leverage=to_float(spec.get("maxLeverage")),
        terms=ContractTerms(
            underlying=normalize_underlying(base),
            reference_index="1024EX indexPrice (multi-exchange composite)",
            settlement_source="1024EX (continuous mark-to-market, no expiry)",
            terms_source="venue_reference",
        ),
        fee_model=fee,
        data_status=worst_status([spec_p.status, ticker_p.status, book_p.status]),
        issues=issues,
    )
    return AdapterResult(snapshot=snap, extra={"next_funding_time": parse_timestamp(tick.get("nextFundingTime"))})


# ------------------------------------------------------------------------------------------
# binary event contracts
# ------------------------------------------------------------------------------------------
def load_prediction(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    venue = ref.venue
    market_id = ref.symbol.strip()
    fee = default_fee_model(venue, InstrumentKind.BINARY)
    detail_p = _fetch(ctx, venue, f"prediction:{market_id}:detail", f"/api/v1/prediction/markets/{market_id}")
    if not detail_p.ok:
        return AdapterResult(
            unavailable_snapshot(ref, InstrumentKind.BINARY, f"market detail unavailable: {detail_p.error}", fee)
        )
    d = _data(detail_p)
    if not isinstance(d, dict) or not d.get("marketId"):
        return AdapterResult(unavailable_snapshot(ref, InstrumentKind.BINARY, "malformed 1024EX market detail", fee))
    issues: list[str] = []
    market_type = str(d.get("marketType") or "")
    if market_type != "BINARY":
        return AdapterResult(
            unavailable_snapshot(
                ref,
                InstrumentKind.BINARY,
                f"1024EX market {market_id} is {market_type or 'unknown type'}; only BINARY markets are supported",
                fee,
            )
        )
    mid = str(d.get("marketId"))
    books = []
    statuses = [detail_p.status]
    book_payloads: dict[str, SourcePayload] = {}
    for idx, label in ((0, "yes"), (1, "no")):
        book_p = _fetch(
            ctx,
            venue,
            f"prediction:{mid}:orderbook:{idx}",
            f"/api/v1/prediction/markets/{mid}/orderbook",
            {"outcomeIndex": idx},
        )
        statuses.append(book_p.status)
        book_payloads[label] = book_p
        b = _data(book_p) if book_p.ok else None
        if isinstance(b, dict):
            bids = [(to_float(x.get("price")) or 0.0, to_float(x.get("shares")) or 0.0) for x in b.get("bids") or []]
            asks = [(to_float(x.get("price")) or 0.0, to_float(x.get("shares")) or 0.0) for x in b.get("asks") or []]
            books.append(
                book_view(
                    book_p,
                    side_label=label,
                    bids=bids,
                    asks=asks,
                    source_timestamp=parse_timestamp(b.get("lastUpdated")),
                    raw_field=f"data (outcomeIndex={idx})",
                )
            )
        else:
            issues.append(f"{label} order book unavailable: {book_p.error}")
    yes_book = next((b for b in books if b.side_label == "yes"), None)
    yes_mid = None
    if yes_book and yes_book.bids and yes_book.asks:
        yes_mid = (yes_book.bids[0].price + yes_book.asks[0].price) / 2
    status = str(d.get("status") or "unknown").lower()
    end_time = parse_timestamp(d.get("endTime"))
    resolution_time = parse_timestamp(d.get("resolutionTime"))
    creator_fee = to_float(d.get("creatorFeeBps"))
    if creator_fee:
        issues.append(f"market creatorFeeBps={creator_fee:g} (not included in the fee model)")
    question = str(d.get("question") or "")
    collection = str(d.get("collectionName") or "")
    title = f"{collection}: {question}" if collection and collection not in question else question
    rule_parts = [
        f"Question: {question}",
        f"Event: {collection}" if collection else "",
        f"Description: {d.get('description') or ''}",
        f"Resolution spec: {d.get('resolutionSpec') or ''}",
        f"End time: {d.get('endTime')}; resolution time: {d.get('resolutionTime')}; oracle: {d.get('oracleType')}",
    ]
    structured = ContractTerms(
        comparator="event",
        settlement_time=resolution_time or end_time,
        resolution_mechanism=f"{d.get('oracleType') or 'unknown'} oracle; challenge {d.get('challengeDurationSeconds')}s",
        terms_source="structured_fields",
    )
    snap = InstrumentSnapshot(
        id=ref.id,
        venue=venue,
        symbol=mid,
        kind=InstrumentKind.BINARY,
        display_name=f"1024EX {'testnet' if venue is Venue.EX1024_TESTNET else 'mainnet'} event: {title}"[:200],
        underlying=None,
        status=status,
        tradable=ref.tradable and status == "active" and bool(books),
        reference_price=observed(
            book_payloads["yes"],
            yes_mid,
            "probability",
            raw_field="orderbook(outcomeIndex=0) best bid/ask mid",
            note="mid of best YES bid/ask",
        )
        if yes_mid is not None
        else None,
        open_interest=observed(
            detail_p, (to_float(d.get("openInterestE6")) or 0) / 1e6, "USDC", raw_field="data.openInterestE6"
        ),
        volume_24h=observed(
            detail_p,
            (to_float(d.get("totalVolumeE6")) or 0) / 1e6,
            "USDC",
            raw_field="data.totalVolumeE6",
            note="total volume (24h volume not in detail payload)",
        ),
        books=books,
        tick_size=0.001,
        lot_size=1.0,
        min_size=1.0,
        terms=None,
        fee_model=fee,
        data_status=worst_status(statuses),
        issues=issues,
    )
    return AdapterResult(
        snapshot=snap,
        rule_text="\n".join(p for p in rule_parts if p),
        structured_terms=structured,
        extra={"polymarket_slug": d.get("polymarketMarketSlug") or d.get("polymarketSlug")},
    )


def load(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    if ref.kind is InstrumentKind.PERPETUAL or (ref.kind is None and is_perp_symbol(ref.symbol)):
        return load_perp(ctx, ref)
    return load_prediction(ctx, ref)
