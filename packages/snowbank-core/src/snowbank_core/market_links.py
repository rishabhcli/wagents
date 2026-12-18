"""Deterministic parsing of prediction-market links and tickers found in chat text.

No network calls and no model: a link or ticker either matches a known shape or it is ignored.

* Kalshi URLs: ``https://kalshi.com/markets/<series>/<slug>/<event-ticker>`` (any depth) and bare
  tickers: series ``KXBTCD``, event ``KXBTCD-26DEC1817``, market ``KXBTCD-26DEC1817-T44999.99``.
* Polymarket URLs: ``https://polymarket.com/event/<event-slug>[/<market-slug>]`` and
  ``https://polymarket.com/market/<market-slug>``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

Venue = Literal["kalshi", "polymarket"]
Kind = Literal["series", "event", "market", "event_slug", "market_slug"]

_URL = re.compile(r"https?://[^\s<>()\"']+", re.I)
# Kalshi tickers are upper-case in the API; chat text may be any case. A ticker starts with a letter,
# has 3+ chars in the series, optional -<event part> and optional -<strike part>.
_KALSHI_TICKER = re.compile(
    r"(?<![A-Za-z0-9-])(KX[A-Z0-9]{2,}|[A-Z]{3,}[0-9]*)(-[0-9]{2}[A-Z]{3}[0-9]{2,6}[A-Z0-9]*)(-[A-Z]?[0-9][0-9.]*)?(?![A-Za-z0-9.-])"
)
_KALSHI_SERIES_ONLY = re.compile(r"(?<![A-Za-z0-9-])(KX[A-Z0-9]{3,})(?![A-Za-z0-9-])")


@dataclass(frozen=True)
class MarketLink:
    venue: Venue
    kind: Kind
    id: str
    url: str | None = None

    @property
    def series(self) -> str | None:
        if self.venue != "kalshi":
            return None
        return self.id.split("-")[0]


def _kalshi_kind(ticker: str) -> Kind:
    parts = ticker.split("-")
    if len(parts) >= 3:
        return "market"
    if len(parts) == 2:
        return "event"
    return "series"


def _from_url(raw: str) -> MarketLink | None:
    url = raw.rstrip(".,;:!?)")
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    parts = [p for p in parsed.path.split("/") if p]
    if host.endswith("kalshi.com") and parts and parts[0] == "markets" and len(parts) >= 2:
        # the last path element that looks like a ticker wins (event/market), else the series
        candidates = [p for p in parts[1:] if re.fullmatch(r"[A-Za-z0-9]+(-[A-Za-z0-9.]+){0,2}", p)]
        tickers = [p.upper() for p in candidates if "-" in p and re.search(r"-\d{2}[a-z]{3}\d", p, re.I)]
        if tickers:
            t = tickers[-1]
            return MarketLink("kalshi", _kalshi_kind(t), t, url)
        return MarketLink("kalshi", "series", parts[1].upper(), url)
    if host.endswith("polymarket.com") and len(parts) >= 2:
        if parts[0] == "event":
            if len(parts) >= 3:
                return MarketLink("polymarket", "market_slug", parts[2], url)
            return MarketLink("polymarket", "event_slug", parts[1], url)
        if parts[0] == "market":
            return MarketLink("polymarket", "market_slug", parts[1], url)
    return None


def find_market_links(text: str) -> list[MarketLink]:
    """Every distinct market link or Kalshi ticker in ``text``, in order of appearance."""
    found: list[MarketLink] = []
    seen: set[tuple[str, str]] = set()

    def add(link: MarketLink | None) -> None:
        if link is None:
            return
        key = (link.venue, link.id.upper() if link.venue == "kalshi" else link.id)
        if key not in seen:
            seen.add(key)
            found.append(link)

    stripped = text
    for m in _URL.finditer(text):
        add(_from_url(m.group(0)))
        stripped = stripped.replace(m.group(0), " ")
    upper = stripped.upper()
    for m in _KALSHI_TICKER.finditer(upper):
        ticker = "".join(g for g in m.groups() if g)
        add(MarketLink("kalshi", _kalshi_kind(ticker), ticker))
    for m in _KALSHI_SERIES_ONLY.finditer(upper):
        add(MarketLink("kalshi", "series", m.group(1)))
    return found
