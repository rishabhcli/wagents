"""MarketGrid pipeline: request → intent → instruments → data → analysis → narrative → response."""

from __future__ import annotations

import json
import re
import statistics
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from snowbank_core.audit import AuditLog
from snowbank_core.config import DataMode
from snowbank_core.hashing import content_hash
from snowbank_core.inference import find_numbers
from snowbank_core.logging import get_logger, log_event
from snowbank_core.marketdata import deribit, yahoo
from snowbank_core.runtime import RunContext, collect_numbers, run_grounded
from snowbank_core.schemas import DataStatus, Freshness, InferenceSource, Narrative, ResultStatus, RunMetadata
from snowbank_core.timeutil import iso, parse_timestamp

from marketgrid.adapters import depth, other, perps
from marketgrid.adapters import events as ev
from marketgrid.adapters.common import Collector
from marketgrid.analytics import Analysis, Analyzer
from marketgrid.prompts import (
    SettlementExtraction,
    extract_settlement_task,
    match_contracts_task,
    narrative_task,
    parse_request_task,
)
from marketgrid.registry import (
    ASSETS,
    BASE_ASSETS,
    VenueSymbol,
    assets_in_text,
    canonical_asset,
    event_id,
    parse_explicit_symbol,
    venues_in_text,
)
from marketgrid.schemas import (
    DEFAULT_FIELDS,
    InstrumentKind,
    MarketField,
    MarketGridRequest,
    MarketGridResponse,
    Network,
    ParsedIntent,
    SettlementTerms,
    SnapshotChange,
    Venue,
)
from marketgrid.settlement import build_terms, contract_prompt_input, representative_pairs

if TYPE_CHECKING:
    from marketgrid.prompts import ParsedRequest

F = MarketField
_LOG = get_logger("marketgrid.pipeline")
REFERENCE_FIELDS = {
    F.PRICE,
    F.MARK,
    F.ORACLE,
    F.FUNDING,
    F.OPEN_INTEREST,
    F.VOLUME,
    F.ORDER_BOOK,
    F.LIQUIDITY,
    F.VOLATILITY,
}
PUBLIC_VENUES = {
    Venue.COINBASE,
    Venue.KRAKEN,
    Venue.HYPERLIQUID,
    Venue.DERIBIT,
    Venue.YAHOO,
    Venue.EDGAR,
    Venue.COINGECKO,
    Venue.DEFILLAMA,
    Venue.FEAR_GREED,
}
CONTEXT_VENUES = {Venue.COINGECKO, Venue.DEFILLAMA, Venue.FEAR_GREED}
DEPTH_FIELDS = {F.FUNDAMENTALS, F.DERIVATIVES, F.HISTORY, F.MARKET_CONTEXT}
DEPTH_KEYWORDS = [
    (r"\b(option[s]?|deribit|dvol|iv|implied vol\w*|futures|term structure|basis|smile)\b", (F.DERIVATIVES,)),
    (
        r"\b(edgar|sec filings?|filings?|revenue|fundamentals?|eps|earnings|10-q|10-k|net income|net margin|profit margin)\b",
        (F.FUNDAMENTALS,),
    ),
    (r"\b(history|historical|beta|correlation|returns?|performance|s&p 500)\b", (F.HISTORY,)),
    (r"\b(coingecko|defillama|dominance|stablecoins?|depeg|fear (and|&) greed|market context)\b", (F.MARKET_CONTEXT,)),
]
KEYWORD_FIELDS: list[tuple[str, tuple[MarketField, ...]]] = [
    *DEPTH_KEYWORDS,
    (r"\bfunding\b", (F.FUNDING,)),
    (
        r"\b(odds|chances?|probabilit\w*|kalshi|polymarket|contracts?|settle\w*|resolv\w*|event)\b",
        (F.ODDS, F.SETTLEMENT_RULES),
    ),
    (r"\b(books?|depth|slippage|liquidity|liquid)\b", (F.ORDER_BOOK, F.LIQUIDITY)),
    (r"\b(vol|vols|volatility|realized)\b", (F.VOLATILITY,)),
    (r"\b(oracle|index|chainlink)\b", (F.ORACLE,)),
    (r"\b(open interest|oi)\b", (F.OPEN_INTEREST,)),
    (r"\bvolume\b", (F.VOLUME,)),
    (r"\bmark( price)?\b", (F.MARK,)),
    (r"\b(agents?|agentverse|uptime|response time)\b", (F.AGENT_INSIGHTS,)),
    (
        r"\b(prices?|quotes?|spot|24h|changes?|returns?|ranges?|52[- ]?week|week high|week low|day high|day low|"
        r"sources?|endpoints?|timestamps?)\b",
        (F.PRICE,),
    ),
]
_EQUITY_TOKEN_RE = re.compile(r"\^?[A-Z]{1,10}(?:[.-][A-Z])?")
_NON_TICKER_WORDS = frozenset({"USD", "USDT", "USDC", "EUR", "GBP", "UTC", "ET", "EST", "EDT", "API", "SEC", "ETF"})
# Fields that other fields need in order to be analysed.
FIELD_DEPENDENCIES: dict[MarketField, tuple[MarketField, ...]] = {
    F.ODDS: (F.VOLATILITY, F.SETTLEMENT_RULES),  # reference probability needs realized volatility
    F.LIQUIDITY: (F.ORDER_BOOK,),
}


class Pipeline:
    def __init__(self, request: MarketGridRequest, ctx: RunContext, audit: AuditLog | None, input_sha: str) -> None:
        self.req = request
        self.ctx = ctx
        self.audit = audit
        self.input_sha = input_sha
        self.as_of: datetime = request.as_of or ctx.clock.now()
        self.col = Collector(ctx, request, self.as_of)

    # =========================================================================================
    def run(self) -> MarketGridResponse:
        intent = self._intent()
        self.col.extras["assets"] = intent.assets
        fields = set(intent.fields)
        allowed = set(self.req.source_allowlist or list(Venue))
        self._parallel(self._reference_jobs(intent, fields, allowed))
        self._parallel(self._explicit_jobs(fields, allowed))
        spot = self._preliminary_spot()
        if fields & {F.ODDS, F.SETTLEMENT_RULES}:
            self._events(intent, allowed, spot)
        if F.AGENT_INSIGHTS in fields and Venue.AGENTVERSE in allowed:
            self._agents(intent)
        terms = self._settlement()
        comparisons = representative_pairs(terms, spot)
        analysis = Analyzer(self.col, terms, comparisons, self.ctx.gateway.reports, fields).run()
        changes, compared_to = self._changes(analysis, terms)
        narrative = (
            Narrative.for_chat() if self.ctx.chat else self._narrative(intent, analysis, terms, comparisons, changes)
        )
        return self._assemble(intent, analysis, terms, comparisons, narrative, changes, compared_to)

    # =========================================================================================
    # intent
    # =========================================================================================
    def _intent(self) -> ParsedIntent:
        req = self.req
        assets: list[str] = []
        for token in [*req.assets, *(i.asset for i in req.instruments if i.asset)]:
            sym = canonical_asset(token) or token.upper()
            if sym not in assets:
                assets.append(sym)
        for spec in req.instruments:
            if spec.venue and spec.symbol:
                _, a = parse_explicit_symbol(spec.venue, spec.symbol)
                if a and a not in assets:
                    assets.append(a)
        venues: list[Venue] = [s.venue for s in req.instruments if s.venue]
        fields = req.selected_fields() if req.fields else []
        deadline = req.decision_deadline
        window_start = req.window.start if req.window else None
        window_end = req.window.end if req.window else None
        strikes: list[float] = []
        hints: list[str] = [s.text for s in req.instruments if s.text]
        unsupported: list[str] = []
        notes: list[str] = []
        parsed_by = "structured_request"
        source: InferenceSource | None = None
        text_specs = [s.text for s in req.instruments if s.text and not (s.venue and s.symbol)]
        if req.question or text_specs:
            question = req.question or "; ".join(t for t in text_specs if t)
            # Keep the parse vocabulary compact on focused queries about other venues.
            advanced = bool(
                (set(venues_in_text(question)) | set(venues)) & PUBLIC_VENUES
                or (set(assets_in_text(question)) | set(assets)) - BASE_ASSETS
                or set(fields) & DEPTH_FIELDS
                or any(re.search(p, question, re.I) for p, _ in DEPTH_KEYWORDS)
            )
            task = parse_request_task(
                question,
                iso(self.as_of) or "",
                {
                    "stated_decision_deadline": iso(deadline),
                    "instrument_descriptions": text_specs,
                    "known_assets": sorted(ASSETS if advanced else BASE_ASSETS),
                    "known_venues": sorted(v.value for v in Venue if advanced or v not in PUBLIC_VENUES),
                    "allowed_fields": sorted(f.value for f in MarketField if advanced or f not in DEPTH_FIELDS),
                },
            )
            result = self.ctx.engine.run(task)
            source = result.source
            if result.output is not None:
                parsed_by = "model"
                self._merge_parse(result.output, question, assets, venues, fields, strikes, hints, unsupported, notes)
                if deadline is None and result.output.decision_deadline_iso:
                    d = parse_timestamp(result.output.decision_deadline_iso)
                    if d is not None and self.as_of - timedelta(hours=1) <= d <= self.as_of + timedelta(days=400):
                        deadline = d
                        notes.append(f"decision deadline read from the question: '{result.output.deadline_phrase}'")
                    elif d is not None:
                        notes.append(f"ignored model deadline {iso(d)}: outside the plausible range for as_of")
                if result.output.window_hours and window_start is None:
                    window_start = self.as_of - timedelta(hours=result.output.window_hours)
                    window_end = self.as_of
            else:
                parsed_by = "deterministic_fallback"
                for a in assets_in_text(question):
                    if a not in assets:
                        assets.append(a)
                for v in venues_in_text(question):
                    if v not in venues:
                        venues.append(v)
                if not req.fields:
                    lowered = question.lower()
                    for pattern, flds in KEYWORD_FIELDS:
                        if re.search(pattern, lowered):
                            fields.extend(f for f in flds if f not in fields)
                strikes.extend(strike_hints_from_text(question))
                for sym in re.findall(r"\$([A-Z]{1,10}(?:[.-][A-Z])?)\b", question):
                    canon = canonical_asset(sym) or sym
                    if canon not in _NON_TICKER_WORDS and canon not in assets:
                        assets.append(canon)
                if deadline is None:
                    found = deadline_from_text(question, self.as_of)
                    if found is not None:
                        deadline, phrase = found
                        notes.append(f"decision deadline read from the question by rule: '{phrase}'")
                notes.append(
                    "model parsing unavailable: assets, venues, fields, strikes and deadline were read with keyword "
                    "rules"
                )
            if advanced:
                for venue in venues_in_text(question):
                    if venue in PUBLIC_VENUES and venue not in venues:
                        venues.append(venue)
                if not req.fields:
                    for pattern, additions in DEPTH_KEYWORDS:
                        if re.search(pattern, question, re.I):
                            fields.extend(f for f in additions if f not in fields)
        if not req.fields:
            named = set(venues) | set(req.source_allowlist or [])
            if (
                req.question
                and re.search(r"\b(spot|price|quote)\b", req.question, re.I)
                and F.PRICE not in fields
                and set(fields) & {F.FUNDAMENTALS, F.MARKET_CONTEXT}
            ):
                fields.insert(0, F.PRICE)
            if not fields and named and named <= PUBLIC_VENUES:
                if named & {Venue.COINBASE, Venue.KRAKEN, Venue.HYPERLIQUID}:
                    fields.extend([F.PRICE, F.VOLUME, F.LIQUIDITY])
                if Venue.HYPERLIQUID in named:
                    fields.extend([F.FUNDING, F.OPEN_INTEREST, F.VOLATILITY])
                if Venue.YAHOO in named:
                    fields.extend([F.PRICE, F.VOLUME, F.VOLATILITY, F.HISTORY])
            if Venue.EDGAR in named:
                fields.append(F.FUNDAMENTALS)
            if Venue.DERIBIT in named:
                fields.append(F.DERIVATIVES)
            if named & CONTEXT_VENUES:
                fields.append(F.MARKET_CONTEXT)
        if not fields:
            if assets and all(a in yahoo.US_SYMBOLS for a in assets):
                fields = [F.PRICE, F.VOLUME, F.VOLATILITY, F.HISTORY]
                if any(a in yahoo.US_STOCKS for a in assets):
                    fields.append(F.FUNDAMENTALS)
            elif req.question or text_specs:
                # Conversational questions with no matching derivative/event keyword run focused quote/market checks
                # rather than pulling all 11 event/book/oracle fields unasked.
                fields = [F.PRICE, F.VOLUME, F.VOLATILITY]
            else:
                fields = list(DEFAULT_FIELDS)
        elif not req.fields and F.PRICE not in fields and set(fields) - {F.MARKET_CONTEXT, F.FUNDAMENTALS}:
            fields.insert(0, F.PRICE)  # price context is always included for a question-derived query
        for fld in list(fields):
            for dep in FIELD_DEPENDENCIES.get(fld, ()):
                if dep not in fields:
                    fields.append(dep)
                    notes.append(f"added '{dep.value}' because '{fld.value}' analysis depends on it")
        if req.source_allowlist:
            venues = [v for v in venues if v in req.source_allowlist] or list(req.source_allowlist)
        return ParsedIntent(
            assets=assets,
            venues=venues,
            fields=list(dict.fromkeys(fields)),
            comparison=req.comparison,
            decision_deadline=deadline,
            window_start=window_start,
            window_end=window_end,
            strike_hints=strikes,
            instrument_hints=hints,
            unsupported=unsupported,
            parsed_by=parsed_by,  # type: ignore[arg-type]
            inference_source=source,
            notes=notes,
        )

    def _merge_parse(
        self,
        out: ParsedRequest,
        question: str,
        assets: list[str],
        venues: list[Venue],
        fields: list[MarketField],
        strikes: list[float],
        hints: list[str],
        unsupported: list[str],
        notes: list[str],
    ) -> None:
        for a in out.assets:
            sym = canonical_asset(a)
            if sym and sym not in assets:
                assets.append(sym)
            elif sym is None:
                tok = a.strip().upper()
                if self.ctx.chat and _EQUITY_TOKEN_RE.fullmatch(tok) and tok not in _NON_TICKER_WORDS:
                    if tok not in assets:
                        assets.append(tok)
                else:
                    notes.append(f"model proposed unknown asset '{a}'; ignored")
        for v in out.venues:
            try:
                venue = Venue(v.lower())
            except ValueError:
                notes.append(f"model proposed unknown venue '{v}'; ignored")
                continue
            if venue not in venues:
                venues.append(venue)
        if not self.req.fields:
            for f in out.fields:
                try:
                    fld = MarketField(f)
                except ValueError:
                    continue
                if fld not in fields:
                    fields.append(fld)
        written = {round(v, 6) for _, v, _ in find_numbers(question)} | {
            round(v * m, 6)
            for _, v, suf in find_numbers(question)
            for m in ((1e3,) if suf == "k" else (1e6,) if suf == "m" else (1.0,))
        }
        for k in out.strike_hints:
            if round(k, 6) in written:
                strikes.append(k)
            else:
                notes.append(f"model strike hint {k} does not appear in the question; ignored")
        for h in out.instruments:
            hints.append(h.phrase)
            if h.asset and canonical_asset(h.asset) and canonical_asset(h.asset) not in assets:
                assets.append(canonical_asset(h.asset))  # type: ignore[arg-type]
        for item in out.unsupported:
            if _FEED_QUALITY.search(item) and not _ADVICE.search(item):
                # Feed trust is exactly what the snapshot measures; the model sometimes files it as out of scope.
                notes.append(
                    f"'{item.split(' — ')[0].strip()}' is answered by per-value confidence, stale/conflict/"
                    "non-comparable flags and the evidence verdict"
                )
            else:
                unsupported.append(item)

    # =========================================================================================
    # data collection
    # =========================================================================================
    def _parallel(self, jobs: list[tuple[str, Callable[[], None]]]) -> None:
        if not jobs:
            return

        def safe(label: str, job: Callable[[], None]) -> None:
            try:
                job()
            except Exception as exc:  # an adapter bug must not sink the whole snapshot
                log_event(_LOG, 40, "adapter error", job=label, error=f"{type(exc).__name__}: {exc}")
                self.ctx.notice("warning", "adapter_error", f"{label} failed: {type(exc).__name__}: {exc}")

        with ThreadPoolExecutor(max_workers=6) as pool:
            for future in [pool.submit(safe, label, job) for label, job in jobs]:
                future.result()

    def _reference_jobs(
        self, intent: ParsedIntent, fields: set[MarketField], allowed: set[Venue]
    ) -> list[tuple[str, Callable[[], None]]]:
        jobs: list[tuple[str, Callable[[], None]]] = []
        named = set(intent.venues)
        if F.MARKET_CONTEXT in fields:
            for venue in sorted(allowed & (named & CONTEXT_VENUES or CONTEXT_VENUES)):
                jobs.append((venue.value, partial(depth.market_context, self.col, venue)))
        ref_fields = fields & (REFERENCE_FIELDS | {F.DERIVATIVES, F.HISTORY, F.FUNDAMENTALS})
        if not ref_fields and not (fields & {F.ODDS, F.SETTLEMENT_RULES}):
            return jobs
        price_fields = ref_fields | {F.PRICE}
        for asset in intent.assets:
            info = ASSETS.get(asset)
            if info is None:
                if (
                    Venue.YAHOO in allowed
                    and (Venue.YAHOO in named or (self.ctx.chat and not named))
                    and _EQUITY_TOKEN_RE.fullmatch(asset)
                    and ref_fields - {F.FUNDAMENTALS}
                ):
                    jobs.append((f"Yahoo {asset}", partial(depth.equity, self.col, asset, fields)))
                    continue
                self.col.register(
                    VenueSymbol(Venue.YAHOO, InstrumentKind.DATASET, None, asset, asset, "USD", f"unknown:{asset}"),
                    status="unresolved",
                    resolution="deterministic_rule",
                    requested_by=f"asset {asset}",
                    note=f"{asset} is not in MarketGrid's instrument registry",
                )
                self.ctx.notice("warning", "unknown_asset", f"{asset} is not in MarketGrid's instrument registry")
                continue
            why = f"asset {asset}"
            crypto = info.asset_class == "crypto"
            if not crypto:
                if (
                    asset in yahoo.US_STOCKS
                    and Venue.HYPERLIQUID in allowed
                    and (Venue.HYPERLIQUID in named or not named)
                    and ref_fields - {F.FUNDAMENTALS, F.HISTORY}
                ):
                    jobs.append((f"Hyperliquid xyz {asset}", partial(depth.hyperliquid, self.col, asset, price_fields)))
                if Venue.EDGAR in allowed and asset not in yahoo.US_FUNDS and F.FUNDAMENTALS in fields:
                    jobs.append((f"SEC {asset}", partial(depth.issuer, self.col, asset)))
                if Venue.YAHOO in allowed and ref_fields - {F.FUNDAMENTALS}:
                    jobs.append((f"Yahoo {asset}", partial(depth.equity, self.col, asset, fields)))
            else:
                # Broad snapshots include independent USD references. A venue-specific question
                # adds those feeds when requested, without expanding every event lookup.
                public = allowed & PUBLIC_VENUES
                if named and not self.req.source_allowlist:
                    public &= named
                if F.HISTORY in fields and Venue.HYPERLIQUID in allowed:
                    public.add(Venue.HYPERLIQUID)
                if F.DERIVATIVES in fields and Venue.DERIBIT in allowed:
                    public.add(Venue.DERIBIT)
                for v in sorted(public & {Venue.COINBASE, Venue.KRAKEN}):
                    jobs.append((f"{v} {asset}", partial(depth.spot, self.col, asset, price_fields, v)))
                if Venue.HYPERLIQUID in public:
                    jobs.append((f"Hyperliquid {asset}", partial(depth.hyperliquid, self.col, asset, price_fields)))
                if Venue.DERIBIT in public and asset in deribit.DVOL_CURRENCIES:
                    jobs.append(
                        (
                            f"Deribit {asset}",
                            partial(
                                depth.derivatives,
                                self.col,
                                asset,
                                price_fields,
                                intent.decision_deadline or intent.window_end,
                                intent.strike_hints,
                            ),
                        )
                    )
            if not ref_fields - {F.FUNDAMENTALS, F.HISTORY, F.DERIVATIVES} and not fields & {
                F.ODDS,
                F.SETTLEMENT_RULES,
            }:
                continue
            # Support every registered US listing when Glasser is specifically requested. Keep
            # ordinary single-venue requests and broad stock screens out of the paid path.
            explicit_glasser = Venue.GLASSER in named or Venue.GLASSER in (self.req.source_allowlist or [])
            if (
                not crypto
                and Venue.GLASSER in allowed
                and (
                    explicit_glasser
                    or (asset in {"NVDA", "AAPL", "AMD"} and (not named or named & {Venue.RIVERBIT, Venue.EX1024}))
                )
            ):
                jobs.append((f"glasser {asset}", partial(other.glasser_reference, self.col, asset, why)))
            if named and named <= PUBLIC_VENUES and not self.req.source_allowlist:
                continue
            if not crypto and asset not in {"NVDA", "AAPL", "AMD"} and not named & {Venue.RIVERBIT, Venue.EX1024}:
                continue
            if Venue.RIVERBIT in allowed:
                jobs.append((f"riverbit {asset}", partial(perps.riverbit_perp, self.col, asset, price_fields, why)))
            if Venue.EX1024 in allowed:
                for net in (Network.MAINNET, Network.TESTNET):
                    jobs.append(
                        (
                            f"1024ex {net.value} {asset}",
                            partial(perps.ex1024_perp, self.col, asset, net, price_fields, why),
                        )
                    )
            if crypto and Venue.BINANCE in allowed:
                jobs.append((f"binance {asset}", partial(perps.binance_spot, self.col, asset, price_fields, why)))
            if crypto and Venue.OKX in allowed:
                jobs.append((f"okx {asset}", partial(perps.okx_perp, self.col, asset, price_fields, why)))
            if crypto and Venue.CHAINLINK in allowed and (F.ORACLE in fields or F.PRICE in fields):
                jobs.append((f"chainlink {asset}", partial(perps.chainlink_oracle, self.col, asset, price_fields, why)))
        return jobs

    def _explicit_jobs(self, fields: set[MarketField], allowed: set[Venue]) -> list[tuple[str, Callable[[], None]]]:
        jobs: list[tuple[str, Callable[[], None]]] = []
        pf = (fields & REFERENCE_FIELDS) | {F.PRICE}
        for i, spec in enumerate(self.req.instruments):
            if not (spec.venue and spec.symbol):
                continue
            if spec.venue not in allowed:
                self.ctx.notice(
                    "warning",
                    "instrument_not_allowed",
                    f"instruments[{i}] uses {spec.venue.value}, which is outside source_allowlist",
                )
                continue
            why = f"instruments[{i}]"
            kind, asset = parse_explicit_symbol(spec.venue, spec.symbol)
            asset = asset or (canonical_asset(spec.asset) if spec.asset else None)
            v, s = spec.venue, spec.symbol.strip()
            if kind is InstrumentKind.EVENT_CONTRACT:
                continue  # handled with event discovery
            if v in PUBLIC_VENUES and (asset or v in CONTEXT_VENUES):
                continue  # requested once in _reference_jobs, including symbol-only requests
            if v is Venue.AGENTVERSE:
                jobs.append((f"agentverse {s}", partial(other.agentverse_insights, self.col, s, why)))
            elif asset is None:
                self._unresolved(v, s, kind, None, why, f"symbol '{s}' maps to no known asset")
            elif v is Venue.RIVERBIT:
                jobs.append((f"riverbit {asset}", partial(perps.riverbit_perp, self.col, asset, pf, why)))
            elif v is Venue.EX1024:
                net = spec.network or Network.MAINNET
                jobs.append((f"1024ex {asset}", partial(perps.ex1024_perp, self.col, asset, net, pf, why)))
            elif v is Venue.BINANCE:
                jobs.append((f"binance {asset}", partial(perps.binance_spot, self.col, asset, pf, why)))
            elif v is Venue.OKX:
                jobs.append((f"okx {asset}", partial(perps.okx_perp, self.col, asset, pf, why)))
            elif v is Venue.CHAINLINK:
                jobs.append((f"chainlink {asset}", partial(perps.chainlink_oracle, self.col, asset, pf, why)))

        return jobs

    def _preliminary_spot(self) -> dict[str, float]:
        out: dict[str, float] = {}
        values: dict[str, list[float]] = {}
        for o in self.col.observations.values():
            if (
                o.symbol.asset
                and o.value
                and o.network is not Network.TESTNET
                and o.freshness is Freshness.FRESH
                and o.field in ("last_price", "mark_price", "index_price", "oracle_price")
                and o.kind is not InstrumentKind.DATASET
            ):
                values.setdefault(o.symbol.asset, []).append(o.value)
        for asset, vals in values.items():
            out[asset] = statistics.median(vals)
        return out

    # -- events --------------------------------------------------------------------------------
    def _events(self, intent: ParsedIntent, allowed: set[Venue], spot: dict[str, float]) -> None:
        n = self.req.max_event_contracts_per_venue
        deadline = intent.decision_deadline

        def anchor(asset: str | None) -> float | None:
            """Strike selection centres on a strike the buyer named, else on the spot reference."""
            if intent.strike_hints and len(intent.assets) <= 1:
                return intent.strike_hints[0]
            return spot.get(asset or "")

        jobs: list[tuple[str, Callable[[], None]]] = []
        for i, spec in enumerate(self.req.instruments):
            if not (spec.venue and spec.symbol) or spec.venue not in allowed:
                continue
            kind, asset = parse_explicit_symbol(spec.venue, spec.symbol)
            if kind is not InstrumentKind.EVENT_CONTRACT:
                continue
            why = f"instruments[{i}]"
            s = spec.symbol.strip()
            if spec.venue is Venue.KALSHI:
                # SERIES (KXBTCD) → nearest expiry; SERIES-EVENT (KXBTCD-26DEC1817) → that event's strikes;
                # SERIES-EVENT-STRIKE → that market.
                event_cands: list[ev.Candidate] = []
                if s.count("-") == 1:
                    event_cands = [
                        c
                        for c in ev.kalshi_series_candidates(self.col, s.split("-")[0].upper())
                        if str(c.raw.get("event_ticker", "")).upper() == s.upper()
                    ]
                if event_cands:
                    chosen = ev.nearest_strikes(event_cands, anchor(asset), n)
                    jobs.extend(
                        (
                            f"kalshi {c.contract_id}",
                            partial(ev.collect_kalshi, self.col, c, why, "explicit_request"),
                        )
                        for c in chosen
                    )
                elif "-" in s:
                    cand = ev.kalshi_market_candidate(self.col, s)
                    if cand is not None:
                        jobs.append(
                            (f"kalshi {s}", partial(ev.collect_kalshi, self.col, cand, why, "explicit_request"))
                        )
                    else:
                        self._unresolved(spec.venue, s, kind, asset, why, f"Kalshi market {s} could not be fetched")
                else:
                    cands = ev.kalshi_series_candidates(self.col, s.upper())
                    expiry = ev.choose_expiry(cands, deadline, self.as_of)
                    chosen = ev.nearest_strikes([c for c in cands if c.close_time == expiry], anchor(asset), n)
                    jobs.extend(
                        (
                            f"kalshi {c.contract_id}",
                            partial(ev.collect_kalshi, self.col, c, why, "explicit_request"),
                        )
                        for c in chosen
                    )
            elif spec.venue is Venue.POLYMARKET:
                # "event-slug" → strikes nearest the anchor; "event-slug/market-slug" → that one market.
                event_slug, _, market_slug = s.partition("/")
                cands = ev.polymarket_event_candidates(self.col, event_slug, asset) if not event_slug.isdigit() else []
                if market_slug:
                    cands = [c for c in cands if str(c.raw.get("slug", "")) == market_slug]
                chosen = ev.nearest_strikes(cands, anchor(asset), n)
                if not chosen:
                    self._unresolved(spec.venue, s, kind, asset, why, f"Polymarket event '{s}' has no open markets")
                jobs.extend(
                    (
                        f"polymarket {c.contract_id}",
                        partial(ev.collect_polymarket, self.col, c, why, "explicit_request"),
                    )
                    for c in chosen
                )
            elif spec.venue is Venue.EX1024:
                net = spec.network or Network.MAINNET
                cand = ev.Candidate(Venue.EX1024, net, s, s, None, None, asset or None, {})
                jobs.append((f"1024ex {s}", partial(ev.collect_ex1024_market, self.col, cand, why, "explicit_request")))
        explicit_event_venues = {
            s.venue
            for s in self.req.instruments
            if s.venue and s.symbol and parse_explicit_symbol(s.venue, s.symbol)[0] is InstrumentKind.EVENT_CONTRACT
        }
        event_venues = {Venue.KALSHI, Venue.POLYMARKET, Venue.EX1024}
        named = set(intent.venues) & event_venues
        if named:
            # The buyer named event venues: discovery stays on those instead of adding every venue's contracts.
            dropped = sorted(v.value for v in (allowed & event_venues) - named)
            allowed = allowed - (event_venues - named)
            if dropped:
                self.ctx.notice(
                    "info",
                    "discovery_scope",
                    f"event discovery limited to the venues named in the request; not searched: {', '.join(dropped)}",
                )
        for asset in intent.assets:
            info = ASSETS.get(asset)
            if info is None:
                continue
            why = f"asset {asset} (event discovery)"
            if Venue.KALSHI in allowed and Venue.KALSHI not in explicit_event_venues:
                for series in info.kalshi_series:
                    cands = ev.kalshi_series_candidates(self.col, series)
                    expiry = ev.choose_expiry(cands, deadline, self.as_of)
                    chosen = ev.nearest_strikes([c for c in cands if c.close_time == expiry], anchor(asset), n)
                    jobs.extend(
                        (f"kalshi {c.contract_id}", partial(ev.collect_kalshi, self.col, c, why)) for c in chosen
                    )
            if Venue.POLYMARKET in allowed and Venue.POLYMARKET not in explicit_event_venues and info.polymarket_name:
                pm_anchor = deadline or self.as_of
                pm_cands: list[ev.Candidate] = []
                for offset in (0, 1):
                    slug = ev.polymarket_daily_slug(asset, pm_anchor + timedelta(days=offset))
                    if slug:
                        found = [
                            c
                            for c in ev.polymarket_event_candidates(self.col, slug, asset)
                            if c.close_time is None or c.close_time >= pm_anchor - timedelta(minutes=1)
                        ]
                        if found:
                            pm_cands = found
                            break
                chosen = ev.nearest_strikes(pm_cands, anchor(asset), n)
                jobs.extend(
                    (f"polymarket {c.contract_id}", partial(ev.collect_polymarket, self.col, c, why)) for c in chosen
                )
            if Venue.EX1024 in allowed and Venue.EX1024 not in explicit_event_venues:
                cands = []
                for net in (Network.MAINNET, Network.TESTNET):
                    cands.extend(ev.ex1024_search_candidates(self.col, net, info.name))
                resolution = "model_validated" if self.col.extras.get("match_by_model") else "deterministic_rule"
                for c in self._match(cands, intent, asset, n):
                    resolution = "model_validated" if self.col.extras.get("match_by_model") else "deterministic_rule"
                    jobs.append(
                        (
                            f"1024ex {c.contract_id}",
                            partial(ev.collect_ex1024_market, self.col, c, why, resolution),
                        )
                    )
        self._parallel(jobs)

    def _match(self, cands: list[ev.Candidate], intent: ParsedIntent, asset: str, n: int) -> list[ev.Candidate]:
        if not cands:
            return []
        for c in cands:
            c.asset = asset
        listing = [
            {
                "candidate_id": f"{c.network.value if c.network else ''}:{c.contract_id}",
                "venue": "1024ex",
                "network": c.network.value if c.network else None,
                "title": c.title,
                "closes": iso(c.close_time),
            }
            for c in sorted(cands, key=lambda c: (c.network.value if c.network else "", c.contract_id))
        ]
        need = {
            "question": self.req.question,
            "asset": asset,
            "decision_deadline": iso(intent.decision_deadline),
            "as_of": iso(self.as_of),
            "instrument_hints": intent.instrument_hints,
        }
        result = self.ctx.engine.run(match_contracts_task(need, listing, n))
        by_id = {f"{c.network.value if c.network else ''}:{c.contract_id}": c for c in cands}
        if result.output is not None:
            self.col.extras["match_by_model"] = True
            picked = []
            for m in result.output.matches:
                if m.candidate_id in by_id and by_id[m.candidate_id] not in picked:
                    picked.append(by_id[m.candidate_id])
                else:
                    self.ctx.notice(
                        "info", "model_match_rejected", f"model proposed unknown contract id '{m.candidate_id}'"
                    )
            return picked[:n]
        keywords = ("price", "above", "below", "up or down", "all time high", "hit", "$")
        ranked = sorted(
            (c for c in cands if any(k in c.title.lower() for k in keywords)),
            key=lambda c: (c.close_time or datetime.max.replace(tzinfo=self.as_of.tzinfo), c.contract_id),
        )
        if ranked:
            self.ctx.notice(
                "info",
                "contract_match_fallback",
                "1024EX contracts were matched by keyword rules because model matching was unavailable",
            )
        return ranked[:n]

    def _agents(self, intent: ParsedIntent) -> None:
        explicit = [s for s in self.req.instruments if s.venue is Venue.AGENTVERSE and s.symbol]
        if explicit:
            return  # explicit addresses were fetched with the reference jobs
        text = self.req.question or " ".join(intent.assets) or "market data"
        terms = " ".join(a for a in intent.assets) or "crypto"
        listing, agents = other.agentverse_search(self.col, f"{terms} price data", limit=5)
        ranked = sorted(agents, key=lambda a: (-(a.get("total_interactions") or 0), a.get("address", "")))[:3]
        for a in ranked:
            if a.get("address"):
                other.agentverse_listing(self.col, listing, a, f"agent search '{terms} price data'")
        jobs: list[tuple[str, Callable[[], None]]] = [
            (
                f"agentverse {a.get('address')}",
                partial(
                    other.agentverse_insights,
                    self.col,
                    str(a.get("address")),
                    f"agent search '{terms} price data'",
                    a.get("name"),
                ),
            )
            for a in ranked
            if a.get("address")
        ]
        if not ranked:
            self.ctx.notice("info", "no_agents_found", f"Agentverse search for '{text[:60]}' returned no agents")
        self._parallel(jobs)

    def _unresolved(
        self, venue: Venue, symbol: str, kind: InstrumentKind, asset: str | None, why: str, reason: str
    ) -> None:
        """Record an explicitly requested instrument that could not be resolved, so it is listed, not dropped."""
        ident = event_id(venue, symbol) if kind is InstrumentKind.EVENT_CONTRACT else f"{venue.value}:{symbol}"
        sym = VenueSymbol(venue, kind, None, symbol, asset, None, ident)
        self.col.register(sym, status="unavailable", resolution="explicit_request", requested_by=why, note=reason)
        self.ctx.notice("warning", "unresolved_instrument", f"{why}: {reason}", related=[ident])

    # -- settlement ----------------------------------------------------------------------------
    def _settlement(self) -> list[SettlementTerms]:
        contracts = sorted(self.col.contracts.values(), key=lambda c: c.instrument_id)
        if not contracts:
            return []
        groups: dict[str, list[Any]] = {}
        for c in contracts:
            key = c.group_key or c.instrument_id
            if c.venue is Venue.KALSHI and c.structured.get("close_time"):
                key = f"{c.group_key}:{c.structured.get('close_time')}"
            groups.setdefault(key, []).append(c)
        reps = {key: members[0] for key, members in groups.items()}
        results: dict[str, Any] = {}

        def extract(key: str) -> None:
            c = reps[key]
            results[key] = self.ctx.engine.run(extract_settlement_task(contract_prompt_input(c)))

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(extract, sorted(reps)))
        terms: list[SettlementTerms] = []
        for key, members in sorted(groups.items()):
            res = results.get(key)
            extraction: SettlementExtraction | None = res.output if res is not None else None
            source = res.source if res is not None else None
            for c in members:
                ext = extraction
                if ext is not None and c is not reps[key]:
                    # Sibling contract in the same event: rules differ only by strike, which comes from venue fields.
                    # The payout sentence and strike passages name the representative's strike, so they are
                    # dropped and the sibling's condition is assembled from its own venue fields.
                    ext = ext.model_copy(
                        update={
                            "quotes": [q for q in ext.quotes if q.field not in ("strike", "outcome_condition")],
                            "strike": None,
                            "strike_upper": None,
                        }
                    )
                t = build_terms(c, ext, source)
                if c is not reps[key] and extraction is not None:
                    t.consistency_checks.append(
                        f"settlement terms read from sibling {reps[key].contract_id}; strike from venue fields"
                    )
                terms.append(t)
        if any(r is not None and r.output is None for r in results.values()):
            self.ctx.notice(
                "warning",
                "settlement_extraction_unavailable",
                "model extraction of settlement rules was unavailable for some contracts; venue structured "
                "fields are reported and the rule text is included verbatim",
            )
        return terms

    # =========================================================================================
    # changes, narrative, assembly
    # =========================================================================================
    def _fingerprint(self) -> str:
        r = self.req
        return content_hash(
            {
                "q": r.question,
                "assets": sorted(r.assets),
                "inst": [i.model_dump(mode="json") for i in r.instruments],
                "fields": sorted(f.value for f in r.fields) if r.fields else None,
                "allow": sorted(v.value for v in r.source_allowlist) if r.source_allowlist else None,
            }
        )

    def _previous(self) -> dict[str, Any] | None:
        if not self.req.compare_to or self.audit is None:
            return None
        if self.req.compare_to != "last":
            return self.audit.load(self.req.compare_to)
        mine = self._fingerprint()
        for entry in self.audit.recent(50):
            rec = self.audit.load(entry["request_id"])
            if not rec:
                continue
            try:
                prev_req = MarketGridRequest.model_validate(rec["request"])
            except ValueError as exc:  # old or foreign records are skipped
                log_event(_LOG, 20, "skipping audit record", request_id=entry.get("request_id"), error=str(exc)[:200])
                continue
            if Pipeline(prev_req, self.ctx, None, "")._fingerprint() == mine:
                return rec
        return None

    def _changes(self, analysis: Analysis, terms: list[SettlementTerms]) -> tuple[list[SnapshotChange], str | None]:
        rec = self._previous()
        if self.req.compare_to and rec is None:
            self.ctx.notice(
                "info", "no_previous_snapshot", f"no earlier snapshot found for compare_to='{self.req.compare_to}'"
            )
            return [], None
        if rec is None:
            return [], None
        prev = rec.get("response") or {}
        changes: list[SnapshotChange] = []
        prev_obs = {o["id"]: o for o in prev.get("snapshot", [])}
        for oid, o in sorted(self.col.observations.items()):
            p = prev_obs.get(oid)
            if p is None or p.get("value") == o.value:
                continue
            bps = None
            if p.get("value") and o.value is not None and "price" in o.field:
                bps = round((o.value / p["value"] - 1) * 10_000, 3)
            changes.append(
                SnapshotChange(
                    key=oid, kind="value", previous=str(p.get("value")), current=str(o.value), change_bps=bps
                )
            )
        prev_flags = {f["id"] for f in prev.get("flags", [])}
        cur_flags = {f.id for f in analysis.flags}
        changes += [
            SnapshotChange(key=f, kind="flag_added", previous=None, current=f) for f in sorted(cur_flags - prev_flags)
        ]
        changes += [
            SnapshotChange(key=f, kind="flag_removed", previous=f, current=None) for f in sorted(prev_flags - cur_flags)
        ]
        prev_inst = {i["id"] for i in prev.get("instruments", []) if i.get("status") == "resolved"}
        cur_inst = {i.id for i in self.col.instruments.values() if i.status == "resolved"}
        changes += [
            SnapshotChange(key=i, kind="instrument_added", previous=None, current=i)
            for i in sorted(cur_inst - prev_inst)
        ]
        changes += [
            SnapshotChange(key=i, kind="instrument_removed", previous=i, current=None)
            for i in sorted(prev_inst - cur_inst)
        ]
        prev_terms = {t["instrument_id"]: t for t in prev.get("settlement", [])}
        for t in terms:
            p = prev_terms.get(t.instrument_id)
            if p and (
                p.get("rules_sha256") != t.rules_sha256
                or p.get("settlement_time") != (iso(t.settlement_time) if t.settlement_time else None)
            ):
                changes.append(
                    SnapshotChange(
                        key=t.instrument_id,
                        kind="settlement",
                        previous=p.get("settlement_time"),
                        current=iso(t.settlement_time),
                    )
                )
        changes.sort(key=lambda c: (c.kind != "value", -(abs(c.change_bps) if c.change_bps else 0), c.key))
        return changes[:60], rec.get("request_id")

    def _facts(
        self,
        intent: ParsedIntent,
        a: Analysis,
        terms: list[SettlementTerms],
        comps: list[Any],
        changes: list[SnapshotChange],
    ) -> dict[str, Any]:
        def rnd(x: float | None, d: int = 4) -> float | None:
            return None if x is None else round(x, d)

        key_metrics = [
            d
            for d in a.derived
            if d.name
            in (
                "bid/ask spread",
                "mark premium to own index/oracle",
                "mark basis to cross-venue consensus",
                "annualised funding rate",
                "oracle deviation from consensus",
                "seconds since last oracle update",
                "implied probability (mid)",
                "driftless lognormal reference probability",
                "market mid minus lognormal reference",
            )
            or d.name.endswith("realized volatility")
            or d in self.col.metrics
        ]
        return {
            "question": self.req.question,
            "as_of": iso(self.as_of),
            "decision_deadline": iso(intent.decision_deadline),
            "consensus": [
                {
                    "asset": g.asset,
                    "measure": g.measure,
                    "value": rnd(g.consensus, 2 if "price" in g.measure else 6),
                    "dispersion_bps": rnd(g.dispersion_bps, 2),
                    "entries": [
                        {
                            "venue": e.venue.value,
                            "network": e.network.value if e.network else None,
                            "field": e.field,
                            "value": rnd(e.value, 6),
                            **(
                                {"apr_pct": rnd(e.value * 100, 3)}
                                if g.units == "fraction per year" and e.value is not None
                                else {}
                            ),
                            "deviation_bps": rnd(e.deviation_bps, 1),
                            "status": e.status,
                        }
                        for e in g.entries
                    ],
                    **(
                        {"consensus_apr_pct": rnd(g.consensus * 100, 3)}
                        if g.units == "fraction per year" and g.consensus is not None
                        else {}
                    ),
                }
                for g in a.comparisons
            ],
            "agents": [
                {
                    "agent": inst.title,
                    "address": inst.venue_symbol,
                    "metrics": {
                        o.field: rnd(o.value, 4)
                        for o in sorted(self.col.observations.values(), key=lambda o: o.field)
                        if o.instrument_id == inst.id and o.value is not None
                    },
                    "derived": {
                        d.name: rnd(d.value, 4)
                        for d in a.derived
                        if inst.id in d.instrument_ids and d.value is not None
                    },
                    "listing": {
                        k: v
                        for k, v in (self.col.extras.get("agent_listing", {}).get(inst.id) or {}).items()
                        if k in ("status", "unresponsive", "last_updated")
                    },
                }
                for inst in sorted(self.col.instruments.values(), key=lambda i: i.id)
                if inst.kind is InstrumentKind.AGENT and inst.status == "resolved"
            ],
            **(
                {
                    "additional_data": [
                        {
                            "id": o.id,
                            "value": o.value,
                            "units": o.units,
                            "freshness": o.freshness.value,
                            "note": o.provenance.note,
                        }
                        for o in sorted(self.col.observations.values(), key=lambda o: o.id)
                        if o.venue in PUBLIC_VENUES and o.value is not None
                    ][:80]
                }
                if any(o.venue in PUBLIC_VENUES for o in self.col.observations.values())
                else {}
            ),
            "metrics": [
                {
                    "id": d.id,
                    "name": d.name,
                    "value": rnd(d.value, 6),
                    "units": d.units,
                    **({"note": d.note} if d in self.col.metrics and d.note else {}),
                }
                for d in key_metrics
            ],
            "flags": [
                {"kind": f.kind, "message": f.message}
                for f in a.flags
                if f.kind not in ("fallback_data", "synthetic_data", "unavailable_source")
            ],
            "unavailable": sorted({f.subject_ids[0].split(":")[0] for f in a.flags if f.kind == "unavailable_source"}),
            "anomalies": [{"kind": x.kind, "description": x.description} for x in a.anomalies],
            "event_contracts": [
                {
                    "venue": t.venue.value,
                    "contract": t.contract_id,
                    "title": t.title,
                    "strike": t.strike,
                    "comparison": t.comparison,
                    "settlement_source": t.settlement_source,
                    "settlement_time": iso(t.settlement_time),
                    "averaging_window_seconds": t.averaging_window_seconds,
                    "yes_mid": rnd(a.event_metrics.get(t.instrument_id, {}).get("yes_mid")),
                    "reference_prob": rnd(a.event_metrics.get(t.instrument_id, {}).get("reference_prob")),
                    "ambiguities": t.ambiguities[:3],
                }
                for t in terms
            ],
            "settlement_comparisons": [
                {"contracts": c.contract_ids, "verdict": c.verdict, "differences": c.differences[:4]} for c in comps
            ],
            "evidence": {
                "sufficient": a.evidence.sufficient if a.evidence else False,
                "missing": a.evidence.missing if a.evidence else [],
                "weak": a.evidence.weak if a.evidence else [],
            },
            "changes": [
                {"key": c.key, "kind": c.kind, "previous": c.previous, "current": c.current, "change_bps": c.change_bps}
                for c in changes[:15]
            ],
            "unsupported_requests": intent.unsupported,
        }

    def _narrative(
        self,
        intent: ParsedIntent,
        a: Analysis,
        terms: list[SettlementTerms],
        comps: list[Any],
        changes: list[SnapshotChange],
    ) -> Narrative:
        facts = self._facts(intent, a, terms, comps, changes)
        numbers = [
            *collect_numbers(facts),
            *embedded_numbers(facts),
            self.req.reference_notional_usd,
            self.req.event_notional_usd,
            float(self.req.volatility_lookback_hours),
        ]
        grounded = run_grounded(
            self.ctx.engine,
            lambda feedback: narrative_task(facts, feedback),
            lambda n: [mask_names(t) for t in (n.headline, n.summary, n.what_changed, *n.caveats)],
            numbers,
        )
        self.col.extras["narrative_parts"] = grounded.output
        out = grounded.output
        if out is not None and grounded.narrative.text is not None:
            # Grounding ran on masked text (venue names such as 1024EX contain digits); release the real text.
            real = "\n\n".join(t for t in (out.headline, out.summary, out.what_changed, *out.caveats) if t)
            return grounded.narrative.model_copy(update={"text": real})
        return grounded.narrative

    def _assemble(
        self,
        intent: ParsedIntent,
        a: Analysis,
        terms: list[SettlementTerms],
        comps: list[Any],
        narrative: Narrative,
        changes: list[SnapshotChange],
        compared_to: str | None,
    ) -> MarketGridResponse:
        ctx = self.ctx
        if ctx.settings.data_mode is DataMode.FIXTURE:
            captured = sorted({r.retrieved_at for r in ctx.gateway.reports if r.retrieved_at})
            span = f"{iso(captured[0])} … {iso(captured[-1])}" if captured else "n/a"
            ctx.notice(
                "info",
                "fixture_data",
                f"data mode 'fixture': every value was replayed from recorded fixtures "
                f"captured {span}; nothing here is live",
            )
        if any(o.network is Network.TESTNET for o in self.col.observations.values()):
            ctx.notice(
                "info",
                "testnet_venues",
                "testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus",
            )
        for note in self.col.extras.get("unavailable_notes", []):
            ctx.notice("info", "source_restriction", note)
        for asset, g in sorted(self.col.extras.get("glasser", {}).items()):
            if not g.get("paid_runs_enabled"):
                ctx.notice(
                    "info",
                    "glasser_paid_runs_disabled",
                    f"{asset}: Glasser quote endpoints {g.get('candidates')} need a paid run; runs are disabled "
                    "(SNOWBANK_GLASSER_ALLOW_RUNS != 1), so any Glasser price shown comes from a recorded run",
                )
        for u in intent.unsupported:
            ctx.notice("info", "unsupported_request", f"outside MarketGrid's scope: {u}")
        for note in intent.notes:
            ctx.notice("info", "intent_note", note)
        unavailable_calls = [c.task for c in ctx.engine.calls if c.source is InferenceSource.UNAVAILABLE]
        if unavailable_calls:
            ctx.notice(
                "warning",
                "inference_unavailable",
                f"model inference unavailable for {sorted(set(unavailable_calls))}; deterministic results are "
                "complete, language fields are empty or rule-based",
            )
        if narrative.grounding == "withheld":
            ctx.notice("warning", "narrative_withheld", narrative.note or "narrative withheld")
        evidence = a.evidence
        assert evidence is not None
        unavailable_sources = [r for r in ctx.gateway.reports if r.status is DataStatus.UNAVAILABLE]
        if not evidence.sufficient:
            status = ResultStatus.INSUFFICIENT_EVIDENCE
        elif unavailable_sources or unavailable_calls or narrative.grounding == "withheld" or evidence.weak:
            status = ResultStatus.PARTIAL
        else:
            status = ResultStatus.COMPLETE
        snapshot = sorted(self.col.observations.values(), key=lambda o: o.id)
        if self.req.detail == "summary":
            snapshot = [
                o for o in snapshot if o.field not in ("volume_24h", "total_volume", "liquidity", "open_interest")
            ]
        return MarketGridResponse(
            status=status,
            detail=self.req.detail,
            question=self.req.question,
            intent=intent,
            instruments=sorted(self.col.instruments.values(), key=lambda i: i.id),
            snapshot=snapshot,
            comparisons=a.comparisons,
            derived=a.derived,
            flags=a.flags,
            settlement=sorted(terms, key=lambda t: t.instrument_id),
            settlement_comparisons=comps,
            anomalies=a.anomalies,
            invalidation=a.invalidation,
            valid_until=a.valid_until,
            evidence=evidence,
            changes=changes,
            compared_to=compared_to,
            narrative=narrative,
            sources=sorted(ctx.gateway.reports, key=lambda r: (r.source, r.resource)),
            notices=sorted(ctx.notices, key=lambda n: (_LEVEL_RANK[n.level], n.code, n.message)),
            metadata=self._metadata(),
        )

    def _metadata(self) -> RunMetadata:
        """Run metadata with model calls in a stable order (extractions and matches run in parallel)."""
        meta = self.ctx.metadata(as_of=self.as_of, input_sha256=self.input_sha)
        parallel = ("marketgrid.extract_settlement", "marketgrid.match_contracts")
        meta.inference.calls.sort(
            key=lambda c: (_TASK_RANK.get(c.task, 9), c.input_sha256 if c.task in parallel else "")
        )
        return meta


_LEVEL_RANK = {"critical": 0, "warning": 1, "info": 2}
_TASK_RANK = {
    "marketgrid.parse_request": 0,
    "marketgrid.match_contracts": 1,
    "marketgrid.extract_settlement": 2,
    "marketgrid.narrative": 3,
}
_FEED_QUALITY = re.compile(
    r"\b(trust\w*|reliab\w*|usable as evidence|credib\w*|which feeds?|data quality|accura\w*|"
    r"(?:feed|data|quote|price) freshness|(?:flag|identify|check for|report|highlight) (?:any )?"
    r"(?:stale|conflicting) (?:feeds?|quotes?|prices?|data))\b",
    re.I,
)
_ADVICE = re.compile(r"\b(should i|buy|sell|long|short|advice|recommend\w*)\b", re.I)
_NAME_WITH_DIGITS = re.compile(r"(?i)\b1024\s*ex\b")
_STRIKE_RE = re.compile(
    r"(?i)(?:above|below|over|under|strike|at|>|<|>=|<=)\s*\$?\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(k|m)?\b"
    r"|\$\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(k|m)?\b"
)


_DEADLINE_RE = re.compile(
    r"\b(?:before|by|until|ahead of|no later than)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*"
    r"(et|est|edt|eastern|new york|utc|gmt|z)?\b",
    re.I,
)
_ZONES = {"et": "America/New_York", "est": "America/New_York", "edt": "America/New_York", "eastern": "America/New_York"}


def deadline_from_text(text: str, as_of: datetime) -> tuple[datetime, str] | None:
    """'before 4pm ET', 'by 16:30 UTC' -> the next such instant at or after as_of (keyword fallback only).

    A time without a zone is read as UTC; a 12-hour time needs am/pm. Tomorrow is used once today's time passed.
    """
    for m in _DEADLINE_RE.finditer(text):
        hour, minute, half, zone = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower(), m.group(4)
        if half:
            if not 1 <= hour <= 12:
                continue
            hour = hour % 12 + (12 if half == "pm" else 0)
        elif m.group(2) is None or hour > 23:
            continue  # "by 4" is too ambiguous without am/pm or minutes
        tz = ZoneInfo(_ZONES.get((zone or "").lower().replace("new york", "eastern"), "UTC"))
        local = as_of.astimezone(tz)
        candidate = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if candidate < local:
            candidate += timedelta(days=1)
        return candidate.astimezone(UTC), m.group(0).strip()
    return None


def strike_hints_from_text(text: str) -> list[float]:
    """Price thresholds written in a question ('above 45k', '$45,000'). Values below 1 are ignored."""
    out: list[float] = []
    for m in _STRIKE_RE.finditer(text):
        raw = m.group(1) or m.group(3)
        suffix = (m.group(2) or m.group(4) or "").lower()
        value = float(raw.replace(",", "")) * {"k": 1e3, "m": 1e6}.get(suffix, 1.0)
        if value >= 1 and value not in out:
            out.append(value)
    return out


_ZULU_TIME = re.compile(r"\b(\d{1,2}:\d{2}(?::\d{2})?)Z\b")


def mask_names(text: str | None) -> str | None:
    """Prepare prose for the number-grounding check: hide venue names that contain digits (1024EX) and spell
    clock times written as HH:MMZ as 'HH:MM UTC', which the shared grounding treats as a time, not a number."""
    if not text:
        return text
    return _ZULU_TIME.sub(r"\1 UTC", _NAME_WITH_DIGITS.sub("EXVENUE", text))


def embedded_numbers(obj: Any) -> list[float]:
    """Numbers written inside fact strings (flag messages, differences), which the model may quote."""
    out: list[float] = []
    if isinstance(obj, dict):
        # Observation identifiers encode the windows quoted in prose, e.g. dvol_30d
        # and market_cap_change_24h. Only use windows present in the supplied facts.
        if isinstance(obj.get("id"), str) and obj["id"].startswith("obs:"):
            field = obj["id"].rsplit(":", 1)[-1]
            out.extend(float(n) for n in re.findall(r"_(\d+)[hd](?=_|$)", field))
        for v in obj.values():
            out.extend(embedded_numbers(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(embedded_numbers(v))
    elif isinstance(obj, str):
        for _, value, suffix in find_numbers(mask_names(obj) or ""):
            out.append(value)
            if suffix == "%":
                out.append(value / 100)
    return out


def dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, default=str)
