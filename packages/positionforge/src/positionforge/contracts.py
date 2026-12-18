"""Deterministic contract hints read from venue symbols (no network, no model).

Used before a run (no venue data yet) to describe an event contract to a sibling agent: a Kalshi
daily crypto ticker or a Polymarket daily crypto slug names its underlying, comparator, strike and
observation time. Anything that does not match a known shape returns ``None`` instead of a guess.

* Kalshi ``KXBTCD-26DEC1817-T44499.99``: series KXBTCD (BTC above/below, CF Benchmarks BRTI
  60-second average), event = New York date and hour (2026-12-18 17:00 ET), ``T`` strike = "above".
  ``KXBTCD-26DEC1817@44500`` (EVENT@STRIKE, resolved by the Kalshi adapter at run time) gives the
  same time with the stated strike but no exact market ticker.
* Polymarket ``bitcoin-above-44k-on-december-19-2026``: Binance BTC/USDT 1-minute candle close at
  12:00 ET on that date compared with the strike.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from positionforge.schemas import ContractTermsInput, InstrumentRef, Venue

NEW_YORK = ZoneInfo("America/New_York")
MONTHS = {
    m: i for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)
}
MONTH_NAMES = {
    name: i
    for i, name in enumerate(
        (
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ),
        1,
    )
}
# Kalshi daily above/below series: underlying, Binance observable, settlement index as Kalshi names it.
KALSHI_DAILY = {
    "KXBTCD": ("BTC", "BTCUSDT", "CF Benchmarks BRTI (60-second average)"),
    "KXETHD": ("ETH", "ETHUSDT", "CF Benchmarks ETH RTI (60-second average)"),
    "KXSOLD": ("SOL", "SOLUSDT", "CF Benchmarks SOL RTI (60-second average)"),
}
KALSHI_UNDERLYING = {"KXBTC": "BTC", "KXBTCD": "BTC", "KXETH": "ETH", "KXETHD": "ETH", "KXSOL": "SOL", "KXSOLD": "SOL"}
POLY_ASSETS = {"bitcoin": ("BTC", "BTCUSDT"), "ethereum": ("ETH", "ETHUSDT"), "solana": ("SOL", "SOLUSDT")}

_KALSHI_EVENT = re.compile(r"^(?P<series>[A-Z0-9]+)-(?P<yy>\d{2})(?P<mon>[A-Z]{3})(?P<dd>\d{2})(?P<hh>\d{2})$")
_POLY_SLUG = re.compile(
    r"^(?P<asset>bitcoin|ethereum|solana)-(?P<cmp>above|below)-(?P<strike>\d+(?:\.\d+)?)(?P<k>k)?"
    r"-on-(?P<month>[a-z]+)-(?P<day>\d{1,2})(?:-(?P<year>\d{4}))?$"
)


@dataclass(frozen=True)
class ContractHint:
    venue: Literal["kalshi", "polymarket"]
    market_id: str | None  # exact market ticker / slug when known (None for an EVENT@STRIKE selector)
    underlying: str | None
    observable: str | None  # Binance symbol that tracks the settlement index
    comparator: Literal[">", "<"] | None
    strike: float | None
    settlement_time: datetime | None
    settlement_source: str | None

    @property
    def is_threshold(self) -> bool:
        return self.comparator is not None and self.strike is not None and self.observable is not None


def _kalshi_time(event: str) -> datetime | None:
    m = _KALSHI_EVENT.match(event)
    if not m or m["mon"] not in MONTHS:
        return None
    try:
        local = datetime(2000 + int(m["yy"]), MONTHS[m["mon"]], int(m["dd"]), int(m["hh"]), tzinfo=NEW_YORK)
    except ValueError:
        return None
    return local.astimezone(UTC)


def kalshi_hint(symbol: str) -> ContractHint | None:
    text = symbol.strip().upper()
    if "@" in text:
        event, _, strike_txt = text.partition("@")
        try:
            strike: float | None = float(strike_txt.replace(",", ""))
        except ValueError:
            return None
        market_id = None
        strike_kind = "T"
    else:
        parts = text.split("-")
        if len(parts) != 3 or not parts[2][:1].isalpha():
            return None
        event = f"{parts[0]}-{parts[1]}"
        strike_kind = parts[2][0]
        try:
            strike = float(parts[2][1:])
        except ValueError:
            return None
        market_id = text
    series = event.split("-")[0]
    when = _kalshi_time(event)
    if when is None:
        return None
    daily = KALSHI_DAILY.get(series)
    threshold = daily is not None and strike_kind == "T"
    return ContractHint(
        venue="kalshi",
        market_id=market_id,
        underlying=KALSHI_UNDERLYING.get(series),
        observable=daily[1] if threshold and daily else None,
        comparator=">" if threshold else None,
        strike=strike if threshold else None,
        settlement_time=when,
        settlement_source=daily[2] if daily else None,
    )


def polymarket_hint(slug: str, *, default_year: int) -> ContractHint | None:
    m = _POLY_SLUG.match(slug.strip().lower())
    if not m or m["month"] not in MONTH_NAMES:
        return None
    strike = float(m["strike"]) * (1000 if m["k"] else 1)
    year = int(m["year"]) if m["year"] else default_year
    try:
        # Polymarket daily crypto markets resolve on the Binance 1-minute candle closing at 12:00 ET
        local = datetime(year, MONTH_NAMES[m["month"]], int(m["day"]), 12, tzinfo=NEW_YORK)
    except ValueError:
        return None
    underlying, observable = POLY_ASSETS[m["asset"]]
    return ContractHint(
        venue="polymarket",
        market_id=slug.strip().lower(),
        underlying=underlying,
        observable=observable,
        comparator=">" if m["cmp"] == "above" else "<",
        strike=strike,
        settlement_time=local.astimezone(UTC),
        settlement_source=f"Binance {underlying}/USDT 1-minute candle close at 12:00 ET",
    )


def _from_terms(ref: InstrumentRef, terms: ContractTermsInput, base: ContractHint | None) -> ContractHint | None:
    """Buyer-supplied terms win over the symbol's hints (the buyer pinned them)."""
    comparator: Literal[">", "<"] | None = None
    if terms.comparator in ("above", "above_or_equal"):
        comparator = ">"
    elif terms.comparator in ("below", "below_or_equal"):
        comparator = "<"
    underlying = (terms.underlying or (base.underlying if base else None) or "").upper() or None
    when = terms.settlement_time or (base.settlement_time if base else None)
    if when is None:
        return base
    observable = f"{underlying}USDT" if underlying in {"BTC", "ETH", "SOL"} else None
    strike = terms.strike if comparator else None
    return ContractHint(
        venue="kalshi" if ref.venue is Venue.KALSHI else "polymarket",
        market_id=base.market_id if base else (None if "@" in ref.symbol else ref.symbol),
        underlying=underlying,
        observable=observable if comparator else None,
        comparator=comparator,
        strike=strike,
        settlement_time=when,
        settlement_source=terms.reference_index or (base.settlement_source if base else None),
    )


def contract_hint(ref: InstrumentRef, *, default_year: int) -> ContractHint | None:
    """What the symbol (and any buyer-supplied terms) say about an event contract, or None."""
    base: ContractHint | None = None
    if ref.venue is Venue.KALSHI:
        base = kalshi_hint(ref.symbol)
    elif ref.venue is Venue.POLYMARKET:
        base = polymarket_hint(ref.symbol, default_year=default_year)
    else:
        return None
    if ref.terms is not None:
        return _from_terms(ref, ref.terms, base)
    return base
