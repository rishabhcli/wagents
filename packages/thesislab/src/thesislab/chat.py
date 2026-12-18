"""ThesisLab on the Agent Chat Protocol: request drafts, form fields, chat summaries, watches, consultations.

Everything here is deterministic. The only model call in the chat path is ``thesislab.parse_request``
(see ``prompts.py``), and its draft is checked before use: a threshold or time is kept only when its quote
appears in the message, a market id only when it appears in the message, and anything missing stays missing
so request validation names it and the chat layer can ask for it with a form card.

Every number in a chat summary is read from the response; nothing here changes the analysis.
"""

from __future__ import annotations

import math
import re
from datetime import UTC, date, datetime, time
from typing import TYPE_CHECKING, Any, Literal

from snowbank_core.chat.types import (
    ChatSummary,
    ConsultRequest,
    ConsultResult,
    FormFieldSpec,
    NextStep,
    SummaryRow,
    WatchCondition,
    WatchSpec,
)
from snowbank_core.inference.grounding import normalize_text
from snowbank_core.market_links import MarketLink, find_market_links
from snowbank_core.marketdata import calendar, yahoo
from snowbank_core.render import money, num, pct
from snowbank_core.schemas import DataStatus, ValidationIssue
from snowbank_core.timeutil import ensure_utc, iso, parse_timestamp
from snowbank_core.validation import issue

from thesislab.adapters.papers import SCHOLARLY_SOURCES
from thesislab.schemas import ALL_SOURCE_FAMILIES, SCHEMA_VERSION, ThesisResponse

if TYPE_CHECKING:
    from snowbank_core.config import Settings

    from thesislab.adapters.common import MarketSnapshot
    from thesislab.prompts import ThesisDraft
    from thesislab.schemas import ThesisRequest

VENUE_NAMES = {"kalshi": "Kalshi", "polymarket": "Polymarket", "1024ex": "1024EX"}
# ThesisLab market venues -> PositionForge venues (1024EX event markets are read from mainnet: paper only there).
POSITIONFORGE_VENUES = {"kalshi": "kalshi", "polymarket": "polymarket", "1024ex": "1024ex_mainnet"}

# Series that chat drafts and form answers may name by shorthand ("bls:CUSR0000SA0:pct_change_mom").
# (source, series) -> (label, transform, frequency, unit, rounding_decimals)
KNOWN_SERIES: dict[tuple[str, str], tuple[str, str, str, str, int | None]] = {
    ("binance", "BTCUSDT"): ("Bitcoin price (Binance BTCUSDT)", "level", "daily", "USDT", None),
    ("binance", "ETHUSDT"): ("Ether price (Binance ETHUSDT)", "level", "daily", "USDT", None),
    ("bls", "CUSR0000SA0"): (
        "US CPI, month over month (BLS, seasonally adjusted)",
        "pct_change_mom",
        "monthly",
        "percent",
        1,
    ),
    ("bls", "CUUR0000SA0"): ("US CPI, year over year (BLS)", "pct_change_yoy", "monthly", "percent", 1),
    ("bls", "CUSR0000SA0L1E"): ("US core CPI, month over month (BLS)", "pct_change_mom", "monthly", "percent", 1),
    ("bls", "CUUR0000SA0L1E"): ("US core CPI, year over year (BLS)", "pct_change_yoy", "monthly", "percent", 1),
    ("bls", "LNS14000000"): ("US unemployment rate (BLS U-3)", "level", "monthly", "percent", 1),
    ("eia", "NG.RNGWHHD.D"): ("Henry Hub natural gas spot (EIA)", "level", "daily", "USD/MMBtu", None),
    ("eia", "PET.RWTC.D"): ("WTI crude oil spot (EIA)", "level", "daily", "USD/bbl", None),
    ("fred", "DGS10"): ("US 10-year Treasury yield (FRED)", "level", "daily", "percent", None),
    ("fred", "DFF"): ("Effective federal funds rate (FRED)", "level", "daily", "percent", None),
    ("fred", "GASREGW"): ("US regular gasoline retail price (FRED)", "level", "weekly", "USD/gal", None),
}
DEFAULT_FREQUENCY = {
    "hyperliquid": "hourly",
    "yahoo": "daily",
    "binance": "daily",
    "bls": "monthly",
    "fred": "daily",
    "eia": "daily",
}
RESOLUTION_SOURCES = {
    "yahoo": "Yahoo Finance {series} regular session close",
    "hyperliquid": "Hyperliquid {series} perpetual candle close",
    "binance": "Binance {series} spot (data-api.binance.vision)",
    "bls": "BLS series {series} as first published",
    "eia": "EIA series {series}",
    "fred": "FRED series {series}",
}
# Funding venues for crypto targets (same set as the shipped BTC example): OKX, plus the sponsor venues
# Riverbit (testnet) and 1024EX.
FUNDING_SYMBOLS = {
    "BTCUSDT": [
        {"venue": "okx", "symbol": "BTC-USDT-SWAP"},
        {"venue": "riverbit", "symbol": "BTC"},
        {"venue": "ex1024", "symbol": "BTC-USDC"},
    ],
    "ETHUSDT": [
        {"venue": "okx", "symbol": "ETH-USDT-SWAP"},
        {"venue": "riverbit", "symbol": "ETH"},
        {"venue": "ex1024", "symbol": "ETH-USDC"},
    ],
}
# Demand-weighted heating-degree-day points for Henry Hub targets (from the shipped natural-gas example).
NATGAS_NOAA_POINTS = [
    {"name": "New York", "lat": 40.7789, "lon": -73.9692, "ncei_station": "USW00094728", "weight": 3},
    {"name": "Chicago", "lat": 41.9786, "lon": -87.9048, "ncei_station": "USW00094846", "weight": 3},
    {"name": "Philadelphia", "lat": 39.8733, "lon": -75.2268, "ncei_station": "USW00013739", "weight": 1.5},
    {"name": "Boston", "lat": 42.3606, "lon": -71.0097, "ncei_station": "USW00014739", "weight": 1.5},
]
NATGAS_SERIES = {("eia", "NG.RNGWHHD.D"), ("fred", "DHHNGSP")}
CPI_MOM_SERIES = {"CUSR0000SA0", "CUSR0000SA0L1E", "CPIAUCSL"}
# Families whose only contribution needs the model (document evidence) or paid news; see recheck_request.
DOCUMENT_FAMILIES = {"papers", "central_bank_research", "company"}

_NUMBER = re.compile(
    r"(?P<sign>[-+−])?\$?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(?P<suffix>k\b|m\b)?", re.I
)
_MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
_MONTH_PAT = "|".join(_MONTHS)
_DATE_TOKEN_RE = re.compile(
    rf"(?P<iso>\b\d{{4}}-\d{{2}}-\d{{2}}\b)"
    rf"|(?P<mdy_word>\b(?P<m1>{_MONTH_PAT})\.?\s+(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s+|\s+of\s+)(?P<y1>\d{{4}})\b)"
    rf"|(?P<dmy_word>\b(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?(?P<m2>{_MONTH_PAT})\.?\s*,?\s*(?P<y2>\d{{4}})\b)"
    rf"|(?P<slash>\b(?P<sm>\d{{1,2}})/(?P<sd>\d{{1,2}})/(?P<sy>\d{{4}})\b)",
    re.I,
)


def dates_in_text(text: str) -> list[date]:
    """Extract calendar dates written as YYYY-MM-DD, 'Month DD, YYYY', 'DD Month YYYY', or MM/DD/YYYY."""
    found: list[date] = []
    for m in _DATE_TOKEN_RE.finditer(text or ""):
        try:
            if m.group("iso"):
                parsed = date.fromisoformat(m.group("iso"))
            elif m.group("mdy_word"):
                parsed = date(int(m.group("y1")), _MONTHS[m.group("m1").lower()], int(m.group("d1")))
            elif m.group("dmy_word"):
                parsed = date(int(m.group("y2")), _MONTHS[m.group("m2").lower()], int(m.group("d2")))
            else:
                parsed = date(int(m.group("sy")), int(m.group("sm")), int(m.group("sd")))
        except ValueError:
            continue
        if parsed not in found:
            found.append(parsed)
    return found


# ----------------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------------
def venue_name(venue: str) -> str:
    return VENUE_NAMES.get(venue, venue)


def _clip(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _cents(value: float | None, *, sign: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return "n/a"
    return f"{value * 100:{'+' if sign else ''}.1f}¢"


def _val(x: float | None) -> str:
    if x is None:
        return "n/a"
    text = f"{x:,.4f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


_CMP_NAMES = {">": "gt", ">=": "ge", "<": "lt", "<=": "le", "==": "eq", "!=": "ne"}


def numbers_in(text: str) -> list[float]:
    """Numbers written in ``text`` (thousands separators, $ and k/m suffixes understood)."""
    out: list[float] = []
    for m in _NUMBER.finditer(text or ""):
        try:
            value = float(m.group("num").replace(",", ""))
        except ValueError:
            continue
        suffix = (m.group("suffix") or "").lower()
        value *= {"k": 1e3, "m": 1e6}.get(suffix, 1.0)
        if m.group("sign") in ("-", "−"):
            value = -value
        out.append(value)
    return out


def _number_stated(value: float, quote: str | None, message: str) -> bool:
    """The model's number is kept only if its quote is in the message and the quote states that number."""
    if quote is None or not quote.strip():
        return False
    if normalize_text(quote).strip(" \"'") not in normalize_text(message):
        return False
    tol = 1e-9 * max(1.0, abs(value))
    return any(abs(n - value) <= tol or abs(abs(n) - abs(value)) <= tol for n in numbers_in(quote))


def _quote_in_message(quote: str | None, message: str) -> bool:
    return bool(quote and quote.strip()) and normalize_text(quote or "").strip(" \"'") in normalize_text(message)


def coerce_time(value: Any) -> str | None:
    """ISO-8601 UTC for a timestamp typed in chat or a form (date-only means 00:00 UTC)."""
    if isinstance(value, datetime):
        return ensure_utc(value).isoformat()
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace(" UTC", "Z").replace(" utc", "Z")
    parsed = parse_timestamp(text)
    if parsed is None:
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d", "%Y-%m-%d %H:%MZ", "%Y-%m-%dT%H:%MZ"):
            try:
                parsed = datetime.strptime(text.removesuffix("Z"), fmt.removesuffix("Z")).replace(tzinfo=UTC)
                break
            except ValueError:
                continue
    return parsed.isoformat() if parsed is not None else None


def _coerce_if_needed(value: Any) -> Any:
    """Leave ISO-8601 strings alone (valid requests stay byte-identical); convert other typed times."""
    if not isinstance(value, str):
        return value
    try:
        datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return value
    except ValueError:
        return coerce_time(value) or value


def market_refs_from_text(text: str) -> list[dict[str, Any]]:
    """Market references (MarketRef JSON) for links and Kalshi market tickers written in ``text``."""
    refs: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def add(venue: str, market_id: str) -> None:
        key = (venue, market_id.upper() if venue == "kalshi" else market_id)
        if key not in seen:
            seen.add(key)
            refs.append({"venue": venue, "market_id": market_id})

    for link in find_market_links(text or ""):
        if link.venue == "kalshi" and link.kind == "market":
            add("kalshi", link.id.upper())
        elif link.venue == "polymarket" and link.kind in ("market_slug", "event_slug"):
            add("polymarket", link.id)
    return refs


def links_payload(links: list[MarketLink]) -> list[dict[str, Any]]:
    return [{"venue": lk.venue, "kind": lk.kind, "id": lk.id, "url": lk.url} for lk in links]


def expand_observable(value: str) -> dict[str, Any] | None:
    """``source:series[:transform]`` -> Observable JSON (known series fill transform/frequency); ``none`` -> None."""
    parts = [p.strip() for p in value.split(":") if p.strip()]
    if not parts or parts[0].lower() in ("none", "no", "-"):
        return None
    source = parts[0].lower()
    if source not in DEFAULT_FREQUENCY or len(parts) < 2:
        raise ValueError(f"'{value}' is not source:series (source one of binance, hyperliquid, yahoo, bls, eia, fred)")
    series = parts[1].upper() if source in ("binance", "bls", "yahoo", "hyperliquid") else parts[1]
    known = KNOWN_SERIES.get((source, series))
    transform = parts[2] if len(parts) > 2 else (known[1] if known else "level")
    frequency = known[2] if known else DEFAULT_FREQUENCY[source]
    return {"source": source, "series": series, "transform": transform, "frequency": frequency}


# ----------------------------------------------------------------------------------------------
# chat text -> request draft
# ----------------------------------------------------------------------------------------------
def crypto_checks(coin: str) -> list[dict[str, str]]:
    venues = ["hyperliquid", "coinbase", "kraken"]
    if coin in ("BTC", "ETH"):
        venues.insert(1, "deribit")
    return [{"venue": v, "symbol": coin} for v in venues]


def required_families(observable: dict[str, Any] | None, has_market: bool) -> list[str]:
    fams: list[str] = ["papers"]
    if observable:
        src, series = observable.get("source"), observable.get("series")
        if src in ("binance", "hyperliquid", "yahoo"):
            fams += ["exchange", "historical_analogues"]
            if src == "yahoo":
                fams.append("company")
        else:
            fams += ["official_data", "historical_analogues"]
            if src in ("bls", "fred"):
                fams.append("central_bank_research")
        if (src, series) in NATGAS_SERIES:
            fams += ["physical", "central_bank_research"]
    if has_market:
        fams.append("prediction_markets")
    return fams


def draft_to_request(
    draft: ThesisDraft, message: str, links: list[MarketLink], *, glasser_allowed: bool
) -> tuple[dict[str, Any], list[str]]:
    """Assemble an unvalidated request from the parsed draft. Returns (payload, notes).

    Missing essentials stay missing so that validation names them (``target.threshold``,
    ``target.resolution_time``, ``target.observable``...): the chat layer turns those issues into a form card.
    """
    notes: list[str] = []
    t = draft.target
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "question": _clip(draft.question if len(draft.question or "") >= 10 else message, 2000),
    }
    if draft.hypothesis:
        payload["hypothesis"] = _clip(draft.hypothesis, 1000)

    # -- the decision market: only an id that is written in the message --------------------------
    market: dict[str, Any] | None = None
    in_text = market_refs_from_text(message)
    if draft.decision_market is not None:
        mid = draft.decision_market.market_id.strip()
        written = normalize_text(mid) in normalize_text(message) or any(
            r["market_id"].upper() == mid.upper() for r in in_text
        )
        if written and mid:
            market = {
                "venue": draft.decision_market.venue,
                "market_id": mid.upper() if draft.decision_market.venue == "kalshi" else mid,
            }
        else:
            notes.append(f"ignored market id '{_clip(mid, 60)}' because it is not written in the message")
    if market is None and in_text:
        market = in_text[0]

    # -- target -----------------------------------------------------------------------------------
    target: dict[str, Any] = {"kind": t.kind}
    observable = t.observable.model_dump(exclude_none=True) if t.observable is not None else None
    if observable is not None:
        known = KNOWN_SERIES.get((observable["source"], observable["series"]))
        if known is not None and t.rounding_decimals is None and known[4] is not None:
            target["rounding_decimals"] = known[4]
        target["observable"] = observable
    elif t.kind == "threshold" and market is None:
        # Without a series or a market nothing can estimate a threshold target: ask for the series.
        target["observable"] = {}
    if t.comparator is not None:
        target["comparator"] = t.comparator
    if t.threshold is not None:
        if _number_stated(t.threshold, t.threshold_quote, message):
            target["threshold"] = t.threshold
        else:
            notes.append(f"threshold {t.threshold:g} dropped: '{t.threshold_quote}' does not state it in the message")
    if t.rounding_decimals is not None:
        target["rounding_decimals"] = t.rounding_decimals
    if t.unit:
        target["unit"] = _clip(t.unit, 40)
    when = coerce_time(t.resolution_time_utc)
    stock = observable is not None and observable["source"] == "yahoo"
    if stock and not market:
        # Resolve an explicit date-only stock question against exchange hours (including month-name dates and
        # early-close days such as Dec 24). Leave any stated clock time intact for semantic validation.
        dates = dates_in_text(message)
        if len(dates) == 1 and not re.search(r"\b\d{1,2}(:\d{2}|\s*[ap]m\b)|noon|midnight", message, re.I):
            try:
                session = calendar.session(dates[0])
            except calendar.CalendarRangeError:
                session = None
            if session:
                target["resolution_time"] = session.close.astimezone(UTC).isoformat()
                when = None
            elif dates[0]:
                # Holiday/weekend date without an explicit session: preserve the New York calendar date (16:00 ET)
                # so validate_semantics names the exact holiday/weekend date rather than shifting to the prior ET day.
                target["resolution_time"] = (
                    datetime.combine(dates[0], time(16, 0), tzinfo=calendar.NEW_YORK).astimezone(UTC).isoformat()
                )
                when = None
    if when is not None:
        if _quote_in_message(t.resolution_time_quote, message):
            target["resolution_time"] = when
        else:
            notes.append("resolution time dropped: its quote is not in the message")
    description = t.description if t.description and len(t.description) >= 10 else payload["question"]
    target["description"] = _clip(description, 1000)
    # A stock draft may assume a normal close on a half-day. The pipeline supplies
    # actual hours after validating the final target, including edits made in chat.
    source_text = None if stock and not market else t.resolution_source
    if not source_text and observable:
        source_text = RESOLUTION_SOURCES[observable["source"]].format(series=observable["series"])
    if not source_text and market:
        source_text = f"{venue_name(market['venue'])} {market['market_id']} rules"
    target["resolution_source"] = _clip(source_text or "as stated in the question", 300)
    payload["target"] = target

    deadline = coerce_time(draft.decision_deadline_utc)
    if deadline is not None:
        payload["decision_deadline"] = deadline

    # -- sources ----------------------------------------------------------------------------------
    allowed = set(ALL_SOURCE_FAMILIES)
    # "company" is the paid-news family (added below only when Glasser runs are allowed); a prediction-market family
    # without a market would only mark the run partial.
    dropped = {"company"} | (set() if market is not None else {"prediction_markets"})
    fams: list[str] = [str(f) for f in draft.families if f in allowed and f not in dropped]
    fams += required_families(observable, market is not None)
    sources: dict[str, Any] = {"search_terms": [_clip(s, 120) for s in draft.search_terms[:4] if s.strip()]}
    if market is not None:
        sources["markets"] = [market]
    if observable:
        series = observable["series"]
        if observable["source"] == "binance" and series in FUNDING_SYMBOLS:
            sources["exchange_symbols"] = FUNDING_SYMBOLS[series]
        if observable["source"] in ("binance", "hyperliquid"):
            coin = series.upper().removesuffix("USDT") if observable["source"] == "binance" else series.upper()
            sources["exchange_symbols"] = [*sources.get("exchange_symbols", []), *crypto_checks(coin)][:6]
        if observable["source"] in ("bls", "fred") and series in CPI_MOM_SERIES:
            sources["fred_series"] = ["GASREGW"]  # the gasoline nowcast driver used by the CPI example
        if (observable["source"], series) in NATGAS_SERIES:
            sources["eia_storage"] = True
            sources["noaa_points"] = NATGAS_NOAA_POINTS
    if glasser_allowed and draft.news_query:
        # Paid news is opt-in (SNOWBANK_GLASSER_ALLOW_RUNS); the adapter's spend policy still caps every run.
        sources["glasser_queries"] = [_clip(draft.news_query, 200)]
        fams.append("company")
    sources["families"] = list(dict.fromkeys(fams))
    payload["sources"] = sources

    context: dict[str, Any] = {}
    if draft.asset:
        context["asset"] = _clip(draft.asset, 80)
    if market is not None:
        context["market"] = _clip(f"{venue_name(market['venue'])} {market['market_id']}", 120)
    # Don't repeat the parser's unverified session commentary in a stock dossier.
    # Keep validation warnings and the distinction between a close and a touch.
    if stock and re.search(r"\b(?:by|before)\b", message, re.I):
        notes.append("The target is evaluated at the session close. Earlier touches are excluded.")
    parse_notes = " ".join(x for x in ["" if stock else draft.notes, *notes] if x)
    if parse_notes:
        context["notes"] = _clip("Read from chat: " + parse_notes, 1000)
    if context:
        payload["context"] = context
    if draft.competing_hypotheses:
        payload["competing_hypotheses"] = [_clip(h, 300) for h in draft.competing_hypotheses[:3]]

    if market is not None and draft.capital is not None:
        if any(abs(n - draft.capital) <= 1e-6 * max(1.0, draft.capital) for n in numbers_in(message)):
            payload["decision"] = {"market": market, "capital": draft.capital}
        else:
            notes.append("capital dropped: the amount is not written in the message")
    return payload, notes


def fill_from_market(payload: dict[str, Any], snap: MarketSnapshot) -> list[str]:
    """Fill what the message left out from the contract's own structured fields (never from the model)."""
    if snap.payload.status is DataStatus.UNAVAILABLE:
        return [f"{venue_name(snap.venue)} {snap.market_id} could not be read ({snap.payload.error or 'unavailable'})"]
    target = payload.setdefault("target", {})
    filled: list[str] = []
    if "resolution_time" not in target and snap.close_time is not None:
        target["resolution_time"] = ensure_utc(snap.close_time).isoformat()
        filled.append(f"resolution time {iso(snap.close_time)} (market close)")
    cmp = {"greater": ">", "greater_or_equal": ">=", "less": "<", "less_or_equal": "<="}.get(snap.strike_type or "")
    strike = snap.floor_strike if cmp in (">", ">=") else snap.cap_strike
    if (
        target.get("kind", "threshold") == "threshold"
        and cmp is not None
        and strike is not None
        and "threshold" not in target
        and target.get("comparator") in (None, cmp)
    ):
        target["comparator"] = cmp
        target["threshold"] = strike
        filled.append(f"threshold {cmp} {strike:g} (strike)")
    if not filled:
        return []
    line = f"From {venue_name(snap.venue)} market data for {snap.market_id}: " + "; ".join(filled) + "."
    context = payload.setdefault("context", {})
    context["notes"] = _clip(((context.get("notes") or "") + " " + line).strip(), 2000)
    return [line]


# ----------------------------------------------------------------------------------------------
# request normalisation (form answers and shorthand) and draft-level issues
# ----------------------------------------------------------------------------------------------
def normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Expand chat shorthand that would otherwise be invalid. Valid requests pass through unchanged.

    * ``target.observable`` given as ``"source:series[:transform]"`` (or ``"none"``), from the form select;
    * ``sources.markets`` given as text (a link or ticker), from the form; adds ``prediction_markets``;
    * ``target.threshold`` given as text (``"45,000"``, ``"45k"``);
    * timestamps typed as ``YYYY-MM-DD HH:MM`` (UTC);
    * ``decision_deadline`` omitted: defaults to ``target.resolution_time`` (decide by the resolution at the latest).
    """
    out = dict(payload)
    target = out.get("target")
    if isinstance(target, dict):
        target = dict(target)
        obs = target.get("observable")
        if isinstance(obs, str):
            try:
                expanded = expand_observable(obs)
            except ValueError:
                expanded = None
            if expanded is None:
                target.pop("observable", None)
            else:
                target["observable"] = expanded
                known = KNOWN_SERIES.get((expanded["source"], expanded["series"]))
                if known is not None:
                    target.setdefault("unit", known[3])
                    if known[4] is not None:
                        target.setdefault("rounding_decimals", known[4])
                if target.get("resolution_source") in (None, "", "as stated in the question"):
                    target["resolution_source"] = RESOLUTION_SOURCES[expanded["source"]].format(
                        series=expanded["series"]
                    )
                sources = dict(out.get("sources") or {})
                fams = list(sources.get("families") or [])
                if fams:
                    sources["families"] = list(dict.fromkeys(fams + required_families(expanded, False)))
                    out["sources"] = sources
        thr = target.get("threshold")
        if isinstance(thr, str):
            found = numbers_in(thr)
            if len(found) == 1:
                target["threshold"] = found[0]
        if "resolution_time" in target:
            target["resolution_time"] = _coerce_if_needed(target["resolution_time"])
        out["target"] = target
    raw_sources = out.get("sources")
    if isinstance(raw_sources, dict) and isinstance(raw_sources.get("markets"), str):
        new_sources = dict(raw_sources)
        refs = market_refs_from_text(new_sources["markets"])
        new_sources["markets"] = refs
        if refs:
            new_sources["families"] = list(dict.fromkeys([*(new_sources.get("families") or []), "prediction_markets"]))
        out["sources"] = new_sources
    if "decision_deadline" in out:
        out["decision_deadline"] = _coerce_if_needed(out["decision_deadline"])
    if out.get("decision_deadline") in (None, "") and isinstance(target, dict) and target.get("resolution_time"):
        out["decision_deadline"] = target["resolution_time"]
    return out


def draft_issues(payload: Any) -> list[ValidationIssue]:
    """Cross-field gaps visible in an unvalidated draft, reported together with schema errors so that one form
    card can ask for everything at once (schema validation stops before the semantic checks run)."""
    if not isinstance(payload, dict) or not isinstance(payload.get("target"), dict):
        return []
    t = payload["target"]
    out: list[ValidationIssue] = []
    if t.get("kind", "threshold") == "threshold":
        has_cmp, has_thr = t.get("comparator") is not None, t.get("threshold") is not None
        if has_cmp and not has_thr:
            out.append(issue("target.threshold", "comparator and threshold must be given together"))
        elif has_thr and not has_cmp:
            out.append(issue("target.comparator", "comparator and threshold must be given together"))
        elif not has_cmp and not has_thr and "observable" in t:
            out.append(issue("target.threshold", "a threshold target needs a comparator and a threshold"))
            out.append(issue("target.comparator", "a threshold target needs a comparator and a threshold"))
    else:
        raw = payload.get("sources")
        sources: dict[str, Any] = raw if isinstance(raw, dict) else {}
        if not (sources.get("markets") or payload.get("prior") or payload.get("decision")):
            out.append(issue("target.kind", "a binary_event target needs at least one market or a prior"))
    return out


# ----------------------------------------------------------------------------------------------
# form fields
# ----------------------------------------------------------------------------------------------
OBSERVABLE_OPTIONS: list[tuple[str, str]] = [
    (f"{src}:{series}" + (f":{spec[1]}" if spec[1] != "level" else ""), spec[0])
    for (src, series), spec in KNOWN_SERIES.items()
] + [("none", "No price series (papers and markets only)")]


def form_fields() -> list[FormFieldSpec]:
    return [
        FormFieldSpec(
            name="threshold",
            path="target.threshold",
            label="Threshold (the number the target is compared with)",
            kind="number",
            placeholder="50000 for $50k, 0.2 for 0.2%",
            issue_fields=["target.threshold"],
            missing_keys=["threshold", "strike", "price level", "level", "target value"],
        ),
        FormFieldSpec(
            name="comparator",
            path="target.comparator",
            label="Resolves YES when the value is",
            kind="select",
            options=[(">", "above"), (">=", "at or above"), ("<", "below"), ("<=", "at or below")],
            issue_fields=["target.comparator"],
            missing_keys=["comparator", "direction", "above or below"],
        ),
        FormFieldSpec(
            name="resolution_time",
            path="target.resolution_time",
            label="Resolution date and time (UTC)",
            kind="text",
            placeholder="2027-01-31 21:00",
            issue_fields=["target.resolution_time"],
            missing_keys=["resolution", "date", "time of day", "when", "expiry"],
        ),
        FormFieldSpec(
            name="observable",
            path="target.observable",
            label="Price or data series",
            kind="select",
            options=OBSERVABLE_OPTIONS,
            issue_fields=["target.observable"],
            missing_keys=["series", "observable", "data source", "which price", "index"],
        ),
        FormFieldSpec(
            name="decision_deadline",
            path="decision_deadline",
            label="Decide by (UTC); leave empty to use the resolution time",
            kind="text",
            required=False,
            placeholder="2027-01-30 21:00",
            issue_fields=["decision_deadline"],
            missing_keys=["deadline", "decide by"],
        ),
        FormFieldSpec(
            name="decision_market",
            path="sources.markets",
            label="Market to compare against (Kalshi ticker or Kalshi/Polymarket link), optional",
            kind="text",
            required=False,
            placeholder="KXCPI-26DEC-T0.2",
            issue_fields=["sources.markets", "decision.market", "target.kind"],
            missing_keys=["market", "contract", "ticker", "kalshi", "polymarket"],
        ),
    ]


# ----------------------------------------------------------------------------------------------
# chat summary
# ----------------------------------------------------------------------------------------------
_CHECK_TEXT = {
    "interval_width": "the range is wider than the acceptable uncertainty",
    "decision_deadline": "the decision deadline has passed",
    "market_data": "the decision market could not be read",
    "same_event": "the market does not settle on the same event",
    "market_open": "the market is closed",
    "edge_after_costs": "no side clears the required edge after costs",
    "demonstrated_skill": "no model has beaten the base rate out of sample",
    "size_at_least_one": "sizing leaves less than one contract",
    "expected_utility": "no expected-utility gain at the conservative probability",
}
_FAMILY_TEXT = {
    "physical_constraints": "Weather/storage adjustment",
    "funding_liquidity": "Funding adjustment",
    "literature": "Research-evidence adjustment",
    "company_industry": "News-evidence adjustment",
}


def _market_label(resp: ThesisResponse) -> str | None:
    mc = resp.market_comparison
    return f"{venue_name(mc.market.venue)} {mc.market.market_id}" if mc else None


def _best_edge(resp: ThesisResponse) -> float | None:
    mc = resp.market_comparison
    if mc is None:
        return None
    edges = [e for e in (mc.edge_yes_conservative, mc.edge_no_conservative) if e is not None]
    return max(edges) if edges else None


def _skill_shown(resp: ThesisResponse) -> bool:
    return any(w.skill_significant for w in resp.walk_forward)


def _call_line(resp: ThesisResponse) -> str:
    d, mc = resp.decision, resp.market_comparison
    if d.action in ("buy_yes", "buy_no"):
        side = "YES" if d.action == "buy_yes" else "NO"
        edge = None
        if mc is not None:
            edge = mc.edge_yes_conservative if d.action == "buy_yes" else mc.edge_no_conservative
        return (
            f"BUY {side} {d.contracts} contract(s) of {d.market_id} at {num(d.limit_price, 2)} (paper), "
            f"max loss {money(d.max_loss)}, EV {money(d.expected_value)}; conservative edge {_cents(edge, sign=True)} "
            "after costs."
        )
    if d.checks:
        failed = [c.name for c in d.checks if not c.passed]
        parts = []
        for name in failed[:2]:
            text = _CHECK_TEXT.get(name, name.replace("_", " "))
            if name == "edge_after_costs" and _best_edge(resp) is not None:
                text += f" (best {_cents(_best_edge(resp), sign=True)})"
            parts.append(text)
        return "no position: " + ("; ".join(parts) or "no side qualifies") + "."
    if mc is None:
        return "none: there is no market to price a position against."
    if not mc.market.same_event:
        return f"none: {_market_label(resp)} settles on a different event, so it is context only."
    ey, en = mc.edge_yes_conservative, mc.edge_no_conservative
    if (ey is None or ey <= 0) and (en is None or en <= 0):
        return (
            f"no side clears costs at the conservative bounds (YES {_cents(ey, sign=True)}, "
            f"NO {_cents(en, sign=True)}); no capital was given, so nothing is sized."
        )
    side, edge = ("YES", ey) if (ey or -1) >= (en or -1) else ("NO", en)
    skill = (
        "a model has beaten the base rate out of sample"
        if _skill_shown(resp)
        else "but no model has beaten the base rate out of sample, so ThesisLab would not trade it"
    )
    return f"{side} edge {_cents(edge, sign=True)} after costs at the conservative bound, {skill}."


def _evidence_label(resp: ThesisResponse, ev_id: str) -> str | None:
    e = next((x for x in resp.evidence if x.evidence_id == ev_id), None)
    if e is None:
        return None
    src = e.citation.venue or e.citation.title
    return f"{e.evidence_id} · {_clip(src, 50)} (grade {e.grade}): {_clip(e.claim, 110)}"


def _evidence_for(resp: ThesisResponse) -> str | None:
    p = resp.probability
    lean_yes = p is None or p.median >= 0.5
    want = "supports" if lean_yes else "opposes"
    pool = [e for e in resp.evidence if e.passage_verified and e.direction == want and e.grade != "D"]
    if not pool:
        return None
    best = max(pool, key=lambda e: abs(e.log_likelihood_ratio))
    return _evidence_label(resp, best.evidence_id)


def _evidence_against(resp: ThesisResponse) -> str | None:
    for item in resp.strongest_opposing_evidence:
        label = _evidence_label(resp, item)
        if label:
            return label
        fam = next((f for f in resp.signal_families if f.family == item), None)
        if fam is not None:
            value = (
                f"log LR {num(fam.log_likelihood_ratio, 3, sign=True)}"
                if fam.log_likelihood_ratio is not None
                else (f"{pct(fam.probability.median, 1)} median" if fam.probability else fam.status)
            )
            return f"{fam.family} ({value}): {_clip(fam.rationale or fam.reason or '', 110)}"
    return None


def _source_credits(resp: ThesisResponse) -> list[str]:
    credits: list[str] = []
    glasser = [e for e in resp.evidence if e.citation.source_id.startswith("glasser:") and e.passage_verified]
    if glasser:
        fam = next((f for f in resp.signal_families if f.family == "company_industry"), None)
        effect = (
            f", news log LR {num(fam.log_likelihood_ratio, 3, sign=True)}"
            if fam is not None and fam.log_likelihood_ratio
            else ""
        )
        credits.append(f"Glasser: {len(glasser)} verified passage(s) via serper/news{effect}")
    used_inputs = {i.provenance.source for f in resp.signal_families if f.status == "used" for i in f.inputs}
    if "riverbit" in used_inputs:
        credits.append("Riverbit: testnet perpetual funding history (funding family)")
    if "1024ex" in used_inputs or (resp.market_comparison and resp.market_comparison.market.venue == "1024ex"):
        credits.append("1024EX: perpetual funding / event-market data")
    return credits


def _caveats(resp: ThesisResponse) -> list[str]:
    out: list[str] = []
    t, mc = resp.target, resp.market_comparison
    rules = f"{t.resolution_source} {mc.market.settlement_text if mc else ''}"
    if t.observable is not None and t.observable.source == "binance" and re.search(r"BRTI|CF Benchmarks", rules):
        out.append(
            f"Binance {t.observable.series} hourly closes stand in for CF Benchmarks BRTI; the basis is not modelled."
        )
    elif "proxy" in t.resolution_source.lower():
        out.append(f"Proxy: {_clip(t.resolution_source, 180)}")
    if mc is not None and not mc.market.same_event:
        out.append(
            f"{_market_label(resp)} is not the same event ({_clip(mc.market.same_event_reason, 120)}): context only."
        )
    p = resp.probability
    if p is not None:
        for row in resp.sensitivity:
            m = re.fullmatch(r"log_lr\[(\w+)\]", row.parameter)
            if not m or row.change != "×0" or m.group(1) not in ("physical_constraints", "funding_liquidity"):
                continue
            if abs(row.median - p.median) >= 0.01:
                out.append(
                    f"{_FAMILY_TEXT[m.group(1)]} uses declared, judgmental coefficients (no walk-forward); without it "
                    f"the median would be {pct(row.median, 1)} instead of {pct(p.median, 1)}."
                )
    missing = {s.source for s in resp.sources if s.status is DataStatus.UNAVAILABLE}
    if any(s.source in SCHOLARLY_SOURCES and s.status is not DataStatus.UNAVAILABLE for s in resp.sources):
        missing -= SCHOLARLY_SOURCES  # OpenAlex and Semantic Scholar replace each other
    unavailable = sorted(missing)
    if unavailable:
        out.append("Unavailable sources (reported, not replaced): " + ", ".join(unavailable[:5]) + ".")
    if resp.narrative.grounding == "withheld":
        out.append("The model-written narrative was withheld because its numbers did not match computed facts.")
    return out[:4]


def _verification(resp: ThesisResponse) -> str:
    parts: list[str] = []
    ev = resp.evidence
    if ev:
        ok = sum(1 for e in ev if e.passage_verified)
        part = f"{ok} of {len(ev)} evidence passages verified verbatim"
        if ok < len(ev):
            part += f" ({len(ev) - ok} unverified, no weight)"
        parts.append(part)
    n = resp.narrative
    if n.grounding == "verified":
        parts.append("narrative numbers checked against computed facts")
    elif n.grounding == "withheld":
        parts.append(f"narrative withheld ({len(n.ungrounded_numbers)} unmatched number(s))")
    if resp.target.filled_by_model:
        parts.append("model-proposed target fields kept only with a verbatim rule quote")
    calls = resp.metadata.inference.calls
    if calls and all(c.source.value == "unavailable" for c in calls):
        parts.append("model unavailable: deterministic dossier")
    parts.append("probabilities, prices and sizes computed in code")
    return _clip(" · ".join(parts), 240)


def chat_summary(resp: ThesisResponse, *, watchable: bool) -> ChatSummary:
    p, mc, d = resp.probability, resp.market_comparison, resp.decision
    if p is None:
        hint = next((x.message for x in resp.notices if x.level != "info"), None) or (
            resp.limitations[0] if resp.limitations else "no estimator family could run on the allowed sources"
        )
        headline = (
            "Insufficient evidence: ThesisLab could not form a probability, so there is no range and no paper call.\n"
            + _clip(hint, 300)
        )
    else:
        level = round(p.level * 100)
        rng = f"{pct(p.lower, 1)}–{pct(p.upper, 1)}"
        if mc is not None and not mc.market.same_event:
            first = (
                f"P(YES) {rng} ({level}% range, median {pct(p.median, 1)}); {_market_label(resp)} settles on a "
                "different event, so it is shown as context only."
            )
        elif mc is not None:
            first = (
                f"P(YES) {rng} ({level}% range) vs {_market_label(resp)} mid {pct(mc.market.mid, 1)}; "
                f"all-in YES {_cents(mc.cost_yes)}, NO {_cents(mc.cost_no)} after fees and slippage."
            )
        else:
            first = f"P(YES) {rng} ({level}% range, median {pct(p.median, 1)}); no market to compare against."
        headline = first + "\nPaper call: " + _call_line(resp)

    rows: list[SummaryRow] = []

    def row(label: str, value: str | None) -> None:
        if value:
            rows.append(SummaryRow(label=label[:60], value=_clip(value, 200)))

    if p is not None:
        row(
            "Probability range",
            f"{pct(p.lower, 1)} – {pct(p.upper, 1)} (median {pct(p.median, 1)}, {round(p.level * 100)}% interval, "
            f"width {pct(p.width, 1)})",
        )
        news = [e for e in resp.evidence if e.family == "company_industry" and e.log_likelihood_ratio]
        without = next((a for a in resp.ablation if a.removed_family == "company_industry"), None)
        # A family ablation isolates Glasser only when every directional claim came from it.
        if without and news and all(e.passage_verified and e.citation.source_id.startswith("glasser:") for e in news):
            call = "changed" if without.decision_changed else "unchanged"
            row(
                "Glasser news impact",
                f"Median with news {pct(p.median, 2)} · without {pct(without.median, 2)} · "
                f"paper call {call} (without news: {without.decision.replace('_', ' ')})",
            )
    for item in resp.market_context:
        if item.name in (
            "eps diluted quarter",
            "revenue quarter",
            "Deribit risk-neutral reference",
            "Deribit strike IV",
        ):
            if item.unit == "USD" and item.value is not None and abs(item.value) >= 1_000_000_000:
                val_str = f"${item.value / 1e9:,.2f}B {item.unit}"
            elif item.unit == "USD" and item.value is not None and abs(item.value) >= 1_000_000:
                val_str = f"${item.value / 1e6:,.2f}M {item.unit}"
            else:
                val_str = f"{_val(item.value)} {item.unit}"
            row(item.name, f"{val_str} · context only · {item.provenance.note or ''}")
    if mc is not None:
        q = mc.market
        row(
            "Market",
            f"{_market_label(resp)}: bid {num(q.yes_bid, 2)} / ask {num(q.yes_ask, 2)}, mid {pct(q.mid, 1)}"
            + (" · same event" if q.same_event else f" · different event: {q.same_event_reason}"),
        )
        row(
            "Market after fees",
            f"buy YES {_cents(mc.cost_yes)} · buy NO {_cents(mc.cost_no)} (fees {_cents(mc.fee_per_contract_yes)} / "
            f"{_cents(mc.fee_per_contract_no)}, slippage {_cents(mc.slippage)})",
        )
        required = next(
            (
                m.group(1)
                for c in d.checks
                if c.name == "edge_after_costs"
                for m in [re.search(r"vs required ([0-9.]+)", c.detail)]
                if m
            ),
            None,
        )
        row(
            "Edge after costs",
            f"YES {_cents(mc.edge_yes_conservative, sign=True)} · NO {_cents(mc.edge_no_conservative, sign=True)} at "
            "the conservative bounds" + (f" (required {_cents(float(required))})" if required else ""),
        )
    if d.action != "no_position":
        row(
            "Paper decision",
            f"BUY {'YES' if d.action == 'buy_yes' else 'NO'} {d.contracts} @ {num(d.limit_price, 2)} · cost "
            f"{money(d.cost)} · max loss {money(d.max_loss)} · EV {money(d.expected_value)} (paper only)",
        )
    elif d.checks:
        failed = [c.name for c in d.checks if not c.passed]
        row("Paper decision", "No position · failed checks: " + ", ".join(failed))
    elif p is not None:
        row("Paper decision", "Not sized (no capital given): use PositionForge to size it")
    if resp.walk_forward:
        w = resp.walk_forward[0]
        row(
            "Walk-forward",
            f"{w.family}: Brier {num(w.brier, 4)} vs base rate {num(w.baseline_brier, 4)}, skill "
            f"{pct(w.brier_skill, 1, sign=True)} over {w.n_cases} cases "
            f"({'significant' if w.skill_significant else 'not significant'})",
        )
    if p is not None:
        lean = "YES" if p.median >= 0.5 else "NO"
        row(f"Evidence for {lean} (the lean)", _evidence_for(resp))
        row(f"Strongest against {lean}", _evidence_against(resp))
    if resp.invalidation_conditions:
        c = resp.invalidation_conditions[0]
        row(
            "First invalidation",
            f"{c.metric} {c.comparator} {_val(c.threshold)}"
            + (f" (now {_val(c.current_value)})" if c.current_value is not None else "")
            + f": {c.description}",
        )
    if resp.forecast_record is not None:
        row("Forecast record", f"{resp.forecast_record.forecast_id}: scored later with Brier and log loss")

    steps: list[NextStep] = []
    handoff = positionforge_handoff(resp)
    if handoff is not None:
        steps.append(
            NextStep(
                label="Size it with PositionForge",
                action="handoff",
                target="positionforge",
                payload=handoff,
                primary=True,
            )
        )
    if watchable:
        steps.append(NextStep(label="Watch triggers", action="watch"))
    steps.append(NextStep(label="Full report", action="full_report"))

    return ChatSummary(
        headline=headline[:600],
        rows=rows[:12],
        references=_references(resp),
        verification=_verification(resp),
        caveats=_caveats(resp),
        credits=_source_credits(resp),
        next_steps=steps[:4],
        status=resp.status.value,
    )


def _references(resp: ThesisResponse) -> list[str]:
    """Traceable sources & verified citations for the dossier."""
    refs: list[str] = []
    seen_inputs: set[tuple[str, str]] = set()
    for fam in resp.signal_families:
        if fam.status != "used":
            continue
        for inp in fam.inputs[:3]:
            src = inp.provenance.source
            endpoint = inp.provenance.endpoint or inp.provenance.document or src
            key = (src, str(endpoint))
            if key in seen_inputs:
                continue
            seen_inputs.add(key)
            ts = iso(inp.provenance.source_timestamp or inp.provenance.retrieved_at) or "n/a"
            refs.append(_clip(f"{src} ({inp.name}, {inp.provenance.data_status.value}): {ts} — {endpoint}", 220))
    if resp.market_comparison is not None:
        p = resp.market_comparison.market.provenance
        ts = iso(p.source_timestamp or p.retrieved_at) or "n/a"
        refs.append(_clip(f"{_market_label(resp)} ({p.data_status.value}): {ts} — {p.endpoint or p.source}", 220))
    seen_docs: set[str] = set()
    for e in resp.evidence:
        if e.citation.source_id in seen_docs or not e.passage_verified:
            continue
        seen_docs.add(e.citation.source_id)
        where = e.citation.doi or e.citation.arxiv_id or e.citation.url or e.citation.source_id
        yr = f", {e.citation.year}" if e.citation.year else ""
        refs.append(_clip(f"[{e.evidence_id}] {e.citation.title} ({e.citation.venue or 'source'}{yr}) — {where}", 220))
    return refs[:30]


# ----------------------------------------------------------------------------------------------
# hand-off to PositionForge
# ----------------------------------------------------------------------------------------------
def _lean(resp: ThesisResponse) -> Literal["yes", "no"] | None:
    d, mc = resp.decision, resp.market_comparison
    if d.action == "buy_yes":
        return "yes"
    if d.action == "buy_no":
        return "no"
    if mc is None:
        return None
    ey, en = mc.edge_yes_conservative, mc.edge_no_conservative
    if ey is None and en is None:
        return None
    if en is None or (ey is not None and ey >= en):
        return "yes"
    return "no"


def positionforge_handoff(resp: ThesisResponse) -> dict[str, Any] | None:
    """A PositionForge request for the decision market with ThesisLab's conservative bound as the view.

    Capital and limits are deliberately left out: PositionForge asks the user for them with a form card.
    The view is the bound that minimises the edge on the side ThesisLab leans to (lower bound for YES, upper bound
    for NO), and the instrument is restricted to that side, which is the same conservative-edge rule ThesisLab's
    own paper decision uses. Only offered when the market settles on the same event as the forecast.
    """
    p, mc, rec = resp.probability, resp.market_comparison, resp.forecast_record
    if p is None or mc is None or rec is None or not mc.market.same_event:
        return None
    venue = POSITIONFORGE_VENUES.get(mc.market.venue)
    lean = _lean(resp)
    if venue is None or lean is None:
        return None
    view = p.lower if lean == "yes" else p.upper
    if not 0.0 < view < 1.0:
        return None
    iid = re.sub(r"[^a-z0-9_\-]+", "_", mc.market.market_id.lower()).strip("_-")[:40] or "decision_market"
    level = round(p.level * 100)
    return {
        "schema_version": "positionforge.v1",
        "portfolio_name": _clip(
            f"ThesisLab {rec.forecast_id}: {venue_name(mc.market.venue)} {mc.market.market_id}", 120
        ),
        "currency": "USD",
        "instruments": [
            {"id": iid, "venue": venue, "symbol": mc.market.market_id, "kind": "binary", "allowed_sides": [lean]}
        ],
        "probability_views": [
            {
                "instrument_id": iid,
                "probability": view,
                "source": f"ThesisLab forecast {rec.forecast_id}",
                "as_of": rec.issued_at.isoformat(),
                "note": _clip(
                    f"Conservative {'lower' if lean == 'yes' else 'upper'} bound of ThesisLab's {level}% range "
                    f"{pct(p.lower, 1)}–{pct(p.upper, 1)} (median {pct(p.median, 1)}).",
                    500,
                ),
            }
        ],
        "horizon": {"horizon_end": resp.target.resolution_time.isoformat()},
        "execution": {"mode": "paper"},
    }


# ----------------------------------------------------------------------------------------------
# watches
# ----------------------------------------------------------------------------------------------
def recheck_request(request: dict[str, Any]) -> dict[str, Any]:
    """The same request for a cheap re-check (the chat layer runs it with inference off).

    * ``as_of`` is dropped so the re-check observes current data (a pinned clock would replay the same values).
    * Document and news families are dropped: with inference off no claim can be extracted from a document, so
      they contribute nothing to the numbers and only add slow fetches (arXiv asks for 3 s between calls); paid
      Glasser news is never re-run by a watch. Everything a watch condition reads (spot, quotes, weather, storage)
      is unaffected.
    """
    out = {k: v for k, v in request.items() if k != "as_of"}
    sources = dict(out.get("sources") or {})
    fams = [f for f in sources.get("families") or ALL_SOURCE_FAMILIES if f not in DOCUMENT_FAMILIES]
    if fams:
        sources["families"] = fams
        sources.pop("glasser_queries", None)
        out["sources"] = sources
    return out


def request_from_response(resp: ThesisResponse) -> dict[str, Any]:
    """Rebuild a valid request from a dossier (used only when the original request is not on record)."""
    t, mc = resp.target, resp.market_comparison
    target: dict[str, Any] = {
        "kind": t.kind,
        "description": t.description,
        "resolution_time": t.resolution_time.isoformat(),
        "resolution_source": t.resolution_source,
    }
    if t.observable is not None:
        target["observable"] = t.observable.model_dump(mode="json")
    if t.comparator is not None and t.threshold is not None:
        target["comparator"], target["threshold"] = t.comparator, t.threshold
        if t.effective_threshold is not None and abs(t.effective_threshold - t.threshold) > 1e-12:
            target["rounding_decimals"] = round(-math.log10(2 * abs(t.effective_threshold - t.threshold)))
    if t.unit:
        target["unit"] = t.unit
    used = {f.family for f in resp.signal_families if f.status == "used"}
    fams: list[str] = []
    if t.observable is not None:
        fams.append("exchange" if t.observable.source in ("binance", "hyperliquid", "yahoo") else "official_data")
    if "historical_analogues" in used:
        fams.append("historical_analogues")
    if "physical_constraints" in used:
        fams.append("physical")
    sources: dict[str, Any] = {}
    if mc is not None:
        fams.append("prediction_markets")
        sources["markets"] = [{"venue": mc.market.venue, "market_id": mc.market.market_id}]
    sources["families"] = fams or ["prediction_markets"]
    deadline = next(
        (
            m.group(1)
            for c in resp.decision.checks
            if c.name == "decision_deadline"
            for m in [re.search(r"vs deadline (\S+)", c.detail)]
            if m
        ),
        target["resolution_time"],
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "question": resp.question,
        "target": target,
        "decision_deadline": deadline,
        "sources": sources,
    }


def _first_number(pattern: str, text: str) -> float | None:
    m = re.search(pattern, text)
    return float(m.group(1)) if m else None


def watch_spec(resp: ThesisResponse, request: dict[str, Any] | None) -> WatchSpec | None:
    """Machine-checkable conditions from the dossier. Fires when ``current <comparator> threshold`` becomes true.

    Invalidation conditions already state the alert condition (metric, comparator, threshold, current value), so
    they map one to one. The quote-move trigger (|Δ mid| ≥ step) becomes two conditions around the mid at issue,
    and the decision-deadline trigger counts down hours to the deadline. Ids are built from the metric and the
    comparator, not from list positions, so a re-check of the same request matches them even if another condition
    appears or disappears.
    """
    conditions: list[WatchCondition] = []
    seen: set[str] = set()

    def add(cond: WatchCondition) -> None:
        if cond.id not in seen:
            seen.add(cond.id)
            conditions.append(cond)

    for c in resp.invalidation_conditions:
        if c.current_value is None:
            continue  # nothing observable to re-check (e.g. a trend with no current value)
        add(
            WatchCondition(
                id=f"inv:{_slug(c.metric)}:{_CMP_NAMES[c.comparator]}",
                description=_clip(c.description, 240),
                metric=c.metric,
                comparator=c.comparator,
                threshold=c.threshold,
                current=c.current_value,
                unit="probability" if c.metric.endswith(("yes_ask", "yes_bid")) else None,
            )
        )
    mc = resp.market_comparison
    for trig in resp.monitoring_triggers:
        if trig.metric == "yes mid" and mc is not None and mc.market.mid is not None:
            step = _first_number(r"≥\s*([0-9.]+)", trig.condition)
            if step is None:
                continue
            mid = mc.market.mid
            key = _slug(f"{mc.market.venue} {mc.market.market_id}")
            add(
                WatchCondition(
                    id=f"trig:{key}:mid:up",
                    description=_clip(f"{_market_label(resp)} mid rises {step:g} or more from {mid:g}: re-run.", 240),
                    metric=f"{mc.market.venue} {mc.market.market_id} yes mid",
                    comparator=">=",
                    threshold=round(mid + step, 4),
                    current=mid,
                    unit="probability",
                )
            )
            if mid - step > 0:
                add(
                    WatchCondition(
                        id=f"trig:{key}:mid:down",
                        description=_clip(
                            f"{_market_label(resp)} mid falls {step:g} or more from {mid:g}: re-run.", 240
                        ),
                        metric=f"{mc.market.venue} {mc.market.market_id} yes mid",
                        comparator="<=",
                        threshold=round(mid - step, 4),
                        current=mid,
                        unit="probability",
                    )
                )
        elif trig.metric == "hours to decision deadline" and request is not None:
            limit = _first_number(r"≤\s*([0-9.]+)", trig.condition)
            deadline = parse_timestamp(request.get("decision_deadline"))
            if limit is None or deadline is None:
                continue
            hours = (deadline - resp.metadata.as_of).total_seconds() / 3600
            if hours > limit:
                add(
                    WatchCondition(
                        id="trig:decision-deadline:hours",
                        description=f"{limit:g} hours or less to the decision deadline: final re-run.",
                        metric="hours to decision deadline",
                        comparator="<=",
                        threshold=limit,
                        current=round(hours, 2),
                        unit="hours",
                    )
                )
    if not conditions:
        return None
    base = request if request is not None else request_from_response(resp)
    subject = _market_label(resp) or resp.target.description
    return WatchSpec(
        conditions=conditions[:10],
        recheck_request=recheck_request(base),
        period_seconds=300,
        label=_clip(f"ThesisLab: {subject}", 120),
    )


# ----------------------------------------------------------------------------------------------
# consultations: ThesisLab -> MarketGrid
# ----------------------------------------------------------------------------------------------
_CRYPTO_ASSETS = {"BTCUSDT": "BTC", "ETHUSDT": "ETH"}


def decision_market(request: ThesisRequest) -> tuple[str, str] | None:
    if request.decision is not None:
        return request.decision.market.venue, request.decision.market.market_id
    if request.sources.markets:
        m = request.sources.markets[0]
        return m.venue, m.market_id
    return None


def marketgrid_consult(request: ThesisRequest) -> ConsultRequest | None:
    """Ask MarketGrid for a cross-venue consensus and settlement comparison of the decision market."""
    found = decision_market(request)
    if found is None:
        return None
    venue, market_id = found
    obs = request.target.observable
    asset = _CRYPTO_ASSETS.get(obs.series.upper()) if obs is not None and obs.source == "binance" else None
    if obs and obs.source == "hyperliquid" and obs.series.upper() in ("ETH", "BTC", "HYPE", "SOL"):
        asset = obs.series.upper()
    if obs and obs.source == "yahoo" and obs.series.upper() in yahoo.US_SYMBOLS:
        asset = obs.series.upper()
    if asset is None and (request.context.asset or "").upper() in ("BTC", "ETH"):
        asset = (request.context.asset or "").upper()
    instruments: list[dict[str, Any]] = [{"venue": venue, "symbol": market_id, "kind": "event_contract"}]
    if asset in ("BTC", "ETH"):
        # name the other event venue too, so MarketGrid's discovery looks for the same bet there
        for other in ("kalshi", "polymarket"):
            if other != venue:
                instruments.append({"venue": other, "asset": asset, "kind": "event_contract"})
    t = request.target
    strike = f" {t.comparator} {t.threshold:g}" if t.comparator and t.threshold is not None else ""
    question = _clip(
        f"Cross-venue consensus and settlement comparison for {venue_name(venue)} {market_id}"
        f"{f' ({asset}{strike} at {iso(t.resolution_time)})' if asset else ''}: is the same bet priced elsewhere, "
        "and do settlement source, time and averaging match?",
        600,
    )
    payload: dict[str, Any] = {
        "schema_version": "marketgrid.v1",
        "question": question,
        "instruments": instruments,
        "fields": ["price", "odds", "settlement_rules", "order_book", "liquidity"],
        "decision_deadline": request.decision_deadline.isoformat(),
        "comparison": "cross_venue",
        "detail": "summary",
        "max_event_contracts_per_venue": 2,
    }
    if asset is not None:
        payload["assets"] = [asset]
        if obs and obs.source in ("yahoo", "hyperliquid"):
            instruments.append({"venue": obs.source, "symbol": asset})
            payload["fields"].extend(["history"] if obs.source == "yahoo" else ["funding"])
    return ConsultRequest(
        id=_clip(f"marketgrid:{venue}:{market_id}", 120),
        target="marketgrid",
        purpose=_clip(f"cross-venue consensus and settlement comparison for {venue_name(venue)} {market_id}", 200),
        payload=payload,
        timeout_seconds=150,
    )


def _derived_value(derived: dict[str, Any], key: str) -> float | None:
    value = (derived.get(key) or {}).get("value")
    return float(value) if isinstance(value, int | float) else None


def summarize_marketgrid(payload: dict[str, Any], venue: str, market_id: str) -> list[str]:
    """User-facing lines from a MarketGrid response about the decision market (read defensively: plain JSON)."""
    instruments = [i for i in payload.get("instruments") or [] if isinstance(i, dict)]
    derived: dict[str, Any] = {str(d.get("id")): d for d in payload.get("derived") or [] if isinstance(d, dict)}
    ours = next(
        (
            i
            for i in instruments
            if i.get("venue") == venue and str(i.get("venue_symbol", "")).upper() == market_id.upper()
        ),
        None,
    )
    our_id = str(ours.get("id")) if ours else f"event:{venue}:{market_id}"
    by_id = {str(i.get("id")): i for i in instruments}
    lines: list[str] = []
    mid = _derived_value(derived, f"implied_prob_mid:{our_id}")
    buy = _derived_value(derived, f"breakeven_buy_yes:{our_id}")
    sell = _derived_value(derived, f"breakeven_sell_yes:{our_id}")
    if mid is not None:
        line = f"{venue_name(venue)} {market_id} mid {pct(mid, 1)}"
        if buy is not None and sell is not None:
            line += f"; after fees YES breaks even at {pct(buy, 1)} to buy and {pct(sell, 1)} to sell"
        lines.append(line)
    comps = [
        c
        for c in payload.get("settlement_comparisons") or []
        if isinstance(c, dict) and our_id in (c.get("contract_ids") or [])
    ]
    for comp in comps[:2]:
        other_id = next((x for x in comp.get("contract_ids") or [] if x != our_id), None)
        other = by_id.get(str(other_id), {})
        other_venue = str(other.get("venue") or (str(other_id).split(":")[1] if ":" in str(other_id) else ""))
        other_mid = _derived_value(derived, f"implied_prob_mid:{other_id}")
        name = f"{venue_name(other_venue)} {other.get('venue_symbol') or other_id}"
        if comp.get("verdict") == "equivalent" and mid is not None and other_mid is not None:
            lines.append(
                f"{venue_name(venue)} and {venue_name(other_venue)} price the same bet within "
                f"{abs(mid - other_mid) * 100:.1f}¢ ({name} mid {pct(other_mid, 1)})"
            )
        else:
            diffs = "; ".join(str(x) for x in (comp.get("differences") or [])[:2]) or "terms differ"
            kind = (
                "related but not the same bet"
                if comp.get("verdict") == "related_with_differences"
                else "not comparable"
            )
            other_px = f" (mid {pct(other_mid, 1)})" if other_mid is not None else ""
            lines.append(f"{name}{other_px} is {kind}: {diffs}")
    if not comps:
        terms = next(
            (s for s in payload.get("settlement") or [] if isinstance(s, dict) and s.get("instrument_id") == our_id),
            None,
        )
        if terms is not None and terms.get("settlement_source"):
            when = f" at {terms['settlement_time']}" if terms.get("settlement_time") else ""
            avg = (
                f", {terms['averaging_window_seconds']} s average"
                if isinstance(terms.get("averaging_window_seconds"), int) and terms["averaging_window_seconds"]
                else ""
            )
            lines.append(
                f"No comparable contract found on another venue; {market_id} settles on "
                f"{terms['settlement_source']}{when}{avg}"
            )
        elif mid is not None:
            lines.append("No comparable contract found on another venue")
    flags = [
        f
        for f in payload.get("flags") or []
        if isinstance(f, dict)
        and our_id in (f.get("subject_ids") or [])
        and f.get("severity") in ("warning", "critical")
    ]
    if flags:
        lines.append(f"Feed flag on {market_id}: {_clip(str(flags[0].get('message', '')), 160)}")
    ref = next(
        (
            c
            for c in payload.get("comparisons") or []
            if isinstance(c, dict) and isinstance(c.get("dispersion_bps"), int | float) and c.get("consensus")
        ),
        None,
    )
    if ref is not None:
        agree = sum(1 for e in ref.get("entries") or [] if isinstance(e, dict) and e.get("status") == "agrees")
        lines.append(
            f"{ref.get('asset')} reference feeds: consensus {float(ref['consensus']):,.2f}, dispersion "
            f"{float(ref['dispersion_bps']):.1f} bps ({agree} feeds agree)"
        )
    return lines[:4]


def apply_marketgrid(
    request: ThesisRequest, results: list[ConsultResult], request_hash: str
) -> tuple[ThesisRequest, list[str]]:
    """Fold MarketGrid's answer into ``context.notes`` (shown in the dossier); the arithmetic is untouched.

    ``rng_seed`` is pinned to the seed the original request would have used, so the Monte Carlo draws are the same
    with or without the consultation (the request hash changes when the note is added).
    """
    found = decision_market(request)
    result = next((r for r in results if r.target == "marketgrid"), None)
    if found is None:
        return request, []
    if result is None or not result.ok or not result.payload:
        why = (result.error or result.status) if result is not None else "no answer"
        return request, [
            f"MarketGrid did not answer ({_clip(why, 80)}); ThesisLab went ahead without the cross-venue check."
        ]
    lines = summarize_marketgrid(result.payload, *found)
    if not lines:
        return request, ["MarketGrid answered but had nothing on this market; ThesisLab went ahead without it."]
    rid = (result.payload.get("metadata") or {}).get("request_id") if isinstance(result.payload, dict) else None
    note = f"MarketGrid consultation{f' ({rid})' if rid else ''}: " + " | ".join(lines)
    notes = ((request.context.notes or "") + "\n" + note).strip()
    context = request.context.model_copy(update={"notes": _clip(notes, 2000)})
    update: dict[str, Any] = {"context": context}
    if request.rng_seed is None:
        update["rng_seed"] = int(request_hash[:8], 16)
    return request.model_copy(update=update), [f"MarketGrid: {line}" for line in lines]


# ----------------------------------------------------------------------------------------------
# timing and chat defaults
# ----------------------------------------------------------------------------------------------
# Live timings measured on 2026-12-18 (audit logs and inference.jsonl): framing ≈ 18 s, one extraction round
# (two documents in parallel) ≈ 12 s, narrative ≈ 16 s plus a corrected draft about half the time; live BTC
# dossiers with 4 documents took 88–96 s end to end. Data fetches run in parallel; arXiv asks for 3 s between calls.
FRAME_S, EXTRACT_ROUND_S, NARRATIVE_S = 18.0, 12.0, 24.0


def estimate_seconds(request: ThesisRequest, settings: Settings, *, chat: bool = False) -> int:
    fams = set(request.sources.families)
    data_live = settings.data_mode.value in ("live", "auto")
    model_live = settings.inference_mode.value in ("live", "auto")
    seconds = 2.0
    if data_live:
        seconds += 6.0  # observable history, markets and funding in parallel
        if "papers" in fams:
            seconds += 4.0 + 2.0 * request.options.max_documents
        if "central_bank_research" in fams:
            seconds += 4.0
        if "physical" in fams:
            seconds += 3.0 + 1.5 * len(request.sources.noaa_points)
        seconds += 12.0 * len(request.sources.glasser_queries)
    if model_live:
        docs = request.options.max_documents if fams & DOCUMENT_FAMILIES else 0
        seconds += FRAME_S + EXTRACT_ROUND_S * math.ceil(docs / 2) + (0.0 if chat else NARRATIVE_S)
    return max(2, round(seconds * 1.1))


CHAT_MAX_DOCUMENTS = 4


def chat_defaults(request: ThesisRequest) -> ThesisRequest:
    """Lighter defaults for chat that do not change the paper call. Values the user set explicitly are kept.

    * ``options.max_documents`` 6 → 4 (only when not set by the user). Extraction runs two documents at a time,
      so documents 5–6 add a third sequential model round (≈ 12 s). Documents are ranked by relevance; literature
      and news log-LRs are capped at ±0.5 in total and discounted 0.5^rank, they never enter the
      demonstrated-skill check that gates every trade, and removing the whole literature family changed the
      decision in none of the recorded dossiers (ablation tables).
    * Not trimmed, because they cost no wall-clock time or can change the call: ``n_simulations`` and
      ``walk_forward_cases`` (milliseconds of compute; the skill test depends on the case count), the interval
      level and acceptable uncertainty (decision checks), source families and markets, and Glasser queries (which
      the adapter's spend policy already caps).
    """
    explicit = "options" in request.model_fields_set and "max_documents" in request.options.model_fields_set
    if explicit or request.options.max_documents <= CHAT_MAX_DOCUMENTS:
        return request
    options = request.options.model_copy(update={"max_documents": CHAT_MAX_DOCUMENTS})
    return request.model_copy(update={"options": options})
