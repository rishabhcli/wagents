"""Normalised records produced by ThesisLab adapters.

Every record keeps the :class:`SourcePayload` it came from so provenance (source, endpoint,
retrieval time, live/cached/fixture/unavailable) can be attached to any value derived from it.
Parsing functions are pure (raw payload in, records out) so contract tests can run them against
recorded payloads.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from snowbank_core.schemas import DataStatus, Provenance
from snowbank_core.sources import SourcePayload


@dataclass
class Document:
    source_id: str
    source: str
    title: str
    text: str
    text_basis: str  # full_text | abstract | summary | metadata_only
    payload: SourcePayload
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    venue: str | None = None
    url: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    published: datetime | None = None
    citations: int | None = None

    def provenance(self, note: str | None = None) -> Provenance:
        return self.payload.provenance(document=self.url or self.source_id, note=note)


@dataclass
class Series:
    source: str
    series_id: str
    name: str
    unit: str
    frequency: str
    points: list[tuple[datetime, float]]
    payload: SourcePayload
    raw_field: str = "value"

    @property
    def ok(self) -> bool:
        return self.payload.status is not DataStatus.UNAVAILABLE and len(self.points) > 0

    def upto(self, as_of: datetime) -> list[tuple[datetime, float]]:
        return [(t, v) for t, v in self.points if t <= as_of]

    def provenance_at(self, t: datetime | None, value: float | None, note: str | None = None) -> Provenance:
        return self.payload.provenance(
            raw_field=f"{self.series_id}.{self.raw_field}",
            raw_value=value,
            source_timestamp=t,
            note=note,
        )


@dataclass
class MarketSnapshot:
    venue: str
    market_id: str
    title: str | None
    settlement_text: str | None
    settlement_sources: list[str]
    yes_bid: float | None
    yes_ask: float | None
    last: float | None
    volume: float | None
    depth_at_ask: float | None
    close_time: datetime | None
    strike_type: str | None
    floor_strike: float | None
    cap_strike: float | None
    payload: SourcePayload
    source_timestamp: datetime | None = None

    @property
    def mid(self) -> float | None:
        if self.yes_bid is not None and self.yes_ask is not None and self.yes_ask >= self.yes_bid:
            return (self.yes_bid + self.yes_ask) / 2
        return self.last


@dataclass
class WeatherForecast:
    name: str
    periods: list[tuple[datetime, datetime, float, bool]]  # start, end, temperature °F, is_daytime
    payload: SourcePayload


@dataclass
class Normals:
    station: str
    hdd_by_day: dict[str, float]  # "MM-DD" -> normal heating degree days
    tavg_by_day: dict[str, float]
    payload: SourcePayload


@dataclass
class StorageReport:
    report_date: datetime | None
    week_ending: datetime | None
    total_bcf: float | None
    net_change_bcf: float | None
    year_ago_bcf: float | None
    five_year_avg_bcf: float | None
    payload: SourcePayload


@dataclass
class FundingSnapshot:
    venue: str
    symbol: str
    current_rate: float | None
    interval_hours: float | None
    history: list[tuple[datetime, float]]
    mark_price: float | None
    open_interest: float | None
    payload: SourcePayload


_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def strip_html(text: str | None) -> str:
    if not text:
        return ""
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text)
    return _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", text))).strip()


def as_float(value: Any) -> float | None:
    if value is None or value == "" or value == ".":
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out and abs(out) != float("inf") else None
