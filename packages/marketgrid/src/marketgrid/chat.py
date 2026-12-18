"""MarketGrid in a conversation (Agent Chat Protocol / ASI:One).

The shared chat layer (``snowbank_core.chat``) calls these through :class:`marketgrid.service.MarketGridService`:

* :func:`draft_from_text`: chat text → unvalidated request. Kalshi/Polymarket links and tickers become
  instruments, ``agent1q…`` addresses become an Agentverse agent check, and "normalize this contract: <link>"
  becomes a settlement-rules-only request (the Finch "Market Contract Normalizer" capability).
* :func:`chat_summary`: what to say about a response. Every number is read from the response; this module only
  rounds, converts fractions to percent and takes min/max of reported values.
* :func:`watch_spec`: re-checkable conditions taken from the response (invalidation conditions, comparison
  groups, settlement rule hashes) and a cheap re-check request.
* :func:`estimate_seconds`: a live-duration model calibrated on recorded live runs.
* :func:`thesislab_handoff`: a valid ``thesislab.v1`` request built from a snapshot. ThesisLab is never imported.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from snowbank_core.chat.types import (
    ChatSummary,
    FormFieldSpec,
    NextStep,
    SummaryRow,
    WatchCondition,
    WatchSpec,
)
from snowbank_core.inference import find_numbers
from snowbank_core.market_links import MarketLink, find_market_links
from snowbank_core.schemas import DataStatus
from snowbank_core.timeutil import iso

from marketgrid.freshness import equity_session_open
from marketgrid.pipeline import FIELD_DEPENDENCIES, KEYWORD_FIELDS, mask_names
from marketgrid.registry import ASSETS, assets_in_text, canonical_asset, parse_explicit_symbol, venues_in_text
from marketgrid.schemas import (
    DEFAULT_FIELDS,
    Anomaly,
    ComparisonEntry,
    ComparisonGroup,
    InstrumentKind,
    InvalidationCondition,
    MarketField,
    MarketGridRequest,
    MarketGridResponse,
    Network,
    ResolvedInstrument,
    SettlementTerms,
    Venue,
)

F = MarketField

STARTER_PROMPTS: tuple[str, ...] = (
    "BTC cross-venue snapshot: Riverbit testnet perp vs Binance spot and OKX, plus the nearest Kalshi contract. "
    "Do the venues agree, and which feeds can I trust?",
    "ETH across Riverbit testnet, Binance and OKX, and today's Polymarket 'Ethereum above' market: is event "
    "pricing consistent with spot?",
    "Normalize this contract: KXBTCD, the Kalshi Bitcoin strike nearest spot settling by 5pm ET",
    "Check this agent before I hire it: agent1qwzak9pq3dt9xqds3stkhxf0rjh7758jt9yrx95wr6lfgvezrnyf2vxel6f",
)

VENUE_LABEL: dict[Venue, str] = {
    Venue.RIVERBIT: "Riverbit",
    Venue.EX1024: "1024EX",
    Venue.KALSHI: "Kalshi",
    Venue.POLYMARKET: "Polymarket",
    Venue.BINANCE: "Binance",
    Venue.OKX: "OKX",
    Venue.CHAINLINK: "Chainlink",
    Venue.AGENTVERSE: "Agentverse",
    Venue.GLASSER: "Glasser",
    Venue.COINBASE: "Coinbase",
    Venue.KRAKEN: "Kraken",
    Venue.HYPERLIQUID: "Hyperliquid",
    Venue.DERIBIT: "Deribit",
    Venue.YAHOO: "Yahoo",
    Venue.EDGAR: "SEC EDGAR",
    Venue.DEFILLAMA: "DefiLlama",
    Venue.COINGECKO: "CoinGecko",
    Venue.FEAR_GREED: "Fear & Greed",
}
# Sponsors credited when their data is in the snapshot (in this order).
SPONSOR_CREDITS: tuple[tuple[Venue, str], ...] = (
    (Venue.RIVERBIT, "Riverbit testnet"),
    (Venue.EX1024, "1024EX"),
    (Venue.GLASSER, "Glasser"),
    (Venue.AGENTVERSE, "Agentverse insights"),
)
EVENT_VENUES = (Venue.KALSHI, Venue.POLYMARKET, Venue.EX1024)
# bech32 data characters (no 1, b, i, o) after the "agent1" prefix
AGENT_ADDRESS = re.compile(r"(?<![a-z0-9])agent1[02-9ac-hj-np-z]{38,90}(?![a-z0-9])")
_NORMALIZE = re.compile(
    r"\bnormali[sz]\w*|\bsettlement (?:rules?|terms)\b|\bhow (?:does|will) (?:this|it|the contract) (?:settle|resolve)",
    re.I,
)
# Fields for a question that names a contract: the contract's pricing, settlement and execution cost.
LINK_FIELDS: tuple[MarketField, ...] = (F.PRICE, F.ODDS, F.SETTLEMENT_RULES, F.VOLATILITY, F.ORDER_BOOK, F.LIQUIDITY)
_SEVERITY = {"critical": 0, "warning": 1, "info": 2}
_REQUEST_ID = re.compile(r"[a-z]{3}-[0-9a-f]{20}")


# =============================================================================================
# text → draft request
# =============================================================================================
def draft_from_text(text: str) -> dict[str, Any]:
    """Unvalidated ``marketgrid.v1`` request for chat text (not JSON; the service handles JSON first)."""
    question = text.strip()[:4000]
    addresses = list(dict.fromkeys(m.group(0) for m in AGENT_ADDRESS.finditer(question.lower())))
    if addresses:
        # "check this agent before I hire it": Agentverse insights for exactly these addresses
        return {
            "question": question,
            "instruments": [{"venue": Venue.AGENTVERSE.value, "symbol": a} for a in addresses[:10]],
            "fields": [F.AGENT_INSIGHTS.value],
            "source_allowlist": [Venue.AGENTVERSE.value],
        }
    links = find_market_links(question)
    specs = [instrument_from_link(link) for link in links][:10]
    if _NORMALIZE.search(question) and (specs or assets_in_text(question)):
        return _normalize_draft(question, links, specs)
    draft: dict[str, Any] = {"question": question}
    if specs:
        # A named contract is only analysed when odds/settlement are selected, so the fields are fixed here
        # (keyword additions keep e.g. funding when the question asks for it).
        draft["instruments"] = specs
        draft["fields"] = [f.value for f in _with_keyword_fields(list(LINK_FIELDS), question)]
    return draft


def instrument_from_link(link: MarketLink) -> dict[str, Any]:
    """A market link or ticker as a MarketGrid instrument spec (venue-native symbol, see ``InstrumentSpec``)."""
    if link.venue == "kalshi":
        return {"venue": Venue.KALSHI.value, "symbol": link.id.upper()}
    if link.kind == "market_slug":
        event = _polymarket_event_slug(link.url)
        return {"venue": Venue.POLYMARKET.value, "symbol": f"{event}/{link.id}" if event else link.id}
    return {"venue": Venue.POLYMARKET.value, "symbol": link.id}


def _polymarket_event_slug(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    if (parsed.hostname or "").lower().endswith("polymarket.com") and len(parts) >= 2 and parts[0] == "event":
        return parts[1]
    return None


def _normalize_draft(question: str, links: list[MarketLink], specs: list[dict[str, Any]]) -> dict[str, Any]:
    """Settlement-rule extraction only: one contract per named series/event, no pricing analysis."""
    draft: dict[str, Any] = {
        "question": question,
        "fields": [F.SETTLEMENT_RULES.value],
        "max_event_contracts_per_venue": 1,
    }
    if specs:
        draft["instruments"] = specs
        allow = {s["venue"] for s in specs}
        # A series or event link picks the strike nearest spot, which needs one spot reference.
        if any(link.kind in ("series", "event", "event_slug") for link in links):
            allow.add(Venue.BINANCE.value)
        draft["source_allowlist"] = sorted(allow)
    return draft


def _with_keyword_fields(fields: list[MarketField], question: str) -> list[MarketField]:
    lowered = question.lower()
    for pattern, extra in KEYWORD_FIELDS:
        if re.search(pattern, lowered):
            fields.extend(f for f in extra if f not in fields)
    return fields


FORM_FIELDS: tuple[FormFieldSpec, ...] = (
    # The only validation error a chat draft can hit is "<root>" (nothing to look at), from a JSON draft.
    FormFieldSpec(
        name="question",
        path="question",
        label="What should MarketGrid check?",
        kind="text",
        placeholder="e.g. BTC across Riverbit testnet, Binance, OKX and the nearest Kalshi contract",
        issue_fields=["<root>"],
    ),
)


def chat_defaults(request: MarketGridRequest) -> MarketGridRequest:
    """Chat keeps every analysis. ``detail="full"`` differs from "standard" only in the Markdown provenance list
    (all rows instead of 80); the JSON response, the chat summary and every number are identical, and the full
    report is sent on request anyway, so chat uses "standard"."""
    if request.detail == "full":
        return request.model_copy(update={"detail": "standard"})
    return request


# =============================================================================================
# duration estimate
# =============================================================================================
# Calibrated on recorded live runs (.snowbank/audit/marketgrid, Dec 18 2026): live data alone takes 1-5 s
# (agents 0.9 s, one asset's perps 1.3-2.9 s, nine event contracts 4.7-5 s); model calls take parse 4-11 s,
# contract matching 4-8 s, settlement extraction 6-18 s per event (four in parallel), narrative 6-21 s with a
# corrective retry in about one run in three. Full live runs took 19-124 s.
_DATA_BASE_S = 2.0
_PER_ASSET_S = 0.5
_PER_EVENT_GROUP_DATA_S = 1.0
_PER_AGENT_S = 1.0
_AGENT_SEARCH_S = 2.0
_PARSE_S = 7.0
_MATCH_S = 6.0
_EXTRACT_WAVE_S = 10.0
_EXTRACT_EXTRA_GROUP_S = 2.0
_NARRATIVE_S = 12.0
_FULL_DETAIL_S = 1.0


def estimate_seconds(request: MarketGridRequest, *, chat: bool = False) -> int:
    """Wall-clock estimate for a live run, monotonic in the work requested."""
    text_specs = [s.text for s in request.instruments if s.text and not (s.venue and s.symbol)]
    question = " ".join(t for t in [request.question, *text_specs] if t)
    fields = set(_expected_fields(request, question))
    assets = _expected_assets(request, question)
    allowed = set(request.source_allowlist or list(Venue))
    seconds = _DATA_BASE_S + _PER_ASSET_S * len(assets)
    if question:
        seconds += _PARSE_S
    if fields & {F.ODDS, F.SETTLEMENT_RULES}:
        groups, matching = _event_groups(request, question, assets, allowed)
        if matching:
            seconds += _MATCH_S
        if groups:
            seconds += _PER_EVENT_GROUP_DATA_S * groups
            seconds += _EXTRACT_WAVE_S * math.ceil(groups / 4) + _EXTRACT_EXTRA_GROUP_S * (groups - 1)
    if F.AGENT_INSIGHTS in fields and Venue.AGENTVERSE in allowed:
        agents = [s for s in request.instruments if s.venue is Venue.AGENTVERSE and s.symbol]
        seconds += (_PER_AGENT_S * len(agents)) if agents else (_AGENT_SEARCH_S + 3 * _PER_AGENT_S)
    if not chat:
        seconds += _NARRATIVE_S
    if request.detail == "full" and not chat:
        seconds += _FULL_DETAIL_S
    return round(seconds)


def _expected_fields(request: MarketGridRequest, question: str) -> list[MarketField]:
    if request.fields:
        fields = list(request.fields)
    elif question:
        fields = _with_keyword_fields([], question) or [F.PRICE, F.VOLUME, F.VOLATILITY]
    else:
        fields = list(DEFAULT_FIELDS)
    for fld in list(fields):
        fields.extend(dep for dep in FIELD_DEPENDENCIES.get(fld, ()) if dep not in fields)
    return fields


def _expected_assets(request: MarketGridRequest, question: str) -> list[str]:
    assets: list[str] = []
    for token in [*request.assets, *(i.asset for i in request.instruments if i.asset)]:
        sym = canonical_asset(token) or token.upper()
        if sym not in assets:
            assets.append(sym)
    for spec in request.instruments:
        if spec.venue and spec.symbol:
            _, asset = parse_explicit_symbol(spec.venue, spec.symbol)
            if asset and asset not in assets:
                assets.append(asset)
    for asset in assets_in_text(question) if question else []:
        if asset not in assets:
            assets.append(asset)
    if not assets and question:
        assets.append("?")  # the model usually finds one asset the keyword rules missed
    return assets


def _event_groups(
    request: MarketGridRequest, question: str, assets: list[str], allowed: set[Venue]
) -> tuple[int, bool]:
    """(settlement-extraction groups, whether 1024EX contract matching runs) for a request."""
    explicit = [
        s
        for s in request.instruments
        if s.venue in allowed
        and s.venue
        and s.symbol
        and parse_explicit_symbol(s.venue, s.symbol)[0] is InstrumentKind.EVENT_CONTRACT
    ]
    explicit_venues = {s.venue for s in explicit}
    named = (set(venues_in_text(question)) | {s.venue for s in request.instruments if s.venue}) & set(EVENT_VENUES)
    scope = (named or set(EVENT_VENUES)) & allowed
    groups = len(explicit)
    matching = False
    for asset in assets:
        info = ASSETS.get(asset)
        if info is None and asset != "?":
            continue
        if Venue.KALSHI in scope - explicit_venues and (asset == "?" or (info and info.kalshi_series)):
            groups += 1
        if Venue.POLYMARKET in scope - explicit_venues and (asset == "?" or (info and info.polymarket_name)):
            groups += 1
        if Venue.EX1024 in scope - explicit_venues:
            groups += 2  # mainnet and testnet listings
            matching = True
    return groups, matching


# =============================================================================================
# formatting (numbers are only rounded, never computed)
# =============================================================================================
def _price(x: float) -> str:
    if abs(x) >= 1:
        return f"{x:,.2f}"
    return f"{x:.4g}"


def _pct(p: float, digits: int = 1) -> str:
    return f"{p * 100:.{digits}f}%"


def _apr(x: float) -> str:
    return f"{x * 100:.2f}% APR"


def _when(dt: datetime | None) -> str:
    return dt.strftime("%b %d %H:%M UTC") if dt else "an unstated time"


def _clip(text: str, limit: int) -> str:
    """Shorten at a word boundary so no number is cut in half."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    space = cut.rfind(" ")
    if space > 0:
        cut = cut[:space]
    return cut.rstrip(" ,;:—-(") + "…"


def _venue_of_instrument(instrument_id: str) -> str:
    """'event:1024ex-mainnet:28357' → '1024EX mainnet'; 'event:kalshi:KX…' → 'Kalshi'."""
    venue = instrument_id.split(":")[1] if instrument_id.count(":") >= 2 else instrument_id
    base, _, net = venue.partition("-")
    try:
        label = VENUE_LABEL[Venue(base)]
    except ValueError:
        label = base
    return f"{label} {net}".strip()


def _contract_label(t: SettlementTerms) -> str:
    net = f" {t.network.value}" if t.venue is Venue.EX1024 and t.network else ""
    return f"{VENUE_LABEL[t.venue]}{net} {t.contract_id}"


def _condition(t: SettlementTerms) -> str:
    if t.comparison in ("above", "below") and t.strike is not None:
        return f"{t.comparison} {_price(t.strike)}"
    if t.comparison == "between" and t.strike is not None and t.strike_upper is not None:
        return f"between {_price(t.strike)} and {_price(t.strike_upper)}"
    return _clip(t.title, 80)


# =============================================================================================
# response views
# =============================================================================================
def _price_groups(r: MarketGridResponse) -> list[ComparisonGroup]:
    return [g for g in r.comparisons if g.id.endswith(":price_usd") and g.consensus is not None]


def _funding_groups(r: MarketGridResponse) -> list[ComparisonGroup]:
    return [g for g in r.comparisons if g.units == "fraction per year" and g.consensus is not None]


def _agents(r: MarketGridResponse) -> list[ResolvedInstrument]:
    return [i for i in r.instruments if i.kind is InstrumentKind.AGENT and i.status == "resolved"]


def _settlement_only(r: MarketGridResponse) -> bool:
    """A contract-normalizer response: settlement terms without contract pricing (a spot price may anchor the
    strike choice)."""
    return bool(r.settlement) and set(r.intent.fields) <= {F.SETTLEMENT_RULES, F.PRICE}


def _voters(g: ComparisonGroup) -> list[float]:
    return [e.value for e in g.entries if e.included_in_consensus and e.value is not None]


def _anchors(r: MarketGridResponse) -> dict[str, float]:
    """Strike anchor per asset: the strike the buyer named (single-asset questions, as in contract discovery),
    else the cross-venue consensus."""
    anchors = {g.asset: g.consensus for g in _price_groups(r) if g.consensus is not None}
    if r.intent.strike_hints and len(r.intent.assets) == 1:
        anchors[r.intent.assets[0]] = r.intent.strike_hints[0]
    return anchors


def _focus_contracts(r: MarketGridResponse) -> list[SettlementTerms]:
    """One contract per venue/network: the strike nearest the anchor (see ``_anchors``), else the earliest."""
    consensus = _anchors(r)
    asset_of = {i.id: i.asset for i in r.instruments}
    by_venue: dict[tuple[int, str], list[SettlementTerms]] = {}
    for t in r.settlement:
        key = (EVENT_VENUES.index(t.venue) if t.venue in EVENT_VENUES else 9, t.network.value if t.network else "")
        by_venue.setdefault(key, []).append(t)

    def distance(t: SettlementTerms) -> tuple[float, str, str]:
        cons = consensus.get(asset_of.get(t.instrument_id) or "")
        gap = abs(t.strike - cons) if t.strike is not None and cons is not None else math.inf
        return gap, iso(t.settlement_time) or "~", t.contract_id

    return [min(members, key=distance) for _, members in sorted(by_venue.items())]


def _derived(r: MarketGridResponse) -> dict[str, float]:
    return {d.id: d.value for d in r.derived if d.value is not None}


def _feed_issues(r: MarketGridResponse) -> list[str]:
    """Conflicting or stale mainnet feeds (comparison entries first, then warning-level feed flags)."""
    issues: list[str] = []
    covered: set[str] = set()  # instrument ids already described
    observations = {o.id: o for o in r.snapshot}
    for g in [*_price_groups(r), *_funding_groups(r)]:
        apr = g.units == "fraction per year"
        for e in g.entries:
            if e.network is Network.TESTNET or e.value is None or e.instrument_id in covered:
                continue
            what = f"{VENUE_LABEL[e.venue]} {g.asset} {e.field}"
            if e.status == "conflict" and e.deviation_bps is not None:
                value = _apr(e.value) if apr else _price(e.value)
                issues.append(
                    f"{what} {value} is {e.deviation_bps:+.1f} bps from consensus (tolerance {g.tolerance_bps:g} bps)"
                )
                covered.add(e.instrument_id)
            elif e.status == "stale" and e.age_seconds is not None:
                o = observations.get(e.observation_id)
                limit = f", tolerance {o.tolerance_seconds:g} s" if o is not None else ""
                issues.append(f"{what} is stale ({e.age_seconds:.0f} s old{limit})")
                covered.add(e.instrument_id)
    for f in sorted(r.flags, key=lambda f: (_SEVERITY[f.severity], f.id)):
        if f.kind not in ("stale", "conflict", "future_timestamp", "crossed_book") or f.severity == "info":
            continue
        subjects = {observations[s].instrument_id if s in observations else s for s in f.subject_ids}
        if not subjects & covered:
            issues.append(f.message)
            covered.update(subjects)
    return issues


def _top_anomaly(r: MarketGridResponse, *, skip_settlement: bool) -> Anomaly | None:
    ranked = sorted(r.anomalies, key=lambda a: (_SEVERITY[a.severity], a.id))
    for a in ranked:
        if skip_settlement and a.kind == "settlement_terms_differ":
            continue
        return a
    return None


# =============================================================================================
# chat summary
# =============================================================================================
def chat_summary(r: MarketGridResponse, watch: WatchSpec | None = None) -> ChatSummary:
    rows = _rows(r)
    return ChatSummary(
        headline=_headline(r),
        rows=rows[:12],
        references=_references(r),
        verification=_verification(r),
        caveats=_caveats(r)[:4],
        credits=_credits(r),
        next_steps=_next_steps(r, watch),
        status=r.status.value,
    )


def _closed_equities(r: MarketGridResponse, exclude_assets: set[str]) -> list[Any]:
    out = []
    seen: set[str] = set()
    for o in r.snapshot:
        if (
            o.venue is Venue.YAHOO
            and o.field == "last_price"
            and o.value is not None
            and o.symbol.asset
            and o.symbol.asset not in exclude_assets
            and o.symbol.asset not in seen
        ):
            seen.add(o.symbol.asset)
            out.append(o)
    return out


def _headline(r: MarketGridResponse) -> str:
    lines: list[str] = []
    groups = _price_groups(r)
    closed_eq = _closed_equities(r, {g.asset for g in groups})
    derived = _derived(r)
    if _settlement_only(r):
        t = _focus_contracts(r)[0]
        cond = t.outcome_condition or f"pays YES if the settlement value is {_condition(t)}"
        lines.append(_clip(f"{_contract_label(t)}: {cond}", 260))
        window = f", {t.averaging_window_seconds}s average" if t.averaging_window_seconds else ", single print"
        source = t.settlement_source or "an unstated source"
        lines.append(_clip(f"Settles on {source} at {_when(t.settlement_time)}{window}", 160))
    elif groups:
        parts = []
        for g in groups[:4]:
            assert g.consensus is not None
            if len(_voters(g)) <= 1:
                spread = " (single mainnet venue)"
            elif g.dispersion_bps is not None:
                spread = f" (spread {g.dispersion_bps:.1f} bps)"
            else:
                spread = ""
            parts.append(f"{g.asset} {_price(g.consensus)}{spread}")
        for o in closed_eq[: max(0, 4 - len(parts))]:
            parts.append(f"{o.symbol.asset} {_price(o.value)} (closed)")
        lines.append("Consensus " + " · ".join(parts))
    elif closed_eq:
        parts = [f"{o.symbol.asset} {_price(o.value)} (Yahoo, closed)" for o in closed_eq[:4]]
        lines.append("Quotes " + " · ".join(parts))
    elif _agents(r):
        for inst in _agents(r)[:2]:
            lines.append(_clip(_agent_line(r, inst), 200))
    lines.append(_clip(_evidence_line(r), 200))
    if groups and len(lines) < 3 and not _settlement_only(r):
        issues = _feed_issues(r)
        focus = [t for t in _focus_contracts(r) if f"implied_prob_mid:{t.instrument_id}" in derived]
        if issues:
            lines.append(_clip("Feed alert: " + issues[0], 200))
        elif focus:
            t = focus[0]
            mid = derived[f"implied_prob_mid:{t.instrument_id}"]
            ref = derived.get(f"reference_prob_lognormal:{t.instrument_id}")
            vs = f" vs {_pct(ref)} lognormal reference" if ref is not None else ""
            lines.append(_clip(f"{_contract_label(t)} ({_condition(t)}) implies {_pct(mid)}{vs}", 200))
    return "\n".join(lines[:3])[:600]


def _evidence_line(r: MarketGridResponse) -> str:
    if r.evidence.sufficient:
        return r.evidence.summary
    missing = f" (missing: {r.evidence.missing[0]})" if r.evidence.missing else ""
    return f"{r.evidence.summary}{missing}"


def _agent_line(r: MarketGridResponse, inst: ResolvedInstrument) -> str:
    vals = {o.field: o.value for o in r.snapshot if o.instrument_id == inst.id}
    derived = _derived(r)
    name = inst.title or inst.venue_symbol
    parts: list[str] = []
    success = derived.get(f"success_rate:{inst.id}")
    recent = vals.get("asi1_recent_interactions")
    if success is not None:
        parts.append(f"ASI:One success {_pct(success)}")
    elif recent == 0:
        total = vals.get("asi1_total_interactions")
        parts.append("no recent ASI:One traffic" + (f" ({total:,.0f} total)" if total is not None else ""))
    uptime = vals.get("recent_uptime")
    if uptime is not None:
        parts.append(f"uptime {_pct(uptime)}")
    flagged = [a for a in r.anomalies if any(inst.id in e for e in a.evidence_ids) and a.kind.startswith("agent_")]
    if flagged:
        parts.append(flagged[0].kind.removeprefix("agent_").replace("_", " ") + " on Agentverse")
    return f"{name}: " + (" · ".join(parts) if parts else "no reliability data returned")


def _rows(r: MarketGridResponse) -> list[SummaryRow]:
    rows: list[SummaryRow] = []
    derived = _derived(r)

    def add(label: str, value: str) -> None:
        if value:
            rows.append(SummaryRow(label=_clip(label, 60), value=_clip(value, 200)))

    groups = _price_groups(r)
    for g in [] if _settlement_only(r) else groups[:4]:  # a normalizer's spot anchor is not a consensus
        assert g.consensus is not None
        voters = _voters(g)
        parts = [f"{_price(g.consensus)} USD-equivalent"]
        if g.dispersion_bps is not None and len(voters) > 1:
            parts.append(f"spread {g.dispersion_bps:.1f} bps")
        if len(voters) > 1:
            parts.append(f"range {_price(min(voters))} to {_price(max(voters))}")
        parts.append(g.consensus_method)
        add(f"{g.asset} consensus", " · ".join(parts))
    if groups and not _settlement_only(r):
        issues = _feed_issues(r)
        tolerance = groups[0].tolerance_bps
        add(
            "Stale or conflicting feeds",
            "; ".join(issues[:3])
            if issues
            else (
                f"none: fresh mainnet prices agree within {tolerance:g} bps"
                if all(len(_voters(g)) > 1 for g in groups)
                else "A single fresh price cannot establish cross-venue agreement."
            ),
        )
    if not _settlement_only(r):
        quotes = [o for o in r.snapshot if o.venue is Venue.GLASSER and o.field == "last_price" and o.value]
        for stock in quotes[:3]:
            values = {o.field: o.value for o in r.snapshot if o.instrument_id == stock.instrument_id and o.value}
            parts = [f"${_price(values['last_price'])}", stock.freshness.value, stock.provenance.data_status.value]
            if not equity_session_open(r.metadata.as_of):
                parts.append("regular session closed")
            if "day_low" in values and "day_high" in values:
                parts.append(f"day ${_price(values['day_low'])}–${_price(values['day_high'])}")
            if "previous_close" in values:
                parts.append(f"prev close ${_price(values['previous_close'])}")
            add(f"{stock.symbol.asset} share price (Glasser)", " · ".join(parts))
        for inst in r.instruments:
            low = derived.get(f"glasser_day_low_pnl:{inst.id}")
            high = derived.get(f"glasser_day_high_pnl:{inst.id}")
            if low is None or high is None:
                continue
            venue = VENUE_LABEL[inst.venue] + (" testnet" if inst.network is Network.TESTNET else "")
            detail = next(m.note for m in r.derived if m.id == f"glasser_day_low_pnl:{inst.id}")
            add(
                f"{inst.asset} {venue} · Glasser stress",
                f"Gross long P&L at share low / high: {low:+,.2f} / {high:+,.2f} USD · {detail}",
            )
    for inst in r.instruments:
        if inst.status == "unresolved":
            add(f"{inst.venue_symbol} (unresolved)", inst.note or "symbol not found")
    for o in r.snapshot:
        if o.value is None:
            continue
        if o.venue is Venue.YAHOO and o.field == "last_price":
            add(
                f"{o.symbol.asset} share price (Yahoo)",
                f"{_price(o.value)} · {o.freshness.value} · {o.provenance.note or ''}",
            )
        if o.field in ("revenue_quarter", "eps_diluted_quarter", "dvol_30d", "btc_dominance", "fear_greed"):
            add(
                f"{o.symbol.asset or 'Crypto'} {o.field.replace('_', ' ')}",
                f"{o.value:,.3f} {o.units} · {o.provenance.note or o.freshness.value}",
            )
    for metric in r.derived:
        if (
            metric.id.startswith(
                (
                    "atm_iv:",
                    "beta:",
                    "session_return:",
                    "option_prob_above_",
                    "funding_percentile:",
                    "net_margin_quarter:",
                    "revenue_growth_quarter:",
                )
            )
            and metric.value is not None
        ):
            add(
                metric.name,
                (f"{metric.value:.3f}" if metric.units == "ratio" else _pct(metric.value))
                + (f" · {metric.note}" if metric.note else ""),
            )
    if r.changes:
        shown = [c for c in r.changes if c.kind in ("value", "flag_added", "flag_removed", "settlement")][:3]
        text = "; ".join(
            f"{c.key.removeprefix('obs:')} {c.previous} → {c.current}"
            + (f" ({c.change_bps:+.1f} bps)" if c.change_bps is not None else "")
            if c.kind in ("value", "settlement")
            else f"{c.kind.replace('_', ' ')}: {c.key}"
            for c in shown
        )
        add(f"Changes since {r.compared_to}" if r.compared_to else "Changes", text or "no value changes")
    mismatch = next((c for c in r.settlement_comparisons if c.verdict != "equivalent"), None)
    anomaly = _top_anomaly(r, skip_settlement=mismatch is not None)
    if anomaly is not None:
        add(f"Top anomaly ({anomaly.severity})", anomaly.description)
    if mismatch is not None:
        pair = " vs ".join(_venue_of_instrument(c) for c in mismatch.contract_ids)
        add(f"Settlement: {pair}", f"{mismatch.verdict.replace('_', ' ')}: " + "; ".join(mismatch.differences))
    if _settlement_only(r):
        for t in _focus_contracts(r)[:2]:
            add(_contract_label(t), t.outcome_condition or f"pays YES if the settlement value is {_condition(t)}")
            window = f" · {t.averaging_window_seconds}s average" if t.averaging_window_seconds else " · single print"
            source = t.settlement_source or "source not stated"
            add("Settlement source", f"{source} · observed {_when(t.settlement_time)}{window}")
            quote = next((q for q in t.quotes if q.verified), None)
            if quote is not None:
                add(f"Rule quote ({quote.field}, verified)", f"“{quote.text}”")
            add("Ambiguities", "; ".join(t.ambiguities[:2]) or "none flagged")
    else:
        for t in [t for t in _focus_contracts(r) if f"implied_prob_mid:{t.instrument_id}" in derived][:2]:
            iid = t.instrument_id
            parts = [_condition(t), f"market {_pct(derived[f'implied_prob_mid:{iid}'])}"]
            ref = derived.get(f"reference_prob_lognormal:{iid}")
            gap = derived.get(f"market_minus_reference:{iid}")
            if ref is not None:
                parts.append(
                    f"lognormal reference {_pct(ref)}" + (f" ({gap * 100:+.1f} pts)" if gap is not None else "")
                )
            buy = derived.get(f"breakeven_buy_yes:{iid}")
            if buy is not None:
                parts.append(f"buy YES break-even {_pct(buy)} after fees")
            parts.append(f"settles {_when(t.settlement_time)}")
            add(_contract_label(t), " · ".join(parts))
    for g in _funding_groups(r)[:2]:
        assert g.consensus is not None
        rates = sorted(
            (e for e in g.entries if e.network is not Network.TESTNET and e.value is not None),
            key=lambda e: -(e.value or 0.0),
        )
        listed = ", ".join(f"{VENUE_LABEL[e.venue]} {_apr(e.value or 0.0)}" for e in rates)
        add(f"{g.asset} funding", f"consensus {_apr(g.consensus)}" + (f" · {listed}" if listed else ""))
    for g in [] if _settlement_only(r) else groups[:2]:
        testnet = [e for e in g.entries if e.network is Network.TESTNET and e.field == "mark_price" and e.value]
        if testnet:
            listed = ", ".join(
                f"{VENUE_LABEL[e.venue]} mark {_price(e.value or 0.0)}"
                + (f" ({e.deviation_bps:+.1f} bps)" if e.deviation_bps is not None else "")
                for e in testnet
            )
            add(f"{g.asset} testnet reference", f"{listed} · testnet, not mainnet evidence")
    for inst in _agents(r)[:5]:
        add(inst.title or inst.venue_symbol, _agent_row(r, inst))
    if not _settlement_only(r):
        _append_quote_metric_rows(r, add)
    if r.narrative.text and r.narrative.grounding == "verified":
        add("Model summary (numbers verified)", r.narrative.text.split("\n\n")[0])
    return rows


def _append_quote_metric_rows(r: MarketGridResponse, add: Any) -> None:
    """Append compact range / 24h change / volume rows per asset when present in the snapshot."""
    assets = list(
        dict.fromkeys([*(g.asset for g in _price_groups(r)), *(o.symbol.asset for o in r.snapshot if o.symbol.asset)])
    )
    pref_order = (Venue.YAHOO, Venue.COINBASE, Venue.BINANCE, Venue.KRAKEN, Venue.HYPERLIQUID, Venue.OKX)
    rank = {v: i for i, v in enumerate(pref_order)}
    for asset in assets[:4]:
        obs = [o for o in r.snapshot if o.symbol.asset == asset and o.value is not None]
        obs.sort(key=lambda o: (rank.get(o.venue, 99), o.id))
        by_fld: dict[str, Any] = {}
        for o in obs:
            by_fld.setdefault(o.field, o)
        chg = next(
            (
                d.value
                for d in r.derived
                if d.id.startswith("change_24h:") and d.value is not None and any(o.id in d.inputs for o in obs)
            ),
            None,
        )
        if chg is None and "change_24h" in by_fld:
            chg = by_fld["change_24h"].value
        d_low, d_high = by_fld.get("day_low"), by_fld.get("day_high")
        w_low, w_high = by_fld.get("low_52w"), by_fld.get("high_52w")
        vol = by_fld.get("session_volume") or by_fld.get("volume_24h")
        parts: list[str] = []
        if chg is not None:
            parts.append(f"24h {_pct(chg, 2)}")
        if d_low and d_high and d_low.value is not None and d_high.value is not None:
            parts.append(f"day {_price(d_low.value)}–{_price(d_high.value)}")
        if w_low and w_high and w_low.value is not None and w_high.value is not None:
            parts.append(f"52w {_price(w_low.value)}–{_price(w_high.value)}")
        if vol and vol.value is not None:
            parts.append(f"vol {_price(vol.value)} {vol.units} ({VENUE_LABEL[vol.venue]})")
        if (
            chg is not None
            or d_low is not None
            or w_low is not None
            or (vol is not None and F.VOLUME in set(r.intent.fields))
        ):
            add(f"{asset} quote range & volume", " · ".join(parts))


def _references(r: MarketGridResponse) -> list[str]:
    """Concise source and timestamp lines grounded in ``r.snapshot`` and ``r.sources``."""
    refs: list[str] = []
    priority = (
        "last_price",
        "mark_price",
        "oracle_price",
        "index_price",
        "yes_mid",
        "yes_ask",
        "last_session_close",
        "recent_uptime",
    )
    prio = {f: i for i, f in enumerate(priority)}
    by_inst: dict[str, Any] = {}
    for o in sorted(r.snapshot, key=lambda x: (x.instrument_id, prio.get(x.field, 99), x.id)):
        if o.value is not None:
            by_inst.setdefault(o.instrument_id, o)
    for o in sorted(by_inst.values(), key=lambda x: (x.venue.value, x.symbol.asset or "", x.id)):
        label = VENUE_LABEL.get(o.venue, o.venue.value)
        ts = iso(o.source_timestamp or o.provenance.retrieved_at) or "no timestamp"
        basis = "source time" if o.source_timestamp is not None else "retrieved"
        endpoint = o.provenance.endpoint or o.provenance.source
        refs.append(
            _clip(f"{label} {o.symbol.venue_symbol} ({o.provenance.data_status.value}): {basis} {ts} — {endpoint}", 220)
        )
    covered = {o.provenance.source for o in by_inst.values()}
    for rep in r.sources:
        if rep.status is DataStatus.UNAVAILABLE and rep.source not in covered:
            label = (
                VENUE_LABEL.get(Venue(rep.source), rep.source) if rep.source in Venue._value2member_map_ else rep.source
            )
            refs.append(_clip(f"{label} {rep.resource}: unavailable ({rep.error or 'no data'}) — {rep.endpoint}", 220))
    return refs[:30]


def _agent_row(r: MarketGridResponse, inst: ResolvedInstrument) -> str:
    vals = {o.field: o.value for o in r.snapshot if o.instrument_id == inst.id and o.value is not None}
    derived = _derived(r)
    parts: list[str] = []
    if "asi1_total_interactions" in vals:
        parts.append(
            f"ASI:One {vals['asi1_total_interactions']:,.0f} total, {vals.get('asi1_recent_interactions', 0):,.0f} recent"
        )
    if "asi1_recent_success_interactions" in vals or "asi1_recent_timedout_interactions" in vals:
        parts.append(
            f"{vals.get('asi1_recent_success_interactions', 0):,.0f} ok, "
            f"{vals.get('asi1_recent_timedout_interactions', 0):,.0f} timed out"
        )
    success = derived.get(f"success_rate:{inst.id}")
    if success is not None:
        parts.append(f"success {_pct(success)}")
    if "recent_uptime" in vals:
        parts.append(f"uptime {_pct(vals['recent_uptime'])}")
    if "rating" in vals:
        parts.append(f"rating {vals['rating']:g}")
    if "listing_total_interactions" in vals:
        parts.append(f"{vals['listing_total_interactions']:,.0f} listed interactions")
    flagged = [a for a in r.anomalies if any(inst.id in e for e in a.evidence_ids) and a.kind.startswith("agent_")]
    if flagged:
        parts.append(flagged[0].kind.removeprefix("agent_").replace("_", " "))
    return " · ".join(parts) or "no analytics returned"


def _verification(r: MarketGridResponse) -> str:
    parts: list[str] = []
    n = r.narrative
    if n.text and n.grounding == "verified":
        count = len(find_numbers(mask_names(n.text) or ""))
        text = f"{count} numbers in the narrative checked against computed results"
        if n.ungrounded_numbers:
            text += f" ({len(n.ungrounded_numbers)} unverifiable removed)"
        parts.append(text)
    elif n.grounding == "withheld":
        parts.append(f"Narrative withheld: {len(n.ungrounded_numbers)} numbers matched no computed result")
    else:
        parts.append("No model narrative; every figure is computed from venue data")
    quotes = [q for t in r.settlement for q in t.quotes]
    if quotes:
        parts.append(f"{sum(q.verified for q in quotes)} of {len(quotes)} settlement quotes verified verbatim")
    return _clip(" · ".join(parts), 240)


def _caveats(r: MarketGridResponse) -> list[str]:
    out: list[str] = []
    if r.metadata.data_mode == "fixture":
        out.append("Replayed from recorded fixtures, not live data.")
    on_testnet = {o.venue for o in r.snapshot if o.network is Network.TESTNET and o.value is not None}
    testnet = [f"{VENUE_LABEL[v]} testnet" for v in VENUE_LABEL if v in on_testnet]
    if testnet:
        out.append(f"{' and '.join(testnet)} prices are reference only: testnet is not mainnet evidence.")
    for i in r.instruments:
        if i.status == "unavailable" and i.note and re.search(r"\b451\b|location restriction|geo-?block", i.note, re.I):
            out.append(f"{VENUE_LABEL[i.venue]} {i.kind.value} data is geo-blocked from this deployment (HTTP 451).")
            break
    if r.intent.unsupported:
        out.append(_clip("Outside MarketGrid's scope: " + "; ".join(r.intent.unsupported), 200))
    if any(n.code == "inference_unavailable" for n in r.notices):
        out.append("Model inference was unavailable; every result is deterministic.")
    return out


def _credits(r: MarketGridResponse) -> list[str]:
    present = {o.venue for o in r.snapshot if o.value is not None}
    return [label for venue, label in SPONSOR_CREDITS if venue in present]


def _next_steps(r: MarketGridResponse, watch: WatchSpec | None) -> list[NextStep]:
    steps: list[NextStep] = []
    handoff = thesislab_handoff(r)
    if handoff is not None:
        steps.append(
            NextStep(
                label="Research this with ThesisLab",
                action="handoff",
                target="thesislab",
                payload=handoff,
                primary=True,
            )
        )
    if watch is not None:
        diverged = any(c.id.endswith(":max_deviation") and c.comparator == "<=" for c in watch.conditions)
        if diverged:
            label = "Watch for re-convergence"
        elif _settlement_only(r):
            label = "Watch for rule changes"
        else:
            label = "Watch for changes"
        steps.append(NextStep(label=label, action="watch", primary=handoff is None))
    steps.append(NextStep(label="Full report", action="full_report"))
    return steps


# =============================================================================================
# ThesisLab handoff
# =============================================================================================
_EXCHANGE_VENUES = {
    Venue.OKX: "okx",
    Venue.RIVERBIT: "riverbit",
    Venue.EX1024: "ex1024",
    Venue.HYPERLIQUID: "hyperliquid",
    Venue.COINBASE: "coinbase",
    Venue.KRAKEN: "kraken",
    Venue.DERIBIT: "deribit",
}


def thesislab_handoff(r: MarketGridResponse) -> dict[str, Any] | None:
    """A ``thesislab.v1`` request for the threshold contract nearest consensus (Kalshi first), else None.

    The target is the Binance ``<ASSET>USDT`` level against the contract's strike at its settlement time, compared
    with that Kalshi market. ``decision`` is left out: paper sizing needs the buyer's capital, which a snapshot does
    not contain (PositionForge asks for it).
    """
    asset_of = {i.id: i.asset for i in r.instruments}
    anchors = _anchors(r)
    consensus = {g.asset: g.consensus for g in _price_groups(r)}

    def eligible(t: SettlementTerms) -> bool:
        asset = asset_of.get(t.instrument_id)
        info = ASSETS.get(asset or "")
        return (
            t.comparison in ("above", "below")
            and t.strike is not None
            and t.settlement_time is not None
            and info is not None
            and info.asset_class == "crypto"
        )

    pool = [t for t in r.settlement if t.venue is Venue.KALSHI and eligible(t)] or [
        t for t in r.settlement if t.venue is Venue.POLYMARKET and eligible(t)
    ]
    if not pool:
        return None

    def distance(t: SettlementTerms) -> tuple[float, str, str]:
        anchor = anchors.get(asset_of.get(t.instrument_id) or "")
        gap = abs((t.strike or 0.0) - anchor) if anchor is not None else math.inf
        return gap, iso(t.settlement_time) or "~", t.contract_id

    t = min(pool, key=distance)
    asset = asset_of[t.instrument_id] or ""
    assert t.strike is not None
    assert t.settlement_time is not None
    venue = VENUE_LABEL[t.venue]
    word = t.comparison or "above"
    resolves = iso(t.settlement_time)
    strike = f"{t.strike:,.2f}"
    deadline = r.intent.decision_deadline
    if deadline is None or deadline > t.settlement_time:
        deadline = t.close_time if t.close_time and t.close_time <= t.settlement_time else t.settlement_time
    if t.outcome_condition:
        description = f"{t.outcome_condition} ({venue} {t.contract_id})"
    else:
        window = f"{t.averaging_window_seconds}-second average" if t.averaging_window_seconds else "print"
        description = f"The {t.settlement_source or venue} {window} at {resolves} is {word} {strike} USD ({venue} {t.contract_id})"
    symbols: list[dict[str, str]] = []
    for inst in sorted(r.instruments, key=lambda i: i.id):
        mapped = _EXCHANGE_VENUES.get(inst.venue)
        if (
            mapped
            and inst.asset == asset
            and inst.status == "resolved"
            and (inst.kind in (InstrumentKind.PERPETUAL, InstrumentKind.SPOT) or inst.venue is Venue.DERIBIT)
        ):
            entry = {
                "venue": mapped,
                "symbol": asset if inst.venue in {Venue.DERIBIT, Venue.COINBASE, Venue.KRAKEN} else inst.venue_symbol,
            }
            if entry not in symbols:
                symbols.append(entry)
    sources: dict[str, Any] = {"exchange_symbols": symbols[:6]}
    if t.venue is Venue.KALSHI:
        sources["markets"] = [{"venue": "kalshi", "market_id": t.contract_id}]
    cons = consensus.get(asset)
    notes = f"Handed off from MarketGrid snapshot {r.metadata.request_id} ({iso(r.metadata.as_of)})"
    if cons is not None:
        notes += f"; {asset} cross-venue consensus {_price(cons)}"
    return {
        "schema_version": "thesislab.v1",
        "question": _clip(
            f"Will {asset} be {word} {strike} USD at {resolves}, as {venue} contract {t.contract_id} resolves, "
            "and is the market price justified?",
            2000,
        ),
        "target": {
            "kind": "threshold",
            "description": _clip(description, 1000),
            "observable": {"source": "binance", "series": f"{asset}USDT", "transform": "level", "frequency": "hourly"},
            "comparator": ">" if word == "above" else "<",
            "threshold": t.strike,
            "unit": "USD",
            "resolution_time": resolves,
            "resolution_source": _clip(
                f"{t.settlement_source or venue} ({venue} {t.contract_id}); Binance {asset}USDT used as the "
                "observable proxy",
                300,
            ),
        },
        "context": {"asset": asset, "market": _clip(t.title, 120), "notes": _clip(notes, 2000)},
        "decision_deadline": iso(deadline),
        "sources": sources,
    }


# =============================================================================================
# watches
# =============================================================================================
def watch_spec(r: MarketGridResponse, original_request: dict[str, Any] | None = None) -> WatchSpec | None:
    """Conditions to re-check and the re-check request, or None when nothing numeric is watchable.

    Semantics (``WatchCondition``): alert when ``current <comparator> threshold`` becomes true. MarketGrid's
    invalidation conditions already read "the snapshot is invalid when …", so ``>``/``<`` map directly; an
    ``outside [lower, upper]`` band becomes two conditions (``< lower`` and ``> upper``).
    """
    if any(e.venue is Venue.GLASSER and e.included_in_consensus for g in r.comparisons for e in g.entries):
        return None
    conditions = watch_conditions(r)
    if not conditions:
        return None
    period = 300
    if r.valid_until is not None:
        period = int(min(300.0, max(120.0, (r.valid_until - r.metadata.as_of).total_seconds())))
    subjects = [g.asset for g in _price_groups(r)] or [t.contract_id for t in _focus_contracts(r)[:1]]
    recheck = recheck_request(r, original_request)
    if any(s.source == "glasser" for s in r.sources):
        free = [v for v in (recheck.get("source_allowlist") or list(Venue)) if v != Venue.GLASSER]
        if not free:
            return None
        recheck["source_allowlist"] = free
    return WatchSpec(
        conditions=conditions,
        recheck_request=recheck,
        period_seconds=period,
        label=_clip(f"MarketGrid watch: {', '.join(subjects) or 'snapshot'}", 120),
    )


def watch_conditions(r: MarketGridResponse) -> list[WatchCondition]:
    out: list[WatchCondition] = []
    inv = {c.id: c for c in r.invalidation}
    groups = [] if _settlement_only(r) else _price_groups(r)  # a normalizer watches its contract only
    for g in groups:
        band = inv.get(f"inv:{g.asset}:consensus_band")
        if band is not None:
            out.extend(_band(band, f"{g.asset} consensus price"))
    for g in groups:
        condition = _divergence(g)
        if condition is not None:
            out.append(condition)
    focus = _focus_contracts(r)[:2]
    for t in focus:
        band = inv.get(f"inv:{t.instrument_id}:mid_band")
        if band is not None:
            out.extend(_band(band, f"{_contract_label(t)} implied probability"))
    for t in focus:
        if t.rules_sha256:
            prefix = float(int(t.rules_sha256[:12], 16))  # 48 bits: exact as a float
            out.append(
                WatchCondition(
                    id=f"inv:{t.instrument_id}:rules",
                    description=f"{_contract_label(t)} published rules change (sha256 {t.rules_sha256[:12]}…)",
                    metric="rules_sha256_prefix",
                    comparator="!=",
                    threshold=prefix,
                    current=prefix,
                )
            )
    for c in [] if _settlement_only(r) else r.invalidation:
        if c.id.endswith(":funding_sign") and c.threshold is not None and c.operator in (">", "<"):
            out.append(
                WatchCondition(
                    id=c.id,
                    description=_clip(c.description, 240),
                    metric="funding_apr",
                    comparator=">" if c.operator == ">" else "<",
                    threshold=c.threshold,
                    current=c.current,
                    unit=c.units,
                )
            )
    observations = {o.id: o for o in r.snapshot}
    for g in groups:
        for e in g.entries:
            o = observations.get(e.observation_id)
            if e.included_in_consensus and o is not None and o.age_seconds is not None:
                out.append(
                    WatchCondition(
                        id=f"watch:{o.id}:age",
                        description=_clip(
                            f"{VENUE_LABEL[o.venue]} {g.asset} {o.field} goes stale "
                            f"(older than {o.tolerance_seconds:g} s)",
                            240,
                        ),
                        metric="age_seconds",
                        comparator=">",
                        threshold=o.tolerance_seconds,
                        current=round(o.age_seconds, 3),
                        unit="seconds",
                    )
                )
    unique = list({c.id: c for c in reversed(out)}.values())[::-1]  # first occurrence wins
    return unique[:10]


def _band(c: InvalidationCondition, label: str) -> list[WatchCondition]:
    if c.operator != "outside" or c.lower is None or c.upper is None:
        return []
    fmt = _pct if c.units == "probability" else _price
    return [
        WatchCondition(
            id=f"{c.id}:below",
            description=_clip(f"{label} falls below {fmt(c.lower)} ({c.description})", 240),
            metric=c.metric,
            comparator="<",
            threshold=c.lower,
            current=c.current,
            unit=c.units,
        ),
        WatchCondition(
            id=f"{c.id}:above",
            description=_clip(f"{label} rises above {fmt(c.upper)} ({c.description})", 240),
            metric=c.metric,
            comparator=">",
            threshold=c.upper,
            current=c.current,
            unit=c.units,
        ),
    ]


def _divergence(g: ComparisonGroup) -> WatchCondition | None:
    """Largest mainnet deviation from consensus: alert on divergence, or on re-convergence when already split."""
    comparable: list[ComparisonEntry] = [
        e
        for e in g.entries
        if e.network is not Network.TESTNET and e.status in ("agrees", "conflict") and e.deviation_bps is not None
    ]
    if not comparable:
        return None
    current = round(max(abs(e.deviation_bps or 0.0) for e in comparable), 3)
    split = current > g.tolerance_bps
    return WatchCondition(
        id=f"watch:{g.id}:max_deviation",
        description=(
            f"{g.asset} venues re-converge: largest mainnet deviation back within {g.tolerance_bps:g} bps"
            if split
            else f"{g.asset} venues diverge: a mainnet price moves more than {g.tolerance_bps:g} bps from consensus"
        ),
        metric="max_abs_deviation_bps",
        comparator="<=" if split else ">",
        threshold=g.tolerance_bps,
        current=current,
        unit="bps",
    )


def recheck_request(r: MarketGridResponse, original_request: dict[str, Any] | None = None) -> dict[str, Any]:
    """The request to re-run for a watch: the original (from the audit log) or one rebuilt from the response,
    with the watched contracts pinned, ``compare_to`` this snapshot, ``detail="summary"`` and a live clock."""
    base = dict(original_request) if original_request else _rebuild_request(r)
    base.pop("as_of", None)
    base["detail"] = "summary"
    base.pop("compare_to", None)
    if _REQUEST_ID.fullmatch(r.metadata.request_id):  # labelled scenario replays carry no audit id
        base["compare_to"] = r.metadata.request_id
    pins = [p for p in (_pin(t) for t in _focus_contracts(r)) if p is not None]
    if pins:
        # Series/event-level specs would re-pick strikes as spot moves; exact contracts stay as requested.
        specs = base.get("instruments") or []
        kept = [i for i in specs if not _is_event_spec(i) or _is_exact_contract(i)]
        new = [p for p in pins if not any(_same_contract(p, k) for k in kept)]
        base["instruments"] = (kept + new)[:25]
    return base


def _is_exact_contract(spec: dict[str, Any]) -> bool:
    symbol = str(spec.get("symbol") or "")
    venue = spec.get("venue")
    if venue == Venue.KALSHI.value:
        return symbol.count("-") >= 2
    if venue == Venue.POLYMARKET.value:
        return "/" in symbol
    return venue == Venue.EX1024.value


def _same_contract(pin: dict[str, Any], spec: dict[str, Any]) -> bool:
    if pin.get("venue") != spec.get("venue"):
        return False
    a, b = str(pin.get("symbol") or ""), str(spec.get("symbol") or "")
    if pin.get("venue") == Venue.POLYMARKET.value:
        return a.split("/")[0] == b.split("/")[0]
    return a.upper() == b.upper()


def _pin(t: SettlementTerms) -> dict[str, Any] | None:
    if t.venue is Venue.KALSHI:
        return {"venue": "kalshi", "symbol": t.contract_id}
    if t.venue is Venue.EX1024:
        return {"venue": "1024ex", "symbol": t.contract_id, "network": (t.network or Network.MAINNET).value}
    if t.venue is Venue.POLYMARKET:
        slug = _polymarket_event_slug(t.settlement_source_url)
        return {"venue": "polymarket", "symbol": slug} if slug else None
    return None


def _is_event_spec(spec: dict[str, Any]) -> bool:
    venue, symbol = spec.get("venue"), spec.get("symbol")
    if not venue or not symbol:
        return False
    try:
        return parse_explicit_symbol(Venue(venue), str(symbol))[0] is InstrumentKind.EVENT_CONTRACT
    except ValueError:
        return False


def _rebuild_request(r: MarketGridResponse) -> dict[str, Any]:
    """Best reconstruction of the request from the response alone (no audit record available)."""
    req: dict[str, Any] = {"comparison": r.intent.comparison}
    if r.question:
        req["question"] = r.question
    assets = [a for a in r.intent.assets if a in ASSETS]
    if assets:
        req["assets"] = assets
    if r.intent.fields:
        req["fields"] = [f.value for f in r.intent.fields]
    if r.intent.decision_deadline:
        req["decision_deadline"] = iso(r.intent.decision_deadline)
    instruments: list[dict[str, Any]] = []
    for inst in r.instruments:
        if inst.kind is InstrumentKind.AGENT:
            instruments.append({"venue": "agentverse", "symbol": inst.venue_symbol})
        elif inst.requested_by.startswith("instruments[") and inst.kind not in (
            InstrumentKind.EVENT_CONTRACT,
            InstrumentKind.DATASET,
        ):
            symbol = f"{inst.asset}/USD" if inst.venue is Venue.CHAINLINK and inst.asset else inst.venue_symbol
            spec: dict[str, Any] = {"venue": inst.venue.value, "symbol": symbol}
            if inst.venue is Venue.EX1024 and inst.network:
                spec["network"] = inst.network.value
            instruments.append(spec)
    if instruments:
        req["instruments"] = _dedupe(instruments)[:25]
    venues = sorted({i.venue.value for i in r.instruments})
    if venues:
        req["source_allowlist"] = venues
    return req


def _dedupe(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items:
        if item not in out:
            out.append(item)
    return out
