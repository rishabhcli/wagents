"""Settlement-term resolution for binary contracts.

Precedence (each conflict is recorded as an ambiguity, never silently resolved):

* Kalshi: structured market fields (strike, strike type, expected expiration) are authoritative;
  the model supplies the reference index and averaging window from the rule text.
* Polymarket / 1024EX: the rule text is authoritative for the observation instant, index and strike
  (there are no structured strikes); structured ``endDate``/``resolutionTime`` is a fallback.
* Buyer-supplied ``terms`` override everything and are labelled ``user_override``.

Every model-extracted field must be backed by a verbatim quote found in the rule text; unsupported
fields are dropped and reported.
"""

from __future__ import annotations

from typing import Any

from snowbank_core.inference.grounding import normalize_text, quote_in_source
from snowbank_core.runtime import RunContext
from snowbank_core.timeutil import parse_timestamp

from positionforge.adapters.common import AdapterResult, normalize_underlying
from positionforge.prompts import TermsDraft, terms_task
from positionforge.schemas import ContractTerms, ContractTermsInput, InstrumentKind, TermQuote, Venue

_FIELD_ALIASES = {
    "settlement_time_utc": "settlement_time",
    "time": "settlement_time",
    "settlement_time": "settlement_time",
    "index": "reference_index",
    "source": "settlement_source",
}


def _canon(field: str) -> str:
    return _FIELD_ALIASES.get(field, field)


def _number_in_text(value: float, text: str) -> bool:
    norm = normalize_text(text).replace(",", "")
    candidates = {f"{value:.2f}", f"{value:g}", f"{value:.0f}", f"{int(value):d}" if value == int(value) else ""}
    if value >= 1000 and value == int(value):
        candidates.add(f"{int(value / 1000)}k")
    return any(c and c in norm for c in candidates)


def same_source(a: str | None, b: str | None) -> bool:
    """Loose equality for source names ('CF Benchmarks' vs 'CF Benchmarks BRTI (url)')."""
    if not a or not b:
        return False
    na, nb = normalize_text(a), normalize_text(b)
    return na in nb or nb in na


def _merge_source(s_src: str | None, m_src: str | None, structured_first: bool, ambiguities: list[str]) -> str | None:
    if s_src and m_src and not same_source(s_src, m_src):
        ambiguities.append(f"settlement_source: structured '{s_src}' vs rule text '{m_src}'")
    return (s_src or m_src) if structured_first else (m_src or s_src)


def merge_terms(
    venue: Venue,
    structured: ContractTerms | None,
    draft: TermsDraft | None,
    rule_text: str | None,
    user: ContractTermsInput | None,
    inference_source: str | None,
) -> ContractTerms:
    ambiguities: list[str] = []
    quotes: list[TermQuote] = []
    supported: set[str] = set()
    text = rule_text or ""
    if draft is not None:
        for q in draft.quotes:
            ok = bool(text) and quote_in_source(q.quote, text, min_chars=8)
            quotes.append(TermQuote(field=_canon(q.field), quote=q.quote[:400], verified=ok))
            if ok:
                supported.add(_canon(q.field))
        ambiguities.extend(f"model: {a}" for a in draft.ambiguities)

    def model_value(field: str, value: Any) -> Any:
        if draft is None or value is None:
            return None
        if field not in supported:
            ambiguities.append(f"model value for {field} ({value}) dropped: no verbatim supporting quote")
            return None
        if (
            field in {"strike", "strike_upper"}
            and isinstance(value, int | float)
            and not _number_in_text(float(value), text)
        ):
            ambiguities.append(f"model {field} {value} does not appear in the rule text; dropped")
            return None
        return value

    base = structured or ContractTerms(terms_source="structured_fields")
    m_under = normalize_underlying(model_value("underlying", draft.underlying if draft else None))
    m_index = model_value("reference_index", draft.reference_index if draft else None)
    m_source = model_value("settlement_source", draft.settlement_source if draft else None)
    m_comp = model_value("comparator", draft.comparator if draft else None)
    m_strike = model_value("strike", draft.strike if draft else None)
    m_upper = model_value("strike_upper", draft.strike_upper if draft else None)
    m_time = parse_timestamp(model_value("settlement_time", draft.settlement_time_utc if draft else None))
    m_window = model_value("averaging_window_seconds", draft.averaging_window_seconds if draft else None)
    m_early = draft.early_close_possible if draft else None

    structured_first = venue is Venue.KALSHI

    def choose(name: str, s_val: Any, m_val: Any, *, tol: float | None = None) -> Any:
        if s_val is not None and m_val is not None:
            differs = (
                abs(float(s_val) - float(m_val)) > tol
                if tol is not None and isinstance(s_val, int | float)
                else (s_val != m_val)
            )
            if differs:
                ambiguities.append(f"{name}: structured value {s_val} vs rule-text value {m_val}")
        if structured_first:
            return s_val if s_val is not None else m_val
        return m_val if m_val is not None else s_val

    s_time = base.settlement_time
    if s_time is not None and m_time is not None and abs((s_time - m_time).total_seconds()) > 60:
        ambiguities.append(f"settlement_time: structured {s_time.isoformat()} vs rule text {m_time.isoformat()}")
    settle = (s_time or m_time) if structured_first else (m_time or s_time)

    merged = ContractTerms(
        underlying=choose("underlying", base.underlying, m_under),
        reference_index=m_index or base.reference_index,
        settlement_source=_merge_source(base.settlement_source, m_source, structured_first, ambiguities),
        comparator=choose("comparator", base.comparator, m_comp),
        strike=choose("strike", base.strike, m_strike, tol=0.011),
        strike_upper=choose("strike_upper", base.strike_upper, m_upper, tol=0.011),
        settlement_time=settle,
        averaging_window_seconds=m_window if m_window is not None else base.averaging_window_seconds,
        resolution_mechanism=base.resolution_mechanism,
        payout_per_contract=base.payout_per_contract,
        early_close_possible=base.early_close_possible if base.early_close_possible is not None else m_early,
        ambiguities=ambiguities,
        quotes=quotes,
        terms_source=("structured+model" if draft is not None else "structured_fields"),
        inference_source=inference_source,
    )
    if merged.settlement_time is None:
        merged.ambiguities.append("no settlement time could be established")
    if merged.comparator in {"above", "above_or_equal", "below", "below_or_equal"} and merged.strike is None:
        merged.ambiguities.append("price comparator without an established strike")

    if user is not None:
        overrides = user.model_dump(exclude_none=True)
        for key, value in overrides.items():
            current = getattr(merged, key, None)
            if current is not None and current != value and key != "payout_per_contract":
                merged.ambiguities.append(f"buyer override {key}={value} replaces venue-derived {current}")
            setattr(merged, key, value)
        merged.terms_source = "user_override"
    return merged


def resolve_terms(ctx: RunContext, result: AdapterResult, user: ContractTermsInput | None) -> ContractTerms | None:
    snap = result.snapshot
    if snap.kind is not InstrumentKind.BINARY:
        return snap.terms
    draft: TermsDraft | None = None
    source: str | None = None
    if result.rule_text:
        structured = (
            result.structured_terms.model_dump(mode="json", exclude_none=True) if result.structured_terms else {}
        )
        structured.pop("terms_source", None)
        structured.pop("ambiguities", None)
        structured.pop("quotes", None)
        res = ctx.engine.run(
            terms_task(venue=snap.venue.value, symbol=snap.symbol, rule_text=result.rule_text, structured=structured)
        )
        draft = res.output
        source = res.source.value
        if res.output is None:
            ctx.notice(
                "warning",
                "terms_extraction_unavailable",
                f"{snap.id}: settlement terms from structured venue fields only ({res.record.error})",
                [snap.id],
            )
    return merge_terms(snap.venue, result.structured_terms, draft, result.rule_text, user, source)
