"""Shared adapter helpers: tolerant number parsing, provenance, worst-status aggregation."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from snowbank_core.schemas import DataStatus
from snowbank_core.sources import SourcePayload

from positionforge.schemas import (
    BookLevel,
    ContractTerms,
    FeeModel,
    InstrumentKind,
    InstrumentRef,
    InstrumentSnapshot,
    Observed,
    OrderBookView,
    Venue,
)

STATUS_RANK = {DataStatus.LIVE: 0, DataStatus.CACHED: 1, DataStatus.FIXTURE: 2, DataStatus.UNAVAILABLE: 3}

# Underlying -> Binance reference symbol (spot USDT pairs).
BINANCE_SYMBOLS = {
    "BTC": "BTCUSDT",
    "ETH": "ETHUSDT",
    "SOL": "SOLUSDT",
    "XRP": "XRPUSDT",
    "BNB": "BNBUSDT",
    "DOGE": "DOGEUSDT",
    "ADA": "ADAUSDT",
    "AVAX": "AVAXUSDT",
    "LINK": "LINKUSDT",
    "LTC": "LTCUSDT",
    "DOT": "DOTUSDT",
    "SUI": "SUIUSDT",
    "TRX": "TRXUSDT",
    "UNI": "UNIUSDT",
    "AAVE": "AAVEUSDT",
    "ARB": "ARBUSDT",
    "OP": "OPUSDT",
    "NEAR": "NEARUSDT",
}

UNDERLYING_ALIASES = {
    "BITCOIN": "BTC",
    "XBT": "BTC",
    "BTC": "BTC",
    "ETHEREUM": "ETH",
    "ETHER": "ETH",
    "ETH": "ETH",
    "SOLANA": "SOL",
    "SOL": "SOL",
}


def normalize_underlying(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip().upper().removeprefix("XYZ:").replace("/", "").replace("-", "")
    for suffix in ("USDT", "USDC", "USD", "PERP"):
        if text.endswith(suffix) and len(text) > len(suffix):
            text = text[: -len(suffix)]
            break
    return UNDERLYING_ALIASES.get(text, text if text.isalnum() and len(text) <= 10 else None)


def to_float(value: Any) -> float | None:
    """Parse venue numbers (strings, ints, floats). None/blank/NaN/inf become None, never 0."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip().replace(",", "")
        if not text or text.lower() in {"null", "none", "nan", "-"}:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    else:
        return None
    return number if math.isfinite(number) else None


def worst_status(statuses: Iterable[DataStatus]) -> DataStatus:
    items = list(statuses)
    if not items:
        return DataStatus.UNAVAILABLE
    return max(items, key=lambda s: STATUS_RANK[s])


def observed(
    payload: SourcePayload,
    value: float | None,
    units: str,
    *,
    raw_field: str,
    raw_value: Any = None,
    source_timestamp: datetime | None = None,
    note: str | None = None,
) -> Observed | None:
    if value is None or not payload.ok:
        return None
    return Observed(
        value=value,
        units=units,
        provenance=payload.provenance(
            raw_field=raw_field,
            raw_value=raw_value if raw_value is not None else value,
            source_timestamp=source_timestamp,
            note=note,
        ),
    )


def book_view(
    payload: SourcePayload,
    *,
    side_label: str,
    bids: list[tuple[float, float]],
    asks: list[tuple[float, float]],
    source_timestamp: datetime | None,
    raw_field: str,
    derived_from: str | None = None,
) -> OrderBookView:
    clean_bids = sorted(((p, s) for p, s in bids if p > 0 and s > 0), key=lambda x: -x[0])
    clean_asks = sorted(((p, s) for p, s in asks if p > 0 and s > 0), key=lambda x: x[0])
    return OrderBookView(
        side_label=side_label,
        bids=[BookLevel(price=p, size=s) for p, s in clean_bids],
        asks=[BookLevel(price=p, size=s) for p, s in clean_asks],
        source_timestamp=source_timestamp,
        provenance=payload.provenance(raw_field=raw_field, source_timestamp=source_timestamp),
        derived_from=derived_from,
    )


@dataclass
class AdapterResult:
    """What an adapter hands to the pipeline for one instrument."""

    snapshot: InstrumentSnapshot
    rule_text: str | None = None  # venue rule/resolution text for term extraction (binaries)
    structured_terms: ContractTerms | None = None  # terms from structured venue fields
    extra: dict[str, Any] = field(default_factory=dict)


def unavailable_snapshot(
    ref: InstrumentRef, kind: InstrumentKind, issue: str, fee_model: FeeModel
) -> InstrumentSnapshot:
    return InstrumentSnapshot(
        id=ref.id,
        venue=ref.venue,
        symbol=ref.symbol,
        kind=kind,
        display_name=ref.symbol,
        underlying=None,
        status="unknown",
        tradable=False,
        fee_model=fee_model,
        data_status=DataStatus.UNAVAILABLE,
        issues=[issue],
    )


def default_fee_model(venue: Venue, kind: InstrumentKind) -> FeeModel:
    """Documented default fee assumptions for venues whose APIs do not publish fee rates."""
    if venue is Venue.KALSHI:
        return FeeModel(
            kind="kalshi_quadratic",
            rate=0.07,
            exponent=1.0,
            source="default_assumption",
            note="Kalshi published taker fee: ceil_to_cent(0.07 x contracts x P x (1 - P)); not exposed by the API",
        )
    if venue is Venue.HYPERLIQUID:
        return FeeModel(
            kind="bps_of_notional",
            taker_bps=4.5,
            source="default_assumption",
            note="Paper model assumes 4.5 bps taker. Supply your fee tier in costs.fees to override.",
        )
    if venue is Venue.RIVERBIT_TESTNET:
        return FeeModel(
            kind="bps_of_notional",
            taker_bps=4.5,
            source="default_assumption",
            note="Riverbit does not publish fee rates via /info; 4.5 bps taker assumed (Hyperliquid-style base tier)",
        )
    if venue in (Venue.EX1024_TESTNET, Venue.EX1024_MAINNET):
        if kind is InstrumentKind.BINARY:
            return FeeModel(
                kind="bps_of_notional",
                taker_bps=0.0,
                source="default_assumption",
                note="1024EX prediction fees are not exposed by the public API; 0 bps assumed (creator fee reported separately)",
            )
        return FeeModel(
            kind="bps_of_notional",
            taker_bps=5.0,
            source="default_assumption",
            note="1024EX perp fees are not exposed by the public API; 5 bps taker assumed",
        )
    if venue is Venue.POLYMARKET:
        return FeeModel(
            kind="polymarket_schedule",
            rate=0.01,
            exponent=1.0,
            source="default_assumption",
            note="Polymarket fee = C x feeRate x p x (1 - p); market feeSchedule unavailable so crypto rate 0.01 assumed",
        )
    return FeeModel(kind="none", source="default_assumption", note="reference instrument; never traded")
