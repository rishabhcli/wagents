"""Paper Hyperliquid perpetuals and independent read-only USD references."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from snowbank_core.marketdata import calendar, coinbase, deribit, kraken, stats, yahoo
from snowbank_core.marketdata import hyperliquid as hl
from snowbank_core.marketdata.client import daily_chart, read
from snowbank_core.runtime import RunContext

from positionforge.adapters.common import (
    AdapterResult,
    book_view,
    default_fee_model,
    observed,
    unavailable_snapshot,
    worst_status,
)
from positionforge.adapters.riverbit import tick_size_for
from positionforge.schemas import ContractTerms, InstrumentKind, InstrumentRef, InstrumentSnapshot, Venue

REFERENCE_VENUES = {Venue.BINANCE, Venue.YAHOO, Venue.COINBASE, Venue.KRAKEN, Venue.DERIBIT}


def perp(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    kind = InstrumentKind.PERPETUAL
    fee = default_fee_model(ref.venue, kind)
    coin = hl.perp_coin(ref.symbol)
    underlying = coin.removeprefix("xyz:")
    p, assets = read(
        ctx, hl.meta_and_asset_ctxs(dex="xyz" if coin.startswith("xyz:") else ""), hl.parse_meta_and_asset_ctxs
    )
    asset = (assets or {}).get(coin)

    def unavailable(reason: str) -> AdapterResult:
        return AdapterResult(unavailable_snapshot(ref, kind, reason, fee))

    if not asset or asset.delisted:
        return unavailable(p.error or f"No active Hyperliquid perpetual for {coin}")
    if not asset.mark or asset.mark <= 0 or asset.size_decimals is None or not 0 <= asset.size_decimals <= 6:
        return unavailable("Missing or invalid Hyperliquid mark or size precision")
    if asset.funding_rate is None:
        return unavailable("Missing Hyperliquid hourly funding rate")
    bp, book = read(ctx, hl.l2_book(coin), hl.parse_l2_book)
    if not book or bp.data.get("coin") != coin or not book.time:
        return unavailable(bp.error or "Missing, mismatched or untimestamped Hyperliquid book")
    if not book.best_ask or not book.best_bid or book.best_bid >= book.best_ask:
        return unavailable("Hyperliquid book is crossed, locked or one-sided")
    lot = 10.0**-asset.size_decimals
    snap = InstrumentSnapshot(
        id=ref.id,
        venue=ref.venue,
        symbol=coin,
        kind=kind,
        display_name=f"Hyperliquid {coin} perpetual (paper)",
        underlying=underlying,
        status="active",
        tradable=ref.tradable,
        reference_price=observed(p, asset.mark, "USD", raw_field=asset.raw_path("markPx")),
        oracle_price=observed(p, asset.oracle, "USD", raw_field=asset.raw_path("oraclePx")),
        funding_rate=observed(
            p,
            asset.funding_rate,
            "fraction_per_interval",
            raw_field=asset.raw_path("funding"),
            note="Hourly settlement",
        ),
        funding_interval_hours=hl.FUNDING_INTERVAL_HOURS,
        open_interest=observed(p, asset.open_interest, underlying, raw_field=asset.raw_path("openInterest")),
        volume_24h=observed(p, asset.day_notional_volume, "USD", raw_field=asset.raw_path("dayNtlVlm")),
        books=[
            book_view(
                bp, side_label="perp", bids=book.bids, asks=book.asks, source_timestamp=book.time, raw_field="levels"
            )
        ],
        tick_size=min(1.0, tick_size_for(asset.mark, asset.size_decimals)),
        lot_size=lot,
        min_size=lot,
        min_notional=10,
        max_leverage=asset.max_leverage,
        terms=ContractTerms(
            underlying=underlying,
            reference_index="Hyperliquid oraclePx / markPx",
            settlement_source="Hyperliquid continuous mark",
            terms_source="venue_reference",
        ),
        data_status=worst_status([p.status, bp.status]),
        fee_model=fee,
        issues=["Paper simulation only. Assumed minimum notional 10 USD."],
    )
    return AdapterResult(snapshot=snap)


def reference(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    kind = InstrumentKind.REFERENCE
    fee = default_fee_model(ref.venue, kind)
    symbol = ref.symbol.strip().upper()
    asset = (
        symbol
        if ref.venue is Venue.YAHOO
        else re.sub(r"[-_/]?USD$", "", symbol).replace("XBT", "BTC").replace("XDG", "DOGE")
    )
    if not re.fullmatch(r"\^?[A-Z0-9][A-Z0-9.-]{0,14}", asset):
        return AdapterResult(unavailable_snapshot(ref, kind, "Invalid reference symbol", fee))
    chart = None
    if ref.venue is Venue.YAHOO:
        p, chart = daily_chart(ctx, symbol)
        value = (
            observed(
                p,
                chart.price,
                "USD",
                raw_field="meta.regularMarketPrice",
                source_timestamp=chart.price_time,
                note="Regular session reference",
            )
            if chart and chart.price_time and chart.asset_class != "crypto"
            else None
        )
    elif ref.venue is Venue.COINBASE:
        p, t = read(ctx, coinbase.ticker(coinbase.product_id(asset)), coinbase.parse_ticker)
        value = (
            observed(p, t.price, "USD", raw_field="price", source_timestamp=t.time, note="Last USD trade")
            if t
            else None
        )
    elif ref.venue is Venue.KRAKEN:
        p, k = read(ctx, kraken.ticker(kraken.pair(asset)), lambda data: kraken.parse_ticker(data, asset))
        value = (
            observed(
                p, k.last, "USD", raw_field=f"result.{k.pair_key}.c[0]", note="Last USD trade, retrieval time proxy"
            )
            if k
            else None
        )
    else:
        p, index = read(ctx, deribit.index_price(asset), deribit.parse_index_price)
        value = (
            observed(
                p,
                index.index_price,
                "USD",
                raw_field="result.index_price",
                source_timestamp=index.time,
                note="Deribit USD index",
            )
            if index
            else None
        )
    if not value or value.value <= 0:
        return AdapterResult(
            unavailable_snapshot(ref, kind, p.error or "Missing USD reference", fee), extra={"chart": chart}
        )
    return AdapterResult(
        InstrumentSnapshot(
            id=ref.id,
            venue=ref.venue,
            symbol=symbol,
            kind=kind,
            underlying=asset,
            status="reference",
            display_name=f"{ref.venue.value} {asset} (reference only)",
            tradable=False,
            fee_model=fee,
            reference_price=value,
            data_status=p.status,
        ),
        extra={"chart": chart},
    )


def daily_series(
    ctx: RunContext, asset: str, as_of: datetime, result: AdapterResult | None = None
) -> list[tuple[datetime, float]]:
    """For a mixed portfolio align completed stock sessions with completed UTC crypto days."""
    chart: yahoo.Chart | None
    if result:
        chart = result.extra.get("chart")
        ref = result.snapshot.reference_price
        captured = ref.provenance.retrieved_at if ref else None
    else:
        p, chart = daily_chart(ctx, f"{asset}-USD")
        captured = p.retrieved_at
    if not chart:
        return []
    points = yahoo.completed_closes(chart, min(as_of, captured or as_of))
    if chart.asset_class != "crypto":
        try:
            if not points or points[-1][0] != calendar.last_close(as_of):
                return []
        except calendar.CalendarRangeError:
            return []
    return points


def hourly_vol(points: list[tuple[datetime, float]], asset: str, as_of: datetime) -> tuple[float | None, str]:
    if len(points) < 24 or as_of - points[-1][0] > timedelta(hours=2):
        return None, "Hyperliquid hourly history incomplete or stale"
    return stats.realized_vol(
        [v for _, v in points], 8760
    ), f"Hyperliquid {asset}, {len(points)} completed 1h closes through {points[-1][0].isoformat()}"
