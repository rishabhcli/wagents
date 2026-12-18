"""Hyperliquid public info API (``POST /info``), keyless.

The same request shapes serve Riverbit's Hyperliquid-style testnet API: pass ``base_url`` and
``network``. Funding in asset contexts is the current *hourly* rate (Hyperliquid pays funding every
hour); predicted fundings also report Binance and Bybit rates with their own intervals.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from snowbank_core.marketdata.base import MarketRequest, OrderBook, ParseError, levels, num, require, when

SOURCE = "hyperliquid"
INFO_URL = "https://api.hyperliquid.xyz/info"
FUNDING_INTERVAL_HOURS = 1.0
PREDICTED_VENUES = {"HlPerp": "hyperliquid", "BinPerp": "binance", "BybitPerp": "bybit"}


def _req(resource: str, body: dict[str, Any], base_url: str, network: str, source: str) -> MarketRequest:
    return MarketRequest(source=source, resource=f"{network}:{resource}", method="POST", url=base_url, body=body)


def meta_and_asset_ctxs(
    *, base_url: str = INFO_URL, network: str = "mainnet", source: str = SOURCE, dex: str = ""
) -> MarketRequest:
    body = {"type": "metaAndAssetCtxs"}
    if dex:
        body["dex"] = dex
    return _req("metaAndAssetCtxs" + (":" + dex if dex else ""), body, base_url, network, source)


def perp_coin(symbol: str) -> str:
    """Keep the HIP-3 namespace in venue calls and match only verified underlying symbols."""
    from snowbank_core.marketdata.yahoo import US_STOCKS

    name = symbol.strip().upper().removesuffix("-PERP")
    if name.startswith("XYZ:") and name[4:] in US_STOCKS:
        name = name[4:]
    return f"xyz:{name}" if name in US_STOCKS else name


def l2_book(coin: str, *, base_url: str = INFO_URL, network: str = "mainnet", source: str = SOURCE) -> MarketRequest:
    return _req(f"l2Book:{coin}", {"type": "l2Book", "coin": coin}, base_url, network, source)


def predicted_fundings(*, base_url: str = INFO_URL, network: str = "mainnet", source: str = SOURCE) -> MarketRequest:
    return _req("predictedFundings", {"type": "predictedFundings"}, base_url, network, source)


def funding_history(
    coin: str, start_ms: int, end_ms: int, *, label: str, base_url: str = INFO_URL, network: str = "mainnet"
) -> MarketRequest:
    """``label`` names the window (e.g. '24h') so the resource key does not depend on the clock."""
    body = {"type": "fundingHistory", "coin": coin, "startTime": start_ms, "endTime": end_ms}
    return _req(f"fundingHistory:{coin}:{label}", body, base_url, network, SOURCE)


def candle_snapshot(
    coin: str,
    interval: str,
    start_ms: int,
    end_ms: int,
    *,
    label: str,
    base_url: str = INFO_URL,
    network: str = "mainnet",
    source: str = SOURCE,
) -> MarketRequest:
    body = {
        "type": "candleSnapshot",
        "req": {"coin": coin, "interval": interval, "startTime": start_ms, "endTime": end_ms},
    }
    return _req(f"candles:{coin}:{interval}:{label}", body, base_url, network, source)


# -- parsers ------------------------------------------------------------------------------------
@dataclass(frozen=True)
class AssetContext:
    coin: str
    index: int  # position in the universe; raw paths are ``[1][index].<field>``
    mark: float | None
    oracle: float | None
    mid: float | None
    funding_rate: float | None  # per funding interval (1 h on Hyperliquid)
    premium: float | None  # fraction, (impact price - oracle) / oracle as published
    open_interest: float | None  # base units
    day_notional_volume: float | None  # quote units
    day_base_volume: float | None
    prev_day_price: float | None
    impact_bid: float | None
    impact_ask: float | None
    max_leverage: float | None
    size_decimals: int | None
    funding_interval_hours: float | None = None  # Riverbit publishes it; Hyperliquid's is 1 h

    delisted: bool = False

    def raw_path(self, key: str) -> str:
        return f"[1][{self.index}].{key}"


def parse_meta_and_asset_ctxs(data: Any) -> dict[str, AssetContext]:
    """``[meta, ctxs]`` -> {coin: AssetContext}. Delisted coins are kept; their numbers may be None."""
    try:
        universe = data[0]["universe"]
        ctxs = data[1]
    except (KeyError, IndexError, TypeError) as exc:
        raise ParseError("metaAndAssetCtxs is not [meta, ctxs]") from exc
    require(isinstance(universe, list) and isinstance(ctxs, list), "metaAndAssetCtxs universe/ctxs are not lists")
    out: dict[str, AssetContext] = {}
    for i, (meta, ctx) in enumerate(zip(universe, ctxs, strict=False)):
        if not isinstance(meta, dict) or not isinstance(ctx, dict) or not meta.get("name"):
            continue
        impact = ctx.get("impactPxs") or [None, None]
        decimals = meta.get("szDecimals")
        out[str(meta["name"])] = AssetContext(
            coin=str(meta["name"]),
            delisted=bool(meta.get("isDelisted")),
            index=i,
            mark=num(ctx.get("markPx")),
            oracle=num(ctx.get("oraclePx")),
            mid=num(ctx.get("midPx")),
            funding_rate=num(ctx.get("funding")),
            premium=num(ctx.get("premium")),
            open_interest=num(ctx.get("openInterest")),
            day_notional_volume=num(ctx.get("dayNtlVlm")),
            day_base_volume=num(ctx.get("dayBaseVlm")),
            prev_day_price=num(ctx.get("prevDayPx")),
            impact_bid=num(impact[0]) if len(impact) > 0 else None,
            impact_ask=num(impact[1]) if len(impact) > 1 else None,
            max_leverage=num(meta.get("maxLeverage")),
            size_decimals=int(decimals) if isinstance(decimals, int) else None,
            funding_interval_hours=num(ctx.get("fundingIntervalHours")),
        )
    return out


def parse_l2_book(data: Any) -> OrderBook:
    require(isinstance(data, dict) and isinstance(data.get("levels"), list), "l2Book has no levels")
    sides = data["levels"]
    return OrderBook(
        bids=levels(sides[0] if sides else [], "px", "sz", descending=True),
        asks=levels(sides[1] if len(sides) > 1 else [], "px", "sz", descending=False),
        time=when(data.get("time")),
    )


@dataclass(frozen=True)
class FundingPoint:
    time: datetime | None
    rate: float | None
    premium: float | None


def parse_funding_history(data: Any) -> list[FundingPoint]:
    require(isinstance(data, list), "fundingHistory is not a list")
    rows = [
        FundingPoint(when(r.get("time")), num(r.get("fundingRate")), num(r.get("premium")))
        for r in data
        if isinstance(r, dict)
    ]
    return sorted(rows, key=lambda p: p.time or datetime.min.replace(tzinfo=UTC))


@dataclass(frozen=True)
class PredictedFunding:
    coin: str
    venue: str  # hyperliquid | binance | bybit (Hyperliquid's labels HlPerp/BinPerp/BybitPerp)
    venue_label: str
    rate: float | None  # per interval
    interval_hours: float | None
    next_funding_time: datetime | None
    raw_path: str


def parse_predicted_fundings(data: Any, coin: str | None = None) -> dict[str, list[PredictedFunding]]:
    """``[[coin, [[venue, {fundingRate, nextFundingTime, fundingIntervalHours}], ...]], ...]``."""
    require(isinstance(data, list), "predictedFundings is not a list")
    out: dict[str, list[PredictedFunding]] = {}
    for i, entry in enumerate(data):
        try:
            name, venues = entry[0], entry[1]
        except (IndexError, TypeError):
            continue
        if coin is not None and name != coin:
            continue
        rows: list[PredictedFunding] = []
        for j, pair in enumerate(venues or []):
            try:
                label, info = pair[0], pair[1]
            except (IndexError, TypeError):
                continue
            if not isinstance(info, dict):
                continue  # Hyperliquid sends null for venues that do not list the coin
            rows.append(
                PredictedFunding(
                    coin=str(name),
                    venue=PREDICTED_VENUES.get(str(label), str(label).lower()),
                    venue_label=str(label),
                    rate=num(info.get("fundingRate")),
                    interval_hours=num(info.get("fundingIntervalHours")),
                    next_funding_time=when(info.get("nextFundingTime")),
                    raw_path=f"[{i}][1][{j}][1].fundingRate",
                )
            )
        out[str(name)] = rows
    return out


@dataclass(frozen=True)
class Candle:
    open_time: datetime | None
    close_time: datetime | None
    open: float | None
    high: float | None
    low: float | None
    close: float | None
    volume: float | None


def parse_candles(data: Any) -> list[Candle]:
    if not isinstance(data, list):
        raise ParseError("candleSnapshot is not a list")
    out = [
        Candle(
            when(r.get("t")),
            when(r.get("T")),
            num(r.get("o")),
            num(r.get("h")),
            num(r.get("l")),
            num(r.get("c")),
            num(r.get("v")),
        )
        for r in data
        if isinstance(r, dict)
    ]
    return [c for c in out if c.open_time is not None]


def completed(candles: list[Candle], at: datetime) -> list[Candle]:
    """Only candles that closed at or before ``at`` (an in-progress candle's close is a partial price)."""
    return [c for c in candles if c.close_time is not None and c.close_time <= at and c.close is not None]
