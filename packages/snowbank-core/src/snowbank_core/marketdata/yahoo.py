"""Yahoo Finance chart API v8 (keyless): quotes and daily history for equities, ETFs, indices
(``^GSPC``, ``^NDX``, ``^VIX``), futures (``ES=F``) and crypto pairs (``BTC-USD``).

Daily bars are stamped at the session open (exchange time); the last bar of a session in progress
carries the latest price as its close. ``chartPreviousClose`` is the close *before the chart
range*, not yesterday's close, so the previous session close is taken from the bars instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo

from snowbank_core.marketdata import calendar
from snowbank_core.marketdata.base import MarketRequest, ParseError, num, when

SOURCE = "yahoo"
BASE = "https://query1.finance.yahoo.com/v8/finance/chart"
ASSET_CLASSES = {
    "EQUITY": "equity",
    "ETF": "etf",
    "INDEX": "index",
    "MUTUALFUND": "fund",
    "FUTURE": "future",
    "CRYPTOCURRENCY": "crypto",
    "CURRENCY": "fx",
}


def chart(symbol: str, interval: str = "1d", range_: str = "1y") -> MarketRequest:
    return MarketRequest(
        SOURCE,
        f"chart:{symbol.upper()}:{interval}:{range_}",
        "GET",
        f"{BASE}/{quote(symbol.upper(), safe='=-.')}",
        params={"interval": interval, "range": range_},
    )


@dataclass(frozen=True)
class Bar:
    time: datetime
    session_date: date  # in the exchange's time zone
    open: float | None
    high: float | None
    low: float | None
    close: float
    adjclose: float | None
    volume: float | None
    position: int  # index into timestamp[]


@dataclass(frozen=True)
class Chart:
    symbol: str
    currency: str | None
    instrument_type: str | None
    asset_class: str  # equity | etf | index | fund | future | crypto | fx | unknown
    exchange: str | None
    full_exchange_name: str | None
    exchange_timezone: str | None
    name: str | None
    price: float | None  # regularMarketPrice
    price_time: datetime | None  # regularMarketTime
    day_high: float | None
    day_low: float | None
    volume: float | None
    fifty_two_week_high: float | None
    fifty_two_week_low: float | None
    chart_previous_close: float | None  # close before the chart range
    previous_close: float | None  # meta.previousClose (only present for some ranges)
    market_state: str | None  # meta.marketState when Yahoo sends it
    regular_start: datetime | None  # currentTradingPeriod.regular
    regular_end: datetime | None
    bars: list[Bar]

    def closes_by_date(self) -> dict[date, float]:
        return {b.session_date: b.close for b in self.bars}

    def previous_session_close(self) -> tuple[float, Bar] | None:
        """Close of the session before the one ``price_time`` belongs to (yesterday's close for a live quote)."""
        if not self.bars:
            return None
        tz = ZoneInfo(self.exchange_timezone) if self.exchange_timezone else None
        current = self.price_time.astimezone(tz).date() if self.price_time and tz else None
        earlier = [b for b in self.bars if current is None or b.session_date < current]
        if current is not None and earlier:
            return earlier[-1].close, earlier[-1]
        if len(self.bars) >= 2:
            return self.bars[-2].close, self.bars[-2]
        return None


def parse_chart(data: Any) -> Chart:
    try:
        block = data["chart"]
    except (KeyError, TypeError) as exc:
        raise ParseError("Yahoo response has no chart object") from exc
    if block.get("error"):
        raise ParseError(f"Yahoo chart error: {block['error']}")
    results = block.get("result") or []
    if not results or not isinstance(results[0], dict):
        raise ParseError("Yahoo chart has no result")
    r = results[0]
    meta = r.get("meta") or {}
    tz_name = meta.get("exchangeTimezoneName")
    tz = ZoneInfo(tz_name) if tz_name else ZoneInfo("UTC")
    stamps = r.get("timestamp") or []
    quotes = ((r.get("indicators") or {}).get("quote") or [{}])[0] or {}
    adj = ((r.get("indicators") or {}).get("adjclose") or [{}])[0] or {}

    def col(name: str, src: dict[str, Any] = quotes) -> list[Any]:
        values = src.get(name) or []
        return list(values) + [None] * (len(stamps) - len(values))

    opens, highs, lows, closes, vols, adjs = (
        col("open"),
        col("high"),
        col("low"),
        col("close"),
        col("volume"),
        col("adjclose", adj),
    )
    bars: list[Bar] = []
    for i, stamp in enumerate(stamps):
        t = when(stamp)
        c = num(closes[i])
        if t is None or c is None or c <= 0:
            continue  # Yahoo leaves null rows for halted or not-yet-printed sessions
        bars.append(
            Bar(
                t, t.astimezone(tz).date(), num(opens[i]), num(highs[i]), num(lows[i]), c, num(adjs[i]), num(vols[i]), i
            )
        )
    period = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    itype = meta.get("instrumentType")
    return Chart(
        symbol=str(meta.get("symbol") or ""),
        currency=meta.get("currency"),
        instrument_type=itype,
        asset_class=ASSET_CLASSES.get(str(itype), "unknown"),
        exchange=meta.get("exchangeName"),
        full_exchange_name=meta.get("fullExchangeName"),
        exchange_timezone=tz_name,
        name=meta.get("longName") or meta.get("shortName"),
        price=num(meta.get("regularMarketPrice")),
        price_time=when(meta.get("regularMarketTime")),
        day_high=num(meta.get("regularMarketDayHigh")),
        day_low=num(meta.get("regularMarketDayLow")),
        volume=num(meta.get("regularMarketVolume")),
        fifty_two_week_high=num(meta.get("fiftyTwoWeekHigh")),
        fifty_two_week_low=num(meta.get("fiftyTwoWeekLow")),
        chart_previous_close=num(meta.get("chartPreviousClose")),
        previous_close=num(meta.get("previousClose")),
        market_state=meta.get("marketState"),
        regular_start=when(period.get("start")),
        regular_end=when(period.get("end")),
        bars=bars,
    )


# A shared set of names for automatic routing. Explicit Yahoo symbols are checked against the
# chart metadata, so callers need not extend this list to research another US stock.
US_STOCKS = {
    "NVDA": "NVIDIA",
    "AAPL": "Apple",
    "AMD": "AMD",
    "MSFT": "Microsoft",
    "GOOGL": "Alphabet",
    "GOOG": "Alphabet Class C",
    "META": "Meta Platforms",
    "AMZN": "Amazon",
    "TSLA": "Tesla",
    "COIN": "Coinbase Global",
    "CRCL": "Circle Internet Group",
    "MSTR": "Strategy Inc",
    "PLTR": "Palantir",
    "AVGO": "Broadcom",
    "NFLX": "Netflix",
    "INTC": "Intel",
    "JPM": "JPMorgan",
    "HOOD": "Robinhood",
    "MU": "Micron",
}
US_FUNDS = {
    "SPY": "SPDR S&P 500 ETF",
    "QQQ": "Invesco QQQ",
    "IWM": "iShares Russell 2000 ETF",
    "DIA": "SPDR Dow Jones Industrial Average ETF",
    "^GSPC": "S&P 500",
    "^NDX": "Nasdaq 100",
    "^VIX": "VIX",
}
US_SYMBOLS = US_STOCKS | US_FUNDS


def completed_closes(chart: Chart, as_of: datetime) -> list[tuple[datetime, float]]:
    """Daily bar labels are opens. Timestamp observations at the actual close, never at the open."""
    closes: dict[datetime, float] = {}
    for bar in chart.bars:
        if chart.asset_class == "crypto":
            end = datetime.combine(bar.session_date + timedelta(days=1), time(), tzinfo=UTC)
        else:
            try:
                session = calendar.session(bar.session_date)
            except calendar.CalendarRangeError:
                continue
            if session is None:
                continue
            end = session.close.astimezone(UTC)
        if end <= as_of and (chart.price_time is None or end <= chart.price_time + timedelta(minutes=1)):
            closes[end] = bar.close
    return sorted(closes.items())
