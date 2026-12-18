"""Settlement-rule interpretation and comparison.

Venue structured fields (Kalshi strikes and settlement sources, Polymarket end dates and item
titles, 1024EX end/resolution times) are the primary record. A model extraction can add source,
time, averaging window and condition, but each model-supplied field is accepted only when a
verbatim quote supporting it occurs in the published rule text. Disagreements become ambiguities.
"""

from __future__ import annotations

from datetime import datetime
from itertools import combinations
from typing import Any

from snowbank_core.hashing import sha256_hex
from snowbank_core.inference import find_numbers, quote_in_source, ungrounded_numbers
from snowbank_core.schemas import InferenceSource
from snowbank_core.timeutil import iso, parse_timestamp

from marketgrid.adapters.common import EventContract, num
from marketgrid.prompts import SettlementExtraction
from marketgrid.registry import canonical_source
from marketgrid.schemas import SettlementComparison, SettlementTerms, VerifiedQuote

TIME_TOLERANCE_S = 300.0
STRIKE_TICK = 0.01


def contract_prompt_input(c: EventContract) -> dict[str, Any]:
    """Mode-invariant description of a contract for the extraction task."""
    return {
        "venue": c.venue.value,
        "contract_id": c.contract_id,
        "title": c.title,
        "rules_text": c.rules_text,
        "structured_fields": {k: v for k, v in sorted(c.structured.items()) if v not in (None, "", [])},
    }


def _structured(c: EventContract) -> dict[str, Any]:
    s = c.structured
    out: dict[str, Any] = {
        "comparison": None,
        "strike": None,
        "strike_upper": None,
        "source": None,
        "source_url": c.source_url,
        "time": None,
        "can_close_early": None,
    }
    if c.venue.value == "kalshi":
        stype = (s.get("strike_type") or "").lower()
        out["comparison"] = {
            "greater": "above",
            "greater_or_equal": "above",
            "less": "below",
            "less_or_equal": "below",
            "between": "between",
        }.get(stype)
        out["strike"] = num(s.get("floor_strike")) if stype != "less" else num(s.get("cap_strike"))
        out["strike_upper"] = num(s.get("cap_strike")) if stype == "between" else None
        sources = s.get("settlement_sources") or []
        if sources:
            out["source"] = sources[0].get("name")
            out["source_url"] = sources[0].get("url") or out["source_url"]
        out["time"] = parse_timestamp(s.get("close_time"))
        out["can_close_early"] = s.get("can_close_early")
    elif c.venue.value == "polymarket":
        out["comparison"] = "above" if (s.get("event_title") or "").lower().find("above") >= 0 else None
        out["strike"] = num(s.get("strike_from_title"))
        out["source"] = s.get("resolution_source") or None
        out["time"] = parse_timestamp(s.get("end_date"))
    elif c.venue.value == "1024ex":
        out["time"] = parse_timestamp(s.get("end_time"))
        labels = [str(x).lower() for x in s.get("outcome_labels") or []]
        if labels and set(labels) <= {"up", "down"}:
            out["comparison"] = "up_or_down"
    return out


def build_terms(
    c: EventContract,
    extraction: SettlementExtraction | None,
    source: InferenceSource | None,
) -> SettlementTerms:
    st = _structured(c)
    rules = c.rules_text or ""
    quotes: list[VerifiedQuote] = []
    ambiguities: list[str] = []
    checks: list[str] = []
    verified_fields: set[str] = set()
    if extraction is not None:
        for q in extraction.quotes:
            ok = quote_in_source(q.text, rules, min_chars=8)
            quotes.append(VerifiedQuote(field=q.field, text=q.text, verified=ok))
            if ok:
                verified_fields.add(q.field)
        ambiguities.extend(extraction.ambiguities)
        unverified = sorted({q.field for q in quotes if not q.verified} - verified_fields)
        if unverified:
            ambiguities.append(
                "model passages for " + ", ".join(unverified) + " were not found verbatim in the rules; "
                "those model readings are not used"
            )

    def model(field_name: str, value: Any) -> Any:
        return value if extraction is not None and field_name in verified_fields else None

    comparison = st["comparison"] or (extraction.comparison if extraction is not None else None)
    strike = st["strike"]
    m_strike = model("strike", extraction.strike if extraction else None)
    if strike is not None and m_strike is not None:
        if abs(strike - m_strike) > max(0.01, abs(strike) * 1e-6):
            ambiguities.append(f"rule text strike {m_strike} differs from venue strike field {strike}")
        else:
            checks.append(f"strike {strike} confirmed by rule text")
    if strike is None:
        strike = m_strike
    strike_upper = st["strike_upper"] or model("strike", extraction.strike_upper if extraction else None)

    source_name = st["source"]
    m_source = model("settlement_source", extraction.settlement_source if extraction else None)
    if source_name and m_source and canonical_source(source_name) != canonical_source(m_source):
        ambiguities.append(f"venue lists source '{source_name}' but the rules name '{m_source}'")
    elif source_name and m_source:
        checks.append(f"settlement source '{canonical_source(source_name)}' confirmed by rule text")
    source_name = source_name or m_source
    if not source_name:
        ambiguities.append("no settlement source could be established from venue fields or verbatim rule text")

    venue_time: datetime | None = st["time"]
    m_time = parse_timestamp(model("settlement_time", extraction.settlement_time_iso if extraction else None))
    settle_time = m_time or venue_time
    if m_time and venue_time:
        gap = abs((m_time - venue_time).total_seconds())
        if gap > TIME_TOLERANCE_S:
            ambiguities.append(
                f"rule-text observation time {iso(m_time)} differs from the venue close/end time {iso(venue_time)} "
                f"by {gap / 60:.0f} minutes"
            )
        else:
            checks.append(f"observation time {iso(m_time)} matches venue close/end time")
    if settle_time is None:
        ambiguities.append("settlement time is not stated in machine-readable form")

    window = model("averaging_window", extraction.averaging_window_seconds if extraction else None)
    condition = extraction.outcome_condition if extraction is not None else None
    if extraction is not None and "outcome_condition" not in verified_fields:
        condition = None
    if condition is not None:
        # The sentence is model prose: every number in it must come from the rules, the title or venue fields.
        corpus = " ".join([rules, c.title, *(str(v) for v in c.structured.values() if v is not None)])
        known = [value for _, value, _ in find_numbers(corpus)]
        invented = ungrounded_numbers(condition, known)
        if invented:
            ambiguities.append(
                "the model's payout sentence used numbers not found in the rules, title or venue fields "
                f"({', '.join(invented)}); a condition assembled from venue fields is shown instead"
            )
            condition = None
    if condition is None and comparison in ("above", "below") and strike is not None and settle_time is not None:
        window_text = f"the {window}-second average of " if window else ""
        condition = (
            f"Pays YES if {window_text}{canonical_source(source_name) or 'the settlement source'} at {iso(settle_time)} "
            f"is {comparison} {strike:,.2f} (assembled from venue fields; not model text)"
        )
    if st["can_close_early"]:
        ambiguities.append("the venue allows this market to close early")

    if extraction is None:
        extraction_label = "structured_only" if (st["strike"] or st["source"] or venue_time) else "unavailable"
    else:
        has_structured = any(st[k] is not None for k in ("strike", "source", "time"))
        extraction_label = "structured+model" if has_structured else "model_only"
    return SettlementTerms(
        contract_id=c.contract_id,
        instrument_id=c.instrument_id,
        venue=c.venue,
        network=c.network,
        title=c.title,
        underlying=c.asset or (extraction.underlying if extraction else None),
        comparison=comparison,  # type: ignore[arg-type]
        strike=strike,
        strike_upper=strike_upper,
        outcome_condition=condition,
        settlement_source=canonical_source(source_name) if source_name else None,
        settlement_source_url=st["source_url"],
        settlement_time=settle_time,
        averaging_window_seconds=window,
        close_time=c.close_time,
        can_close_early=st["can_close_early"],
        rules_text=rules or None,
        rules_sha256=sha256_hex(rules) if rules else None,
        quotes=quotes,
        ambiguities=sorted(set(ambiguities)),
        consistency_checks=checks,
        extraction=extraction_label,  # type: ignore[arg-type]
        inference_source=source,
        provenance=c.payload.provenance(raw_field="rules", document=c.source_url, note="contract rule text and fields"),
    )


def compare_terms(a: SettlementTerms, b: SettlementTerms) -> SettlementComparison:
    diffs: list[str] = []
    same_underlying = (a.underlying == b.underlying) if a.underlying and b.underlying else None
    if same_underlying is False:
        diffs.append(f"different underlyings ({a.underlying} vs {b.underlying})")
    sa, sb = canonical_source(a.settlement_source), canonical_source(b.settlement_source)
    same_source = (sa == sb) if sa and sb else None
    if same_source is False:
        diffs.append(f"settlement sources differ: {sa} vs {sb}")
    elif same_source is None:
        diffs.append("at least one settlement source is unknown")
    gap = None
    if a.settlement_time and b.settlement_time:
        gap = abs((a.settlement_time - b.settlement_time).total_seconds())
        if gap > TIME_TOLERANCE_S:
            diffs.append(
                f"observation times differ by {gap / 3600:.2f} h ({iso(a.settlement_time)} vs {iso(b.settlement_time)})"
            )
    else:
        diffs.append("at least one settlement time is unknown")
    same_window = None
    if a.averaging_window_seconds is not None or b.averaging_window_seconds is not None:
        same_window = a.averaging_window_seconds == b.averaging_window_seconds
        if not same_window:
            diffs.append(
                f"averaging windows differ: {a.averaging_window_seconds or 'single print'}s vs "
                f"{b.averaging_window_seconds or 'single print'}s"
            )
    strike_gap = abs(a.strike - b.strike) if a.strike is not None and b.strike is not None else None
    if strike_gap is not None and strike_gap > STRIKE_TICK + 1e-9:
        # Kalshi writes "above 43,999.99" for ">= 44,000": a one-cent gap is the same threshold.
        diffs.append(f"strikes differ by {strike_gap:,.2f}")
    if a.comparison and b.comparison and a.comparison != b.comparison:
        diffs.append(f"payoff conditions differ ({a.comparison} vs {b.comparison})")
    if same_underlying is False or (
        a.comparison and b.comparison and a.comparison != b.comparison and "up_or_down" in (a.comparison, b.comparison)
    ):
        verdict = "not_comparable"
    elif not diffs:
        verdict = "equivalent"
    else:
        verdict = "related_with_differences"
    return SettlementComparison(
        contract_ids=[a.instrument_id, b.instrument_id],
        same_underlying=same_underlying,
        same_source=same_source,
        sources=[sa, sb],
        settlement_time_gap_seconds=gap,
        same_averaging_window=same_window,
        strike_gap=strike_gap,
        verdict=verdict,  # type: ignore[arg-type]
        differences=diffs,
    )


def representative_pairs(terms: list[SettlementTerms], spot: dict[str, float]) -> list[SettlementComparison]:
    """Compare one representative contract per venue (strike nearest spot) across venues."""
    by_venue: dict[str, SettlementTerms] = {}
    for t in sorted(terms, key=lambda t: t.instrument_id):
        key = f"{t.venue.value}:{t.network.value if t.network else ''}"
        ref = spot.get(t.underlying or "")
        current = by_venue.get(key)
        if current is None:
            by_venue[key] = t
            continue
        if (
            ref is not None
            and t.strike is not None
            and (current.strike is None or abs(t.strike - ref) < abs(current.strike - ref))
        ):
            by_venue[key] = t
    reps = sorted(by_venue.values(), key=lambda t: t.instrument_id)
    return [
        compare_terms(a, b)
        for a, b in combinations(reps, 2)
        if a.underlying == b.underlying or not (a.underlying and b.underlying)
    ]
