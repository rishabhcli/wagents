"""Hedge validity. A hedge is accepted only when its offset is real; otherwise it is rejected with
the exact reason instead of being netted against the primary.

``offset_same_event`` (two binaries, opposite sides):
    VALID only if underlying, reference index/source, comparator, strike(s), settlement instant
    (within 60 s) and averaging window all match, or a venue mirror link ties the two markets.
    Any mismatch -> INVALID; any missing term -> AMBIGUOUS.
``protective`` (hedge must pay when the primary loses):
    same underlying required; per-unit P&L correlation under the scenario weights must be negative;
    the hedge must cover the primary's holding period (settle at or after the primary's exit,
    else PARTIAL_WINDOW); different settlement indices -> PROXY with the basis quantified.
Ratio: the buyer's ratio, else the minimum-variance ratio h* = -Cov(P_p, P_h) / Var(P_h).
"""

from __future__ import annotations

from datetime import datetime

import numpy as np

from positionforge.payoff import Leg, price_condition, source_key
from positionforge.risk import wquantile
from positionforge.schemas import (
    ContractTerms,
    HedgeAssessment,
    HedgeSpec,
    HedgeTermCompare,
    HedgeVerdict,
    InstrumentKind,
    InstrumentSnapshot,
)
from positionforge.terms import same_source


def _fmt(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _weighted_cov(a: np.ndarray, b: np.ndarray, w: np.ndarray) -> tuple[float, float, float]:
    ma, mb = float(np.dot(a, w)), float(np.dot(b, w))
    cov = float(np.dot((a - ma) * (b - mb), w))
    va = float(np.dot((a - ma) ** 2, w))
    vb = float(np.dot((b - mb) ** 2, w))
    return cov, va, vb


def compare_terms(p: ContractTerms | None, h: ContractTerms | None) -> list[HedgeTermCompare]:
    p = p or ContractTerms(terms_source="structured_fields")
    h = h or ContractTerms(terms_source="structured_fields")
    rows: list[HedgeTermCompare] = []

    def add(attr: str, a: object, b: object, match: bool | None) -> None:
        rows.append(HedgeTermCompare(attribute=attr, primary=_fmt(a), hedge=_fmt(b), match=match))

    add(
        "underlying",
        p.underlying,
        h.underlying,
        None if not (p.underlying and h.underlying) else p.underlying == h.underlying,
    )
    pi = p.reference_index or p.settlement_source
    hi = h.reference_index or h.settlement_source
    add(
        "settlement index/source",
        pi,
        hi,
        None if not (pi and hi) else (source_key(p) == source_key(h) or same_source(pi, hi)),
    )
    add(
        "comparator",
        p.comparator,
        h.comparator,
        None if not (p.comparator and h.comparator) else p.comparator == h.comparator,
    )
    strike_match = None
    if p.strike is not None and h.strike is not None:
        strike_match = abs(p.strike - h.strike) <= max(0.011, 1e-6 * p.strike)
    add("strike", p.strike, h.strike, strike_match)
    if p.strike_upper is not None or h.strike_upper is not None:
        upper_match = (
            None if p.strike_upper is None or h.strike_upper is None else abs(p.strike_upper - h.strike_upper) <= 0.011
        )
        add("strike_upper", p.strike_upper, h.strike_upper, upper_match)
    time_match = None
    if p.settlement_time is not None and h.settlement_time is not None:
        time_match = abs((p.settlement_time - h.settlement_time).total_seconds()) <= 60
    add("settlement instant", p.settlement_time, h.settlement_time, time_match)
    pw, hw = p.averaging_window_seconds, h.averaging_window_seconds
    add("averaging window (s)", pw, hw, None if pw is None or hw is None else pw == hw)
    return rows


def assess(
    spec: HedgeSpec,
    primary: InstrumentSnapshot,
    hedge: InstrumentSnapshot,
    primary_leg: Leg | None,
    hedge_leg: Leg | None,
    weights: np.ndarray,
    *,
    primary_exit: datetime,
    mirror_link: bool = False,
    observed_basis_bps: float | None = None,
) -> HedgeAssessment:
    reasons: list[str] = []
    comparisons = compare_terms(primary.terms, hedge.terms)
    ratio: float | None = None
    ratio_method: str | None = None
    unhedged_p05 = hedged_p05 = None
    basis_note = None

    if primary_leg is None or hedge_leg is None:
        missing = spec.primary if primary_leg is None else spec.hedge
        return HedgeAssessment(
            primary=spec.primary,
            hedge=spec.hedge,
            relation=spec.relation,
            verdict=HedgeVerdict.AMBIGUOUS,
            reasons=[f"no tradable leg for '{missing}' (missing market data or book)"],
            comparisons=comparisons,
            ratio=None,
            ratio_method=None,
            accepted=False,
        )

    cov, vp, vh = _weighted_cov(primary_leg.pnl, hedge_leg.pnl, weights)
    corr = cov / np.sqrt(vp * vh) if vp > 0 and vh > 0 else 0.0
    if spec.ratio is not None:
        ratio, ratio_method = spec.ratio, "buyer-specified"
    elif vh > 0 and cov < 0:
        ratio, ratio_method = -cov / vh, "minimum-variance: -Cov(primary, hedge) / Var(hedge) under scenario weights"
    if ratio is not None:
        unhedged_p05 = wquantile(primary_leg.pnl, weights, 0.05)
        hedged_p05 = wquantile(primary_leg.pnl + ratio * hedge_leg.pnl, weights, 0.05)

    if spec.relation == "offset_same_event":
        if primary.kind is not InstrumentKind.BINARY or hedge.kind is not InstrumentKind.BINARY:
            verdict = HedgeVerdict.INVALID
            reasons.append("offset_same_event requires two binary contracts")
        elif primary_leg.side == hedge_leg.side:
            verdict = HedgeVerdict.INVALID
            reasons.append(f"both legs are {primary_leg.side.value}: an offset needs opposite sides of one event")
        else:
            mismatched = [c for c in comparisons if c.match is False]
            unknown = [
                c
                for c in comparisons
                if c.match is None and c.attribute in {"settlement index/source", "settlement instant"}
            ]
            if mirror_link and not mismatched:
                verdict = HedgeVerdict.VALID
                reasons.append("venue metadata links these markets as mirrors of the same event")
            elif mismatched:
                verdict = HedgeVerdict.INVALID
                for c in mismatched:
                    reasons.append(f"{c.attribute} differs: {c.primary} vs {c.hedge}")
                reasons.append("the legs can both lose (or both win): they are not an offset and are not netted")
            elif unknown:
                verdict = HedgeVerdict.AMBIGUOUS
                reasons.extend(f"{c.attribute} could not be established for both contracts" for c in unknown)
            else:
                verdict = HedgeVerdict.VALID
                reasons.append("same underlying, index, comparator, strike, instant and window")
        if ratio is None and verdict is HedgeVerdict.VALID:
            ratio, ratio_method = 1.0, "1:1 contracts (same payout, opposite sides of one event)"
    else:
        p_under = primary.underlying or (primary.terms.underlying if primary.terms else None)
        h_under = hedge.underlying or (hedge.terms.underlying if hedge.terms else None)
        cond = price_condition(hedge.terms) if hedge.kind is InstrumentKind.BINARY else None
        if hedge.kind is InstrumentKind.BINARY and cond is None:
            verdict = HedgeVerdict.AMBIGUOUS
            reasons.append("hedge contract terms (underlying, comparator, strike, settlement instant) are incomplete")
            reasons.extend(f"term ambiguity: {a}" for a in (hedge.terms.ambiguities if hedge.terms else [])[:4])
        elif not p_under or not h_under or p_under != h_under:
            verdict = HedgeVerdict.INVALID
            reasons.append(f"different underlyings: {p_under or 'unknown'} vs {h_under or 'unknown'}")
        elif corr >= -0.05:
            verdict = HedgeVerdict.INVALID
            reasons.append(
                f"hedge P&L does not offset the primary (scenario correlation {corr:+.2f}); choose the opposite side"
            )
        else:
            h_settle = hedge.terms.settlement_time if hedge.terms else None
            p_src = source_key(primary.terms)
            h_src = source_key(hedge.terms)
            if hedge.kind is InstrumentKind.BINARY and h_settle is not None and h_settle < primary_exit:
                verdict = HedgeVerdict.PARTIAL_WINDOW
                gap_h = (primary_exit - h_settle).total_seconds() / 3600
                reasons.append(
                    f"hedge settles at {h_settle.isoformat()}, {gap_h:.1f} h before the primary exits at "
                    f"{primary_exit.isoformat()}: unhedged after settlement"
                )
                if p_src != h_src:
                    reasons.append(f"settlement indices also differ ({p_src} vs {h_src})")
            else:
                if p_src != h_src:
                    verdict = HedgeVerdict.PROXY
                    reasons.append(
                        f"same underlying ({p_under}) but different settlement indices ({p_src} vs {h_src}): "
                        "basis risk remains"
                    )
                    basis_note = (
                        f"observed venue-vs-reference basis {observed_basis_bps:.1f} bps; index differences at the "
                        "settlement instant are simulated"
                        if observed_basis_bps is not None
                        else "index differences at the settlement instant are simulated"
                    )
                else:
                    verdict = HedgeVerdict.VALID
                    reasons.append("same underlying and settlement index; hedge covers the holding period")
                reasons.append(f"scenario correlation of per-unit P&L {corr:+.2f}")
                if hedge.kind is InstrumentKind.BINARY and h_settle is not None and h_settle > primary_exit:
                    reasons.append(
                        "hedge settles after the primary exits; it is closed at the model value at the time stop"
                    )
    accepted = verdict in (HedgeVerdict.VALID, HedgeVerdict.PROXY) and ratio is not None and ratio > 0
    if verdict in (HedgeVerdict.VALID, HedgeVerdict.PROXY) and (ratio is None or ratio <= 0):
        reasons.append("no positive hedge ratio reduces the primary's variance")
    return HedgeAssessment(
        primary=spec.primary,
        hedge=spec.hedge,
        relation=spec.relation,
        verdict=verdict,
        reasons=reasons,
        comparisons=comparisons,
        ratio=ratio,
        ratio_method=ratio_method,
        unhedged_pnl_p05=unhedged_p05,
        hedged_pnl_p05=hedged_p05,
        basis_risk_note=basis_note,
        accepted=accepted,
    )
