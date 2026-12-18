"""NYSE trading calendar for 2026-2027 with session state in America/New_York.

Source: NYSE "Holidays & Trading Hours", https://www.nyse.com/markets/hours-calendars (read
2026-12-18). Holidays: 2026 Jan 1, Jan 19, Feb 16, Apr 3 (Good Friday), May 25, Jun 19, Jul 3
(Independence Day observed), Sep 7, Nov 26, Dec 25; 2027 Jan 1, Jan 18, Feb 15, Mar 26 (Good
Friday), May 31, Jun 18 (Juneteenth observed), Jul 5 (Independence Day observed), Sep 6, Nov 25,
Dec 24 (Christmas observed). Early closes at 1:00 p.m.: 2026 Nov 27 and Dec 24; 2027 Nov 26 (late
sessions close at 5:00 p.m. on those days).

Sessions (Tapes B & C / NYSE Arca): early trading 04:00-09:30, core 09:30-16:00, late trading
16:00-20:00 ET. The Arca overnight session (21:00-04:00) is reported as CLOSED here: most quotes
and references in this codebase follow the core session. Dates outside 2026-2027 raise
:class:`CalendarRangeError` rather than guessing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
SOURCE_URL = "https://www.nyse.com/markets/hours-calendars"
FIRST_YEAR, LAST_YEAR = 2026, 2027

HOLIDAYS: dict[date, str] = {
    date(2026, 1, 1): "New Year's Day",
    date(2026, 1, 19): "Martin Luther King, Jr. Day",
    date(2026, 2, 16): "Washington's Birthday",
    date(2026, 4, 3): "Good Friday",
    date(2026, 5, 25): "Memorial Day",
    date(2026, 6, 19): "Juneteenth National Independence Day",
    date(2026, 7, 3): "Independence Day (observed)",
    date(2026, 9, 7): "Labor Day",
    date(2026, 11, 26): "Thanksgiving Day",
    date(2026, 12, 25): "Christmas Day",
    date(2027, 1, 1): "New Year's Day",
    date(2027, 1, 18): "Martin Luther King, Jr. Day",
    date(2027, 2, 15): "Washington's Birthday",
    date(2027, 3, 26): "Good Friday",
    date(2027, 5, 31): "Memorial Day",
    date(2027, 6, 18): "Juneteenth National Independence Day (observed)",
    date(2027, 7, 5): "Independence Day (observed)",
    date(2027, 9, 6): "Labor Day",
    date(2027, 11, 25): "Thanksgiving Day",
    date(2027, 12, 24): "Christmas Day (observed)",
}
EARLY_CLOSES: dict[date, str] = {
    date(2026, 11, 27): "day after Thanksgiving",
    date(2026, 12, 24): "Christmas Eve",
    date(2027, 11, 26): "day after Thanksgiving",
}
PRE_OPEN = time(4, 0)
REGULAR_OPEN = time(9, 30)
REGULAR_CLOSE = time(16, 0)
EARLY_CLOSE = time(13, 0)
POST_CLOSE = time(20, 0)
EARLY_POST_CLOSE = time(17, 0)


class SessionState(StrEnum):
    PRE = "PRE"
    REGULAR = "REGULAR"
    POST = "POST"
    CLOSED = "CLOSED"


class CalendarRangeError(ValueError):
    """The date is outside the years this calendar covers."""


def _check(d: date) -> None:
    if not FIRST_YEAR <= d.year <= LAST_YEAR:
        raise CalendarRangeError(f"NYSE calendar covers {FIRST_YEAR}-{LAST_YEAR}; {d.isoformat()} is outside it")


def is_trading_day(d: date) -> bool:
    _check(d)
    return d.weekday() < 5 and d not in HOLIDAYS


def holiday_name(d: date) -> str | None:
    return HOLIDAYS.get(d)


def is_early_close(d: date) -> bool:
    return d in EARLY_CLOSES


@dataclass(frozen=True)
class SessionTimes:
    day: date
    pre_open: datetime  # all aware, America/New_York
    open: datetime
    close: datetime
    post_close: datetime
    early_close: bool

    def utc(self, at: datetime) -> datetime:
        return at.astimezone(UTC)


def session(d: date) -> SessionTimes | None:
    """Session times for a trading day; None on weekends and holidays."""
    if not is_trading_day(d):
        return None
    early = is_early_close(d)

    def at(t: time) -> datetime:
        return datetime.combine(d, t, tzinfo=NEW_YORK)

    return SessionTimes(
        d,
        at(PRE_OPEN),
        at(REGULAR_OPEN),
        at(EARLY_CLOSE if early else REGULAR_CLOSE),
        at(EARLY_POST_CLOSE if early else POST_CLOSE),
        early,
    )


def session_state(at: datetime) -> SessionState:
    local = at.astimezone(NEW_YORK)
    s = session(local.date())
    if s is None:
        return SessionState.CLOSED
    if s.pre_open <= local < s.open:
        return SessionState.PRE
    if s.open <= local < s.close:
        return SessionState.REGULAR
    if s.close <= local < s.post_close:
        return SessionState.POST
    return SessionState.CLOSED


def next_trading_day(d: date) -> date:
    nxt = d + timedelta(days=1)
    while not is_trading_day(nxt):
        nxt += timedelta(days=1)
    return nxt


def previous_trading_day(d: date) -> date:
    prv = d - timedelta(days=1)
    while not is_trading_day(prv):
        prv -= timedelta(days=1)
    return prv


def next_open(at: datetime) -> datetime:
    """The next regular-session open strictly after ``at`` (aware, America/New_York)."""
    local = at.astimezone(NEW_YORK)
    s = session(local.date())
    if s is not None and local < s.open:
        return s.open
    nxt = session(next_trading_day(local.date()))
    assert nxt is not None
    return nxt.open


def last_close(at: datetime) -> datetime:
    """The most recent regular-session close at or before ``at``."""
    local = at.astimezone(NEW_YORK)
    s = session(local.date())
    if s is not None and local >= s.close:
        return s.close
    prv = session(previous_trading_day(local.date()))
    assert prv is not None
    return prv.close


def describe(at: datetime) -> str:
    """One line for reports, e.g. 'REGULAR (closes 13:00 ET, early close: Christmas Eve)'."""
    local = at.astimezone(NEW_YORK)
    state = session_state(at)
    s = session(local.date())
    if s is None:
        why = HOLIDAYS.get(local.date()) or "weekend"
        return f"CLOSED ({why}); next open {next_open(at):%a %Y-%m-%d %H:%M} ET"
    early = f", early close: {EARLY_CLOSES[local.date()]}" if s.early_close else ""
    if state is SessionState.REGULAR:
        return f"REGULAR (closes {s.close:%H:%M} ET{early})"
    if state is SessionState.PRE:
        return f"PRE (regular open {s.open:%H:%M} ET{early})"
    if state is SessionState.POST:
        return f"POST (regular session closed {s.close:%H:%M} ET{early})"
    return f"CLOSED; next open {next_open(at):%a %Y-%m-%d %H:%M} ET"


def close_count(start: datetime, end: datetime) -> int:
    """Number of regular session closes in (start, end], including early closes."""
    day = start.astimezone(NEW_YORK).date()
    count = 0
    while day <= end.astimezone(NEW_YORK).date():
        hours = session(day)
        if hours and start < hours.close <= end:
            count += 1
        day += timedelta(days=1)
    return count
