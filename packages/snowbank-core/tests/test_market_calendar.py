"""NYSE calendar 2026-2027: holidays, observed holidays, half days and sessions across DST."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from snowbank_core.marketdata import calendar as cal
from snowbank_core.marketdata.calendar import NEW_YORK, SessionState

pytestmark = pytest.mark.unit


def et(y: int, m: int, d: int, hh: int, mm: int = 0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=NEW_YORK)


@pytest.mark.parametrize(
    "day",
    [
        date(2026, 1, 1),
        date(2026, 1, 19),
        date(2026, 2, 16),
        date(2026, 4, 3),
        date(2026, 5, 25),
        date(2026, 6, 19),
        date(2026, 7, 3),  # July 4 falls on a Saturday: observed Friday
        date(2026, 9, 7),
        date(2026, 11, 26),
        date(2026, 12, 25),
        date(2027, 1, 1),
        date(2027, 3, 26),
        date(2027, 6, 18),  # Juneteenth observed
        date(2027, 7, 5),  # July 4 falls on a Sunday: observed Monday
        date(2027, 11, 25),
        date(2027, 12, 24),  # Christmas observed
    ],
)
def test_holidays_are_closed_all_day(day: date) -> None:
    assert not cal.is_trading_day(day)
    assert cal.holiday_name(day)
    assert cal.session(day) is None
    assert cal.session_state(datetime.combine(day, datetime.min.time(), tzinfo=NEW_YORK).replace(hour=11)) is (
        SessionState.CLOSED
    )


def test_ordinary_days_around_observed_holidays_are_full_days() -> None:
    for day in (date(2026, 7, 2), date(2027, 7, 2), date(2027, 12, 23), date(2027, 12, 31), date(2026, 12, 18)):
        s = cal.session(day)
        assert s is not None and not s.early_close and s.close.hour == 16


def test_half_days_close_at_one_and_post_at_five() -> None:
    for day in (date(2026, 11, 27), date(2026, 12, 24), date(2027, 11, 26)):
        s = cal.session(day)
        assert s is not None and s.early_close and (s.close.hour, s.post_close.hour) == (13, 17)
    assert cal.session_state(et(2026, 12, 24, 12, 59)) is SessionState.REGULAR
    assert cal.session_state(et(2026, 12, 24, 13, 0)) is SessionState.POST
    assert cal.session_state(et(2026, 12, 24, 17, 0)) is SessionState.CLOSED
    assert "early close: Christmas Eve" in cal.describe(et(2026, 12, 24, 10))


def test_session_boundaries_in_winter_and_summer_time() -> None:
    # EST (UTC-5): 09:30 ET = 14:30 UTC
    assert cal.session_state(datetime(2026, 12, 18, 14, 29, tzinfo=UTC)) is SessionState.PRE
    assert cal.session_state(datetime(2026, 12, 18, 14, 30, tzinfo=UTC)) is SessionState.REGULAR
    assert cal.session_state(datetime(2026, 12, 18, 21, 0, tzinfo=UTC)) is SessionState.POST
    # EDT (UTC-4) after the 2026-03-08 change: 09:30 ET = 13:30 UTC
    assert cal.session_state(datetime(2026, 3, 9, 13, 29, tzinfo=UTC)) is SessionState.PRE
    assert cal.session_state(datetime(2026, 3, 9, 13, 30, tzinfo=UTC)) is SessionState.REGULAR
    assert cal.session_state(datetime(2026, 3, 9, 20, 0, tzinfo=UTC)) is SessionState.POST
    # back to EST after 2026-11-01
    assert cal.session_state(datetime(2026, 11, 2, 14, 29, tzinfo=UTC)) is SessionState.PRE
    assert cal.session_state(datetime(2026, 11, 2, 14, 30, tzinfo=UTC)) is SessionState.REGULAR
    # early trading starts at 04:00 ET; late trading ends at 20:00 ET
    assert cal.session_state(et(2026, 12, 18, 3, 59)) is SessionState.CLOSED
    assert cal.session_state(et(2026, 12, 18, 4, 0)) is SessionState.PRE
    assert cal.session_state(et(2026, 12, 18, 20, 0)) is SessionState.CLOSED
    assert cal.session_state(et(2026, 12, 19, 11)) is SessionState.CLOSED  # Saturday


def test_next_open_and_last_close_skip_weekends_and_holidays() -> None:
    assert cal.next_open(et(2026, 12, 19, 11)) == et(2026, 12, 21, 9, 30)
    assert cal.next_open(et(2026, 12, 24, 18)) == et(2026, 12, 28, 9, 30)  # Christmas Friday skipped
    assert cal.next_open(et(2026, 12, 18, 8)) == et(2026, 12, 18, 9, 30)
    assert cal.last_close(et(2026, 12, 28, 8)) == et(2026, 12, 24, 13, 0)  # the half day
    assert cal.last_close(et(2026, 12, 18, 16, 0)) == et(2026, 12, 18, 16, 0)
    assert cal.next_trading_day(date(2027, 7, 2)) == date(2027, 7, 6)
    assert cal.previous_trading_day(date(2026, 4, 6)) == date(2026, 4, 2)  # Good Friday skipped
    assert cal.describe(et(2026, 12, 25, 10)).startswith("CLOSED (Christmas Day)")


def test_outside_the_published_range_is_an_error_not_a_guess() -> None:
    with pytest.raises(cal.CalendarRangeError):
        cal.is_trading_day(date(2028, 1, 3))
