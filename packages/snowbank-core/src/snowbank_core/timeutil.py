"""Time handling: UTC everywhere, injectable clocks, tolerant timestamp parsing."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    """Wall clock in UTC."""

    def now(self) -> datetime:
        return datetime.now(UTC)


@dataclass
class FixedClock:
    """A clock pinned to one instant; ``advance`` moves it forward (tests, replays)."""

    instant: datetime
    _offset: timedelta = field(default_factory=timedelta)

    def __post_init__(self) -> None:
        self.instant = ensure_utc(self.instant)

    def now(self) -> datetime:
        return self.instant + self._offset

    def advance(self, seconds: float) -> None:
        self._offset += timedelta(seconds=seconds)


def ensure_utc(value: datetime) -> datetime:
    """Attach UTC to naive datetimes and convert aware ones to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def utcnow() -> datetime:
    return datetime.now(UTC)


def parse_timestamp(value: object) -> datetime | None:
    """Parse epoch seconds/milliseconds/microseconds/nanoseconds or ISO-8601 strings.

    Returns ``None`` for empty or unparseable input instead of guessing.
    """
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return ensure_utc(value)
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return _from_epoch(float(value))
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return _from_epoch(float(text))
        except ValueError:
            pass
        candidate = text.replace("Z", "+00:00") if text.endswith("Z") else text
        try:
            return ensure_utc(datetime.fromisoformat(candidate))
        except ValueError:
            return None
    return None


def _from_epoch(number: float) -> datetime | None:
    if number <= 0:
        return None
    magnitude = abs(number)
    if magnitude > 1e17:  # nanoseconds
        number /= 1e9
    elif magnitude > 1e14:  # microseconds
        number /= 1e6
    elif magnitude > 1e11:  # milliseconds
        number /= 1e3
    try:
        return datetime.fromtimestamp(number, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return ensure_utc(value).isoformat().replace("+00:00", "Z")


def age_seconds(observed: datetime | None, as_of: datetime) -> float | None:
    if observed is None:
        return None
    return (ensure_utc(as_of) - ensure_utc(observed)).total_seconds()
