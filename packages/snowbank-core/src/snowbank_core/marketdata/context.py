"""Crypto market context (keyless): CoinGecko global and top coins, DefiLlama stablecoins, Fear & Greed.

CoinGecko's keyless tier is strictly rate limited (a few calls a minute); callers must cache hard.
DefiLlama's stablecoin list is ~600 KB, so requests project it to the largest coins by supply.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from snowbank_core.marketdata.base import MarketRequest, ParseError, num, projection_marker, require, when

COINGECKO = "https://api.coingecko.com/api/v3"
DEFILLAMA_STABLES = "https://stablecoins.llama.fi/stablecoins"
FEAR_GREED = "https://api.alternative.me/fng/"
STABLECOIN_TOP = 25


# -- CoinGecko ----------------------------------------------------------------------------------
def coingecko_global() -> MarketRequest:
    return MarketRequest("coingecko", "global", "GET", f"{COINGECKO}/global")


def coingecko_markets(vs: str = "usd", per_page: int = 50, page: int = 1) -> MarketRequest:
    params = {"vs_currency": vs, "order": "market_cap_desc", "per_page": per_page, "page": page}
    return MarketRequest(
        "coingecko", f"markets:{vs}:{per_page}:{page}", "GET", f"{COINGECKO}/coins/markets", params=params
    )


@dataclass(frozen=True)
class GlobalMarket:
    total_market_cap_usd: float | None
    total_volume_usd: float | None
    btc_dominance_pct: float | None
    eth_dominance_pct: float | None
    market_cap_change_24h_pct: float | None
    active_cryptocurrencies: float | None
    updated_at: datetime | None


def parse_coingecko_global(data: Any) -> GlobalMarket:
    d = data.get("data") if isinstance(data, dict) else None
    require(isinstance(d, dict), "CoinGecko global has no data object")
    assert isinstance(d, dict)
    cap = d.get("total_market_cap") or {}
    vol = d.get("total_volume") or {}
    pct = d.get("market_cap_percentage") or {}
    return GlobalMarket(
        num(cap.get("usd")),
        num(vol.get("usd")),
        num(pct.get("btc")),
        num(pct.get("eth")),
        num(d.get("market_cap_change_percentage_24h_usd")),
        num(d.get("active_cryptocurrencies")),
        when(d.get("updated_at")),
    )


@dataclass(frozen=True)
class CoinMarket:
    id: str
    symbol: str
    name: str
    price: float | None
    market_cap: float | None
    rank: float | None
    volume_24h: float | None
    change_24h_pct: float | None
    last_updated: datetime | None
    position: int


def parse_coingecko_markets(data: Any) -> list[CoinMarket]:
    require(isinstance(data, list), "CoinGecko markets is not a list")
    return [
        CoinMarket(
            str(c.get("id")),
            str(c.get("symbol", "")).upper(),
            str(c.get("name", "")),
            num(c.get("current_price")),
            num(c.get("market_cap")),
            num(c.get("market_cap_rank")),
            num(c.get("total_volume")),
            num(c.get("price_change_percentage_24h")),
            when(c.get("last_updated")),
            i,
        )
        for i, c in enumerate(data)
        if isinstance(c, dict)
    ]


# -- DefiLlama stablecoins ----------------------------------------------------------------------
def defillama_stablecoins(top: int = STABLECOIN_TOP) -> MarketRequest:
    def project(data: Any) -> Any:
        return project_stablecoins(data, top)

    return MarketRequest(
        "defillama",
        f"stablecoins:prices:top{top}",
        "GET",
        DEFILLAMA_STABLES,
        params={"includePrices": "true"},
        project=project,
    )


def _supply(asset: dict[str, Any], key: str = "circulating") -> float | None:
    block = asset.get(key) or {}
    peg = str(asset.get("pegType") or "peggedUSD")
    return num(block.get(peg)) if isinstance(block, dict) else None


def project_stablecoins(data: Any, top: int) -> Any:
    if not isinstance(data, dict) or not isinstance(data.get("peggedAssets"), list):
        return data
    keep = (
        "id",
        "name",
        "symbol",
        "gecko_id",
        "pegType",
        "pegMechanism",
        "priceSource",
        "circulating",
        "circulatingPrevDay",
        "circulatingPrevWeek",
        "price",
    )
    assets = [a for a in data["peggedAssets"] if isinstance(a, dict)]
    ranked = sorted(assets, key=lambda a: -(_supply(a) or 0.0))[:top]
    return {
        "peggedAssets": [{k: a.get(k) for k in keep} for a in ranked],
        **projection_marker(
            f"largest {top} of {len(assets)} stablecoins by circulating supply; fields {list(keep)}; per-chain "
            "breakdowns dropped"
        ),
    }


@dataclass(frozen=True)
class Stablecoin:
    id: str
    name: str
    symbol: str
    peg_type: str
    mechanism: str | None
    circulating: float | None  # in units of the peg (USD for peggedUSD)
    circulating_prev_day: float | None
    price: float | None
    peg_deviation_bps: float | None  # (price - 1) * 1e4, USD pegs only
    position: int


def parse_stablecoins(data: Any) -> list[Stablecoin]:
    rows = data.get("peggedAssets") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ParseError("DefiLlama stablecoins has no peggedAssets list")
    out = []
    for i, a in enumerate(rows):
        if not isinstance(a, dict):
            continue
        peg = str(a.get("pegType") or "")
        price = num(a.get("price"))
        dev = (price - 1.0) * 10_000 if price is not None and peg == "peggedUSD" else None
        out.append(
            Stablecoin(
                str(a.get("id")),
                str(a.get("name", "")),
                str(a.get("symbol", "")),
                peg,
                a.get("pegMechanism"),
                _supply(a),
                _supply(a, "circulatingPrevDay"),
                price,
                dev,
                i,
            )
        )
    return out


# -- Fear & Greed ---------------------------------------------------------------------------------
def fear_greed(limit: int = 1) -> MarketRequest:
    return MarketRequest("fear_greed", f"fng:{limit}", "GET", FEAR_GREED, params={"limit": limit})


@dataclass(frozen=True)
class FearGreed:
    value: float | None  # 0 (extreme fear) .. 100 (extreme greed)
    classification: str
    time: datetime | None  # start of the day the reading covers (UTC)
    seconds_until_update: float | None


def parse_fear_greed(data: Any) -> list[FearGreed]:
    rows = data.get("data") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ParseError("Fear & Greed has no data list")
    return [
        FearGreed(
            num(r.get("value")),
            str(r.get("value_classification", "")),
            when(r.get("timestamp")),
            num(r.get("time_until_update")),
        )
        for r in rows
        if isinstance(r, dict)
    ]
