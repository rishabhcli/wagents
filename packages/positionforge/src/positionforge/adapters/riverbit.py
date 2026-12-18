"""Riverbit testnet perpetuals (Hyperliquid-style ``POST /info``).

Read-only market data: mark, oracle, funding, open interest, volume, contract specs and the L2
book. Riverbit orders require EIP-712 signatures from an API wallet; PositionForge never holds
private keys, so Riverbit positions are always simulated against this live testnet book.
"""

from __future__ import annotations

import math
from typing import Any

from snowbank_core.errors import SourceFetchError
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from positionforge.adapters.common import (
    AdapterResult,
    book_view,
    default_fee_model,
    observed,
    to_float,
    unavailable_snapshot,
    worst_status,
)
from positionforge.schemas import ContractTerms, InstrumentKind, InstrumentRef, InstrumentSnapshot

SOURCE = "riverbit_testnet"
INFO_URL = "https://pre-api.riverbit.io/info"


def _post(ctx: RunContext, body: dict[str, Any]) -> LiveFetch:
    data, result = ctx.http.post_json(INFO_URL, source=SOURCE, json_body=body)
    return LiveFetch(data=data, endpoint=f"{INFO_URL} {body}", latency_ms=result.latency_ms)


def fetch_contexts(ctx: RunContext) -> SourcePayload:
    return ctx.gateway.fetch(SOURCE, "info:metaAndAssetCtxs", lambda: _post(ctx, {"type": "metaAndAssetCtxs"}))


def fetch_book(ctx: RunContext, coin: str) -> SourcePayload:
    return ctx.gateway.fetch(SOURCE, f"info:l2Book:{coin}", lambda: _post(ctx, {"type": "l2Book", "coin": coin}))


def tick_size_for(price: float, sz_decimals: int) -> float:
    """Riverbit/Hyperliquid price rule: <= 5 significant figures and <= (6 - szDecimals) decimals."""
    if price <= 0:
        return 10.0 ** -(6 - sz_decimals)
    sig_tick = 10.0 ** (math.floor(math.log10(price)) - 4)
    dec_tick = 10.0 ** -(6 - sz_decimals)
    return max(sig_tick, dec_tick)


def _find_coin(data: Any, coin: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    if not (isinstance(data, list) and len(data) == 2 and isinstance(data[0], dict) and isinstance(data[1], list)):
        raise SourceFetchError("metaAndAssetCtxs payload is malformed", source=SOURCE)
    universe = data[0].get("universe")
    if not isinstance(universe, list):
        raise SourceFetchError("metaAndAssetCtxs has no universe", source=SOURCE)
    for idx, asset in enumerate(universe):
        if isinstance(asset, dict) and str(asset.get("name", "")).upper() == coin.upper():
            ctx_row = data[1][idx] if idx < len(data[1]) and isinstance(data[1][idx], dict) else {}
            return asset, ctx_row
    return None


def load(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    fee = default_fee_model(ref.venue, InstrumentKind.PERPETUAL)
    coin = ref.symbol.strip().upper().removesuffix("-PERP").removesuffix("-USD")
    ctxs = fetch_contexts(ctx)
    if not ctxs.ok:
        return AdapterResult(
            unavailable_snapshot(ref, InstrumentKind.PERPETUAL, f"Riverbit contexts unavailable: {ctxs.error}", fee)
        )
    try:
        found = _find_coin(ctxs.data, coin)
    except SourceFetchError as exc:
        return AdapterResult(unavailable_snapshot(ref, InstrumentKind.PERPETUAL, exc.message, fee))
    if found is None:
        return AdapterResult(
            unavailable_snapshot(ref, InstrumentKind.PERPETUAL, f"coin '{coin}' is not listed on Riverbit testnet", fee)
        )
    asset, row = found
    issues: list[str] = []
    sz_decimals = int(asset.get("szDecimals") or 0)
    mark = to_float(row.get("markPx"))
    oracle = to_float(row.get("oraclePx"))
    funding = to_float(row.get("funding"))
    interval = to_float(row.get("fundingIntervalHours"))
    next_funding = parse_timestamp(row.get("nextFundingTime"))
    if funding is None:
        issues.append("funding is null on Riverbit testnet; funding cost treated as 0 and flagged")
    if mark is None:
        issues.append("markPx missing")

    book_payload = fetch_book(ctx, coin)
    books = []
    if book_payload.ok and isinstance(book_payload.data, dict):
        levels = book_payload.data.get("levels") or [[], []]
        bids = [(to_float(lv.get("px")) or 0.0, to_float(lv.get("sz")) or 0.0) for lv in (levels[0] or [])]
        asks = [(to_float(lv.get("px")) or 0.0, to_float(lv.get("sz")) or 0.0) for lv in (levels[1] or [])]
        books.append(
            book_view(
                book_payload,
                side_label="perp",
                bids=bids,
                asks=asks,
                source_timestamp=parse_timestamp(book_payload.data.get("time")),
                raw_field="levels",
            )
        )
        if not bids or not asks:
            issues.append("order book has an empty side")
    else:
        issues.append(f"order book unavailable: {book_payload.error}")

    status = str(asset.get("status") or "unknown")
    snap = InstrumentSnapshot(
        id=ref.id,
        venue=ref.venue,
        symbol=coin,
        kind=InstrumentKind.PERPETUAL,
        display_name=f"Riverbit testnet {coin} perpetual",
        underlying=coin,
        status=status,
        tradable=ref.tradable and status == "active" and mark is not None and bool(books),
        reference_price=observed(ctxs, mark, "USD", raw_field=f"assetCtxs[{coin}].markPx", raw_value=row.get("markPx")),
        oracle_price=observed(
            ctxs, oracle, "USD", raw_field=f"assetCtxs[{coin}].oraclePx", raw_value=row.get("oraclePx")
        ),
        funding_rate=observed(
            ctxs,
            funding,
            "fraction_per_interval",
            raw_field=f"assetCtxs[{coin}].funding",
            raw_value=row.get("funding"),
            note=f"interval {interval}h; next funding {next_funding.isoformat() if next_funding else 'n/a'}",
        ),
        funding_interval_hours=interval,
        open_interest=observed(
            ctxs, to_float(row.get("openInterest")), coin, raw_field=f"assetCtxs[{coin}].openInterest"
        ),
        volume_24h=observed(ctxs, to_float(row.get("dayNtlVlm")), "USD", raw_field=f"assetCtxs[{coin}].dayNtlVlm"),
        books=books,
        tick_size=tick_size_for(mark or 0.0, sz_decimals),
        lot_size=10.0**-sz_decimals,
        min_size=10.0**-sz_decimals,
        min_notional=10.0,
        max_leverage=to_float(asset.get("maxLeverage")),
        terms=ContractTerms(
            underlying=coin,
            reference_index="Riverbit testnet oraclePx / markPx",
            settlement_source="Riverbit testnet (continuous mark-to-market, no expiry)",
            terms_source="venue_reference",
        ),
        fee_model=fee,
        data_status=worst_status([ctxs.status, book_payload.status]),
        issues=[
            *issues,
            "tick size derived from the 5-significant-figure rule",
            "min notional 10 USD assumed (not published)",
        ],
    )
    return AdapterResult(snapshot=snap, extra={"next_funding_time": next_funding})
