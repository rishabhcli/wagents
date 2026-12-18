"""Deribit public API v2 (keyless): index prices, futures term structure, option summaries, DVOL.

Instrument names: ``ETH-26MAR27`` (future), ``ETH-PERPETUAL``, ``ETH-26MAR27-3000-C`` (option),
``SOL_USDC-...`` (linear). Dated instruments expire at 08:00 UTC on the named day. Inverse option
prices are in the base coin; implied volatilities are in percent in the payload and returned here
as fractions. DVOL is Deribit's 30-day implied volatility index (BTC and ETH).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import pairwise
from typing import Any

from snowbank_core.marketdata.base import MarketRequest, ParseError, num, projection_marker, require, when

SOURCE = "deribit"
BASE = "https://www.deribit.com/api/v2/public"
DVOL_CURRENCIES = frozenset({"BTC", "ETH"})
EXPIRY_HOUR_UTC = 8
SECONDS_PER_YEAR = 365.0 * 86400
_MONTHS = {
    m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)
}
_NAME = re.compile(
    r"^(?P<cur>[A-Z0-9_]+)-(?:(?P<perp>PERPETUAL)|(?P<exp>\d{1,2}[A-Z]{3}\d{2})(?:-(?P<strike>[\dd.]+)-(?P<cp>[CP]))?)$"
)


def index_price(currency: str) -> MarketRequest:
    name = f"{currency.lower()}_usd"
    return MarketRequest(SOURCE, f"index_price:{name}", "GET", f"{BASE}/get_index_price", params={"index_name": name})


def book_summary(currency: str, kind: str, *, expiries: frozenset[str] | None = None) -> MarketRequest:
    """``kind`` is ``future`` or ``option``. ``expiries`` (codes such as '26MAR27') projects an option chain
    (several hundred KB for ETH) to the expiries the caller reads; the resource key names them."""
    project = None
    resource = f"book_summary:{currency.upper()}:{kind}"
    if expiries:
        codes = sorted(expiries)
        resource += ":" + ",".join(codes)

        def project(data: Any, keep: frozenset[str] = frozenset(codes)) -> Any:
            return project_book_summary(data, keep)

    return MarketRequest(
        SOURCE,
        resource,
        "GET",
        f"{BASE}/get_book_summary_by_currency",
        params={"currency": currency.upper(), "kind": kind},
        project=project,
    )


def volatility_index(
    currency: str, start_ms: int, end_ms: int, *, resolution: str = "3600", label: str
) -> MarketRequest:
    params = {
        "currency": currency.upper(),
        "start_timestamp": start_ms,
        "end_timestamp": end_ms,
        "resolution": resolution,
    }
    return MarketRequest(
        SOURCE,
        f"dvol:{currency.upper()}:{resolution}:{label}",
        "GET",
        f"{BASE}/get_volatility_index_data",
        params=params,
    )


def ticker(instrument: str) -> MarketRequest:
    return MarketRequest(
        SOURCE, f"ticker:{instrument}", "GET", f"{BASE}/ticker", params={"instrument_name": instrument}
    )


# -- instrument names ----------------------------------------------------------------------------
@dataclass(frozen=True)
class InstrumentName:
    name: str
    currency: str
    perpetual: bool
    expiry_code: str | None
    expiry: datetime | None
    strike: float | None
    option_type: str | None  # "C" | "P"


def parse_instrument_name(name: str) -> InstrumentName | None:
    m = _NAME.match(name)
    if m is None:
        return None
    expiry = None
    code = m.group("exp")
    if code:
        cm = re.fullmatch(r"(\d{1,2})([A-Z]{3})(\d{2})", code)
        if cm is None or cm.group(2) not in _MONTHS:
            return None
        expiry = datetime(2000 + int(cm.group(3)), _MONTHS[cm.group(2)], int(cm.group(1)), EXPIRY_HOUR_UTC, tzinfo=UTC)
    strike = num((m.group("strike") or "").replace("d", ".")) if m.group("strike") else None
    return InstrumentName(name, m.group("cur"), bool(m.group("perp")), code, expiry, strike, m.group("cp"))


def expiry_code(at: datetime) -> str:
    return f"{at.day}{list(_MONTHS)[at.month - 1]}{at.year % 100:02d}"


# -- parsers ------------------------------------------------------------------------------------
def _result(data: Any) -> Any:
    require(isinstance(data, dict) and "result" in data, "Deribit response has no result")
    return data["result"]


@dataclass(frozen=True)
class IndexPrice:
    index_price: float | None
    estimated_delivery_price: float | None
    time: datetime | None  # usOut: when Deribit answered


def parse_index_price(data: Any) -> IndexPrice:
    r = _result(data)
    require(isinstance(r, dict), "index price result is not an object")
    return IndexPrice(num(r.get("index_price")), num(r.get("estimated_delivery_price")), when(data.get("usOut")))


@dataclass(frozen=True)
class FutureQuote:
    instrument: str
    position: int  # index in result[]
    expiry: datetime | None  # None for the perpetual
    mark: float | None
    bid: float | None
    ask: float | None
    index: float | None  # estimated_delivery_price: the index the future converges to
    open_interest: float | None  # USD contracts for inverse futures
    volume_usd: float | None
    time: datetime | None
    seconds_to_expiry: float | None
    basis: float | None  # mark / index - 1
    annualized_basis: float | None  # basis * year / time to expiry (simple)


def annualized_basis(future: float | None, spot: float | None, seconds: float | None) -> float | None:
    """Simple annualisation of the futures premium: (F / S - 1) * (seconds per year / seconds to expiry)."""
    if future is None or spot is None or seconds is None or spot <= 0 or future <= 0 or seconds <= 0:
        return None
    return (future / spot - 1.0) * SECONDS_PER_YEAR / seconds


def parse_futures(data: Any, as_of: datetime, index: float | None = None) -> list[FutureQuote]:
    """Futures sorted by expiry (perpetual last). ``index`` overrides each row's estimated_delivery_price."""
    rows = _result(data)
    require(isinstance(rows, list), "book summary result is not a list")
    out: list[FutureQuote] = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            continue
        parsed = parse_instrument_name(str(r.get("instrument_name", "")))
        if parsed is None or parsed.option_type is not None:
            continue
        mark = num(r.get("mark_price"))
        ref = index if index is not None else num(r.get("estimated_delivery_price"))
        seconds = (parsed.expiry - as_of).total_seconds() if parsed.expiry else None
        basis = (mark / ref - 1.0) if mark and ref else None
        out.append(
            FutureQuote(
                instrument=parsed.name,
                position=i,
                expiry=parsed.expiry,
                mark=mark,
                bid=num(r.get("bid_price")),
                ask=num(r.get("ask_price")),
                index=ref,
                open_interest=num(r.get("open_interest")),
                volume_usd=num(r.get("volume_usd")),
                time=when(r.get("creation_timestamp")),
                seconds_to_expiry=seconds,
                basis=basis,
                annualized_basis=annualized_basis(mark, ref, seconds) if seconds and seconds > 0 else None,
            )
        )
    far = datetime.max.replace(tzinfo=UTC)
    return sorted(out, key=lambda q: (q.expiry or far, q.instrument))


@dataclass(frozen=True)
class OptionQuote:
    instrument: str
    position: int
    expiry: datetime
    expiry_code: str
    strike: float
    option_type: str
    mark_iv: float | None  # fraction (payload is percent)
    mark_price: float | None  # in the base coin for inverse options
    bid: float | None
    ask: float | None
    underlying_price: float | None  # the forward Deribit uses for this expiry
    underlying_index: str | None
    open_interest: float | None
    time: datetime | None


def parse_options(data: Any) -> list[OptionQuote]:
    rows = _result(data)
    require(isinstance(rows, list), "book summary result is not a list")
    out: list[OptionQuote] = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            continue
        parsed = parse_instrument_name(str(r.get("instrument_name", "")))
        if parsed is None or parsed.option_type is None or parsed.expiry is None or parsed.strike is None:
            continue
        iv = num(r.get("mark_iv"))
        out.append(
            OptionQuote(
                instrument=parsed.name,
                position=i,
                expiry=parsed.expiry,
                expiry_code=parsed.expiry_code or "",
                strike=parsed.strike,
                option_type=parsed.option_type,
                mark_iv=iv / 100.0 if iv is not None and iv > 0 else None,
                mark_price=num(r.get("mark_price")),
                bid=num(r.get("bid_price")),
                ask=num(r.get("ask_price")),
                underlying_price=num(r.get("underlying_price")),
                underlying_index=r.get("underlying_index"),
                open_interest=num(r.get("open_interest")),
                time=when(r.get("creation_timestamp")),
            )
        )
    return sorted(out, key=lambda q: (q.expiry, q.strike, q.option_type))


def project_book_summary(data: Any, expiry_codes: frozenset[str]) -> Any:
    """Keep only instruments of the given expiries (the full ETH option chain is ~800 instruments)."""
    if not isinstance(data, dict) or not isinstance(data.get("result"), list):
        return data
    kept = [
        r
        for r in data["result"]
        if isinstance(r, dict)
        and (p := parse_instrument_name(str(r.get("instrument_name", "")))) is not None
        and p.expiry_code in expiry_codes
    ]
    return {
        **{k: v for k, v in data.items() if k != "result"},
        "result": kept,
        **projection_marker(f"instruments of expiries {sorted(expiry_codes)} only; other expiries dropped"),
    }


def expiries(options: list[OptionQuote]) -> list[datetime]:
    return sorted({o.expiry for o in options})


def choose_expiry(available: list[datetime], target: datetime) -> datetime | None:
    """The first expiry at or after ``target``; else the last one before it."""
    if not available:
        return None
    after = [e for e in sorted(available) if e >= target]
    return after[0] if after else sorted(available)[-1]


def expiry_near(available: list[datetime], target: datetime) -> datetime | None:
    """The expiry closest to ``target`` (ties go to the later one)."""
    if not available:
        return None
    return min(sorted(available), key=lambda e: (abs((e - target).total_seconds()), -e.timestamp()))


@dataclass(frozen=True)
class SmilePoint:
    strike: float
    iv: float  # fraction: mean of call and put mark IV at the strike
    instruments: tuple[str, ...]


def smile(options: list[OptionQuote], expiry: datetime) -> list[SmilePoint]:
    by_strike: dict[float, list[OptionQuote]] = {}
    for o in options:
        if o.expiry == expiry and o.mark_iv is not None:
            by_strike.setdefault(o.strike, []).append(o)
    return [
        SmilePoint(k, sum(o.mark_iv or 0.0 for o in qs) / len(qs), tuple(o.instrument for o in qs))
        for k, qs in sorted(by_strike.items())
    ]


def forward(options: list[OptionQuote], expiry: datetime) -> float | None:
    """The underlying (forward) price Deribit reports for options of this expiry (median of rows)."""
    vals = sorted(o.underlying_price for o in options if o.expiry == expiry and o.underlying_price)
    return vals[len(vals) // 2] if vals else None


@dataclass(frozen=True)
class AtmVol:
    expiry: datetime
    strike: float
    iv: float
    forward: float
    instruments: tuple[str, ...]


def atm_iv(options: list[OptionQuote], expiry: datetime) -> AtmVol | None:
    """Mark IV at the strike nearest the expiry's forward (mean of call and put)."""
    fwd = forward(options, expiry)
    points = smile(options, expiry)
    if fwd is None or not points:
        return None
    p = min(points, key=lambda s: (abs(s.strike - fwd), s.strike))
    return AtmVol(expiry, p.strike, p.iv, fwd, p.instruments)


def iv_at_strike(options: list[OptionQuote], expiry: datetime, strike: float) -> tuple[float, list[str]] | None:
    """Mark IV at ``strike``: linear in strike between the two listed neighbours, flat beyond the wings."""
    points = smile(options, expiry)
    if not points:
        return None
    if strike <= points[0].strike:
        return points[0].iv, list(points[0].instruments)
    if strike >= points[-1].strike:
        return points[-1].iv, list(points[-1].instruments)
    for point in points:
        if point.strike == strike:
            return point.iv, list(point.instruments)
    for lo, hi in pairwise(points):
        if lo.strike < strike < hi.strike:
            w = (strike - lo.strike) / (hi.strike - lo.strike)
            return lo.iv + w * (hi.iv - lo.iv), [*lo.instruments, *hi.instruments]
    return None


def prob_above(forward_price: float, strike: float, iv: float, seconds: float) -> float | None:
    """Lognormal (Black) probability that the underlying finishes above ``strike``: N(d2) at the forward."""
    if forward_price <= 0 or strike <= 0 or iv <= 0:
        return None
    if seconds <= 0:
        return 1.0 if forward_price > strike else 0.0
    st = iv * math.sqrt(seconds / SECONDS_PER_YEAR)
    d2 = (math.log(forward_price / strike) - 0.5 * st * st) / st
    return 0.5 * (1.0 + math.erf(d2 / math.sqrt(2.0)))


@dataclass(frozen=True)
class DvolPoint:
    time: datetime | None
    open: float | None
    high: float | None
    low: float | None
    close: float | None  # in volatility points (55.0 = 55 % annualised)
    position: int


def parse_volatility_index(data: Any) -> list[DvolPoint]:
    r = _result(data)
    rows = r.get("data") if isinstance(r, dict) else None
    if not isinstance(rows, list):
        raise ParseError("volatility index result has no data list")
    out = []
    for i, row in enumerate(rows):
        if isinstance(row, list) and len(row) >= 5:
            out.append(DvolPoint(when(row[0]), num(row[1]), num(row[2]), num(row[3]), num(row[4]), i))
    return sorted(out, key=lambda p: p.time or datetime.min.replace(tzinfo=UTC))


def near_options(currency: str, as_of: datetime, target: datetime) -> MarketRequest:
    """Project the chain to the nearest unexpired listed expiry. Preserve its actual timestamp."""
    from dataclasses import replace

    request = book_summary(currency, "option")

    def project(data: Any) -> Any:
        rows = parse_options(data)
        available = [e for e in expiries(rows) if e > as_of]
        expiry = expiry_near(available, target)
        if not expiry:
            raise ParseError("No unexpired Deribit options")
        return project_book_summary(data, frozenset({expiry_code(expiry)}))

    return replace(request, resource=f"{request.resource}:near:{target:%Y%m%d%H}", project=project)
