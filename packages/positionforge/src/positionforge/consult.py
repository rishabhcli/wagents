"""Consultations with the sibling Snowbank agents before a run.

* ThesisLab: an event contract without a probability view gets a ThesisLab range. The conservative
  bound becomes the view, labelled ``ThesisLab forecast <id>``.
* MarketGrid: one pre-trade check over every traded instrument: stale or conflicting feeds, and
  settlement mismatches between hedge legs. Findings are recorded as ``pretrade_checks`` and shown
  on the review.

Payloads are plain JSON for the siblings' request schemas (``thesislab.v1``, ``marketgrid.v1``);
PositionForge never imports the sibling packages. A failed or timed-out consult leaves the request
unchanged and says what was skipped.
"""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import ValidationError
from snowbank_core.chat.types import ConsultRequest, ConsultResult
from snowbank_core.marketdata import yahoo

from positionforge.adapters import infer_kind
from positionforge.contracts import KALSHI_UNDERLYING, POLY_ASSETS, ContractHint, contract_hint
from positionforge.schemas import (
    InstrumentKind,
    InstrumentRef,
    PositionForgeRequest,
    PretradeCheck,
    ProbabilityView,
    ShareRange,
    Side,
    Venue,
    request_sha256,
)

THESISLAB_PREFIX = "thesislab:"
MARKETGRID_ID = "marketgrid:pretrade"
MG_SOURCE = "MarketGrid"
TL_SOURCE_PREFIX = "ThesisLab forecast"
# MarketGrid flag kinds that make a traded price untrustworthy before an order
BLOCKING_FLAGS = {
    "stale": "stale feed",
    "conflict": "conflict",
    "crossed_book": "crossed book",
    "future_timestamp": "timestamp",
}
MG_ASSETS = {"BTC", "ETH", "SOL", "HYPE", *yahoo.US_SYMBOLS}
TL_VENUE = {Venue.KALSHI: "kalshi", Venue.POLYMARKET: "polymarket"}


def _now(req: PositionForgeRequest) -> datetime:
    return req.as_of or datetime.now(UTC)


def _binaries_without_view(req: PositionForgeRequest) -> list[InstrumentRef]:
    viewed = {v.instrument_id for v in req.probability_views}
    return [r for r in req.instruments if r.tradable and r.id not in viewed and infer_kind(r) is InstrumentKind.BINARY]


# ---------------------------------------------------------------------------------------------
# ThesisLab
# ---------------------------------------------------------------------------------------------
def _iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat().replace("+00:00", "Z")


def thesislab_payload(req: PositionForgeRequest, ref: InstrumentRef) -> dict[str, Any] | None:
    """A thesislab.v1 request for one event contract, or None when its terms cannot be read."""
    as_of = _now(req)
    hint = contract_hint(ref, default_year=as_of.year)
    if hint is None or hint.settlement_time is None or hint.settlement_time <= as_of:
        return None
    resolution = hint.settlement_time
    venue_name = "Kalshi" if hint.venue == "kalshi" else "Polymarket"
    market = {"venue": TL_VENUE[ref.venue], "market_id": hint.market_id} if hint.market_id else None
    dd = req.horizon.decision_deadline
    if dd is not None and as_of <= dd <= resolution:
        deadline = dd
    else:
        deadline = min(resolution, max(as_of + timedelta(minutes=1), resolution - timedelta(minutes=30)))
    families = ["exchange", "prediction_markets", "historical_analogues"]
    if hint.is_threshold:
        word = "above" if hint.comparator == ">" else "below"
        strike = f"{hint.strike:,.2f}".rstrip("0").rstrip(".")
        source = hint.settlement_source or f"Binance {hint.observable}"
        target: dict[str, Any] = {
            "kind": "threshold",
            "description": (
                f"{source} is {word} {strike} USD at {_iso(resolution)} ({venue_name} {ref.symbol}); "
                f"Binance {hint.observable} is the observable proxy."
            ),
            "observable": {"source": "binance", "series": hint.observable, "transform": "level", "frequency": "hourly"},
            "comparator": hint.comparator,
            "threshold": hint.strike,
            "unit": "USD",
            "resolution_time": _iso(resolution),
            "resolution_source": f"{venue_name} settlement ({source}); Binance {hint.observable} as the observable proxy",
        }
        question = f"Will {hint.underlying} be {word} {strike} USD at {_iso(resolution)}, as {venue_name} {ref.symbol} resolves?"
    else:
        if market is None:
            return None
        target = {
            "kind": "binary_event",
            "description": f"{venue_name} market {hint.market_id} resolves YES (settles {_iso(resolution)}).",
            "resolution_time": _iso(resolution),
            "resolution_source": hint.settlement_source or f"{venue_name} market rules for {hint.market_id}",
        }
        question = f"Will {venue_name} market {hint.market_id} resolve YES by {_iso(resolution)}?"
    payload: dict[str, Any] = {
        "schema_version": "thesislab.v1",
        "question": question,
        "target": target,
        "context": {
            "asset": hint.underlying,
            "market": f"{venue_name} {ref.symbol}"[:120],
            "notes": "Consulted by PositionForge before sizing a portfolio; the conservative bound becomes its view.",
        },
        "decision_deadline": _iso(deadline),
        "sources": {"families": families, "markets": [market] if market else []},
        "options": {"interval_level": 0.9},
        "as_of": _iso(as_of),
    }
    if market is not None:
        payload["decision"] = {
            "market": market,
            "capital": req.capital,
            "currency": "USDC" if req.currency == "USDC" else "USD",
            "max_position_fraction": req.limits.max_position_pct,
            "fee_model": "kalshi" if ref.venue is Venue.KALSHI else "none",
        }
    return payload


def _direction(req: PositionForgeRequest, iid: str) -> int:
    """+1 bullish / -1 bearish / 0 unknown for the exposure an instrument expresses."""
    ref = next((r for r in req.instruments if r.id == iid), None)
    if ref is None:
        return 0
    sides = set(ref.allowed_sides or [])
    if infer_kind(ref) is InstrumentKind.PERPETUAL:
        if sides == {Side.LONG}:
            return 1
        if sides == {Side.SHORT}:
            return -1
    underlying = _underlying(ref)
    for pv in req.price_views:
        if underlying and pv.underlying.upper() == underlying and pv.expected_return:
            return 1 if pv.expected_return > 0 else -1
    return 0


def _underlying(ref: InstrumentRef) -> str | None:
    sym = ref.symbol.upper().removeprefix("XYZ:")
    if ref.venue in (
        Venue.HYPERLIQUID,
        Venue.RIVERBIT_TESTNET,
        Venue.BINANCE,
        Venue.EX1024_TESTNET,
        Venue.EX1024_MAINNET,
    ):
        base = re.split(r"[-/]|USDT$|USDC$|USD$", sym)[0]
        return base or None
    if ref.venue is Venue.KALSHI:
        return KALSHI_UNDERLYING.get(sym.split("-")[0].split("@")[0])
    if ref.venue is Venue.POLYMARKET:
        return next((u for name, (u, _) in POLY_ASSETS.items() if ref.symbol.lower().startswith(name)), None)
    return None


def edge_side(
    req: PositionForgeRequest, ref: InstrumentRef, hint: ContractHint | None, tl: dict[str, Any]
) -> Side | None:
    """Which side of the contract the portfolio's thesis profits from (YES or NO), if it can be told.

    A protective hedge leg is bought for protection, but its probability view also reweights the joint
    scenarios that size the primary, so its thesis side is the primary's direction: a long BTC perp is
    bullish, which is the YES side of an 'above' contract (NO of a 'below' one). Otherwise: the side the
    buyer allowed, then the direction of a price view, then ThesisLab's median against the market mid.
    """
    above = hint is None or hint.comparator != "<"

    def aligned(direction: int) -> Side:
        return Side.YES if (direction > 0) == above else Side.NO

    hedge = next((h for h in req.rules.hedges if h.hedge == ref.id), None)
    if hedge is not None:
        d = _direction(req, hedge.primary)
        if d:
            return aligned(d)
    sides = set(ref.allowed_sides or [])
    if sides == {Side.YES} or sides == {Side.NO}:
        return next(iter(sides))
    d = _direction(req, ref.id)
    if d:
        return aligned(d)
    prob = tl.get("probability") or {}
    mid = ((tl.get("market_comparison") or {}).get("market") or {}).get("mid")
    if mid is None:
        mid = (tl.get("forecast_record") or {}).get("market_probability_at_issue")
    if isinstance(mid, int | float) and isinstance(prob.get("median"), int | float):
        return Side.YES if prob["median"] > mid else Side.NO
    return None


def conservative_bound(lower: float, upper: float, side: Side | None) -> float:
    """The bound that shrinks the edge of the side being taken.

    Buying YES pays off when the probability is high, so its edge is smallest at the LOWER bound;
    a NO position (or a bearish thesis on an 'above' contract) is least attractive at the UPPER bound.
    With no side to go on, the bound nearer 0.5 is the less confident one and is used.
    """
    if side is Side.YES:
        return lower
    if side is Side.NO:
        return upper
    return lower if abs(lower - 0.5) < abs(upper - 0.5) else upper


# ---------------------------------------------------------------------------------------------
# MarketGrid
# ---------------------------------------------------------------------------------------------
def _mg_spec(ref: InstrumentRef) -> dict[str, Any] | None:
    sym = ref.symbol.strip()
    text = f"PositionForge instrument {ref.id}"
    if ref.venue is Venue.HYPERLIQUID:
        return {"venue": "hyperliquid", "network": "mainnet", "symbol": sym.upper().removesuffix("-PERP"), "text": text}
    if ref.venue is Venue.RIVERBIT_TESTNET:
        return {"venue": "riverbit", "network": "testnet", "symbol": sym.upper(), "text": text}
    if ref.venue in (Venue.EX1024_TESTNET, Venue.EX1024_MAINNET):
        net = "testnet" if ref.venue is Venue.EX1024_TESTNET else "mainnet"
        return {"venue": "1024ex", "network": net, "symbol": sym, "text": text}
    if ref.venue is Venue.KALSHI:
        # EVENT@STRIKE selectors are resolved by PositionForge's adapter; MarketGrid gets the event ticker
        ticker = sym.upper().split("@")[0]
        if re.fullmatch(r"[A-Z0-9]+(-[A-Z0-9.]+){0,3}", ticker):
            return {"venue": "kalshi", "symbol": ticker, "text": text}
        return None
    if ref.venue is Venue.POLYMARKET:
        return {"venue": "polymarket", "symbol": sym, "text": text}
    return None  # Binance references: MarketGrid adds them through the asset


def marketgrid_plan(req: PositionForgeRequest) -> tuple[dict[str, Any] | None, list[str]]:
    """(marketgrid.v1 payload, instrument id per instrument spec index)."""
    specs: list[dict[str, Any]] = []
    owners: list[str] = []
    assets: list[str] = []
    for ref in req.instruments:
        if not ref.tradable:
            continue
        spec = _mg_spec(ref)
        if spec is None:
            continue
        specs.append(spec)
        owners.append(ref.id)
        u = _underlying(ref)
        if u in MG_ASSETS and u not in assets:
            assets.append(u)
    if not specs:
        return None, []
    has_event = any(infer_kind(ref) is InstrumentKind.BINARY for ref in req.instruments)
    payload: dict[str, Any] = {
        "schema_version": "marketgrid.v1",
        "instruments": specs,
        "assets": assets,
        "fields": [
            "price",
            "mark",
            "oracle",
            "order_book",
            *(["odds", "settlement_rules"] if has_event else ["funding"]),
        ],
        "comparison": "cross_venue",
        "detail": "summary",
        "reference_notional_usd": min(max(req.capital * req.limits.max_position_pct, 1.0), 50_000_000.0),
        "event_notional_usd": min(max(req.capital * req.limits.max_position_pct, 1.0), 5_000_000.0),
        "max_event_contracts_per_venue": 1,
    }
    if all(s["venue"] == "hyperliquid" for s in specs):
        # A pre-trade check needs independent USD quotes even when every leg is on one exchange.
        venues = ["hyperliquid"]
        if any(asset in yahoo.US_STOCKS for asset in assets):
            venues.append("yahoo")
        if any(_underlying(r) not in yahoo.US_STOCKS for r in req.instruments if r.venue is Venue.HYPERLIQUID):
            venues.extend(["kraken", "coinbase", "deribit"])
        payload["source_allowlist"] = venues
    if req.horizon.decision_deadline is not None:
        payload["decision_deadline"] = _iso(req.horizon.decision_deadline)
    if req.as_of is not None:
        payload["as_of"] = _iso(req.as_of)
    return payload, owners


def _mg_owner_map(req: PositionForgeRequest, owners: list[str], mg: dict[str, Any]) -> dict[str, str]:
    """MarketGrid instrument id -> our instrument id (by request position, then by canonical id)."""
    refs = {r.id: r for r in req.instruments}
    canonical: dict[str, str] = {}
    for iid in owners:
        ref = refs[iid]
        sym = ref.symbol.strip()
        if ref.venue is Venue.HYPERLIQUID:
            canonical[f"{sym.upper().removeprefix('XYZ:').removesuffix('-PERP')}-USD:perp:hyperliquid"] = iid
        elif ref.venue is Venue.RIVERBIT_TESTNET:
            canonical[f"{sym.upper()}-USD:perp:riverbit-testnet"] = iid
        elif ref.venue in (Venue.EX1024_TESTNET, Venue.EX1024_MAINNET):
            net = "testnet" if ref.venue is Venue.EX1024_TESTNET else "mainnet"
            canonical[f"{sym}:perp:1024ex-{net}"] = iid
            canonical[f"event:1024ex-{net}:{sym}"] = iid
        elif ref.venue is Venue.KALSHI and "@" not in sym:
            canonical[f"event:kalshi:{sym.upper()}"] = iid
    out: dict[str, str] = {}
    for inst in mg.get("instruments") or []:
        if not isinstance(inst, dict):
            continue
        mg_id = str(inst.get("id") or "")
        m = re.fullmatch(r"instruments\[(\d+)\]", str(inst.get("requested_by") or ""))
        if m and int(m.group(1)) < len(owners):
            out[mg_id] = owners[int(m.group(1))]
        elif mg_id in canonical:
            out[mg_id] = canonical[mg_id]
    return out


def _subject_instrument(subject: str) -> str:
    if subject.startswith("obs:"):
        return subject[4:].rsplit(":", 1)[0]
    return subject


def _range_checks(
    req: PositionForgeRequest,
    mg: dict[str, Any],
    owner: dict[str, str],
    ref_id: str | None,
) -> list[PretradeCheck]:
    """Compare the requested single-leg stress notional to the buyer's dollar loss limit."""
    derived = {m["id"]: m for m in mg.get("derived") or [] if isinstance(m, dict) and isinstance(m.get("id"), str)}
    snapshot = {o["id"]: o for o in mg.get("snapshot") or [] if isinstance(o, dict) and isinstance(o.get("id"), str)}
    refs = {r.id: r for r in req.instruments}
    checks = []
    limit = req.capital * min(req.limits.max_drawdown_pct, req.limits.max_loss_per_position_pct or 1.0)
    for inst, iid in owner.items():
        ref = refs[iid]
        if infer_kind(ref) is not InstrumentKind.PERPETUAL or _underlying(ref) not in yahoo.US_STOCKS:
            continue
        lo = derived.get(f"glasser_day_low_pnl:{inst}", {})
        hi = derived.get(f"glasser_day_high_pnl:{inst}", {})
        if any(
            m.get("units") != "USD" or type(m.get("value")) not in (int, float) or not math.isfinite(m["value"])
            for m in (lo, hi)
        ):
            continue
        # Only carry prices linked to this exact mark and this asset's dated quote.
        asset = _underlying(ref)
        quote = f"obs:{asset}-USD:quote:glasser-anyapi"
        mark = snapshot.get(f"obs:{inst}:mark_price", {})
        if mark.get("freshness") != "fresh":
            continue
        low, high = (snapshot.get(f"{quote}:day_{key}", {}) for key in ("low", "high"))
        if any(
            m.get("inputs") != [f"obs:{inst}:mark_price", point.get("id")]
            or point.get("venue") != "glasser"
            or point.get("units") != "USD"
            or point.get("freshness") != "fresh"
            for m, point in ((lo, low), (hi, high))
        ):
            continue
        if low.get("source_timestamp") != high.get("source_timestamp") or lo["value"] > hi["value"]:
            continue
        try:
            status = low["provenance"]["data_status"]
            if any(point["provenance"]["data_status"] != status for point in (high, mark)):
                continue
            span = ShareRange.model_validate(
                {
                    "asset": asset,
                    "low": low.get("value"),
                    "high": high.get("value"),
                    "as_of": low.get("source_timestamp"),
                    "data_status": status,
                }
            )
        except (ValidationError, KeyError, TypeError):
            continue
        sides = set(ref.allowed_sides or [])
        if sides == {Side.LONG}:
            loss, side = -lo["value"], "long"
        elif sides == {Side.SHORT}:
            loss, side = hi["value"], "short"
        else:
            loss, side = max(-lo["value"], hi["value"]), "either side"
        loss = max(0.0, loss)
        checks.append(
            PretradeCheck(
                source=MG_SOURCE,
                severity="warning" if loss > limit else "info",
                share_range=span,
                instrument_ids=[iid],
                reference=ref_id,
                message=(
                    f"Glasser range: {iid} ({side}) · reference-size gross loss ${loss:,.2f} vs ${limit:,.2f} limit "
                    f"at the reported share extremes · {lo.get('note') or 'reference notional'}"
                )[:300],
            )
        )
    return checks


def marketgrid_checks(req: PositionForgeRequest, mg: dict[str, Any]) -> tuple[list[PretradeCheck], list[str]]:
    """Blocking MarketGrid findings on what we trade (and a clean record when there are none)."""
    _, owners = marketgrid_plan(req)
    owner = _mg_owner_map(req, owners, mg)
    ref_id = str((mg.get("metadata") or {}).get("request_id") or "")[:80] or None
    checks: list[PretradeCheck] = []
    for flag in mg.get("flags") or []:
        if not isinstance(flag, dict):
            continue
        tag = BLOCKING_FLAGS.get(str(flag.get("kind")))
        if tag is None or flag.get("severity") not in ("warning", "critical"):
            continue
        ours = sorted({owner[s] for s in map(_subject_instrument, flag.get("subject_ids") or []) if s in owner})
        if not ours:
            continue
        checks.append(
            PretradeCheck(
                source=MG_SOURCE,
                severity=flag["severity"],
                message=f"{tag}: {', '.join(ours)}: {flag.get('message') or ''}"[:300],
                instrument_ids=ours,
                reference=ref_id,
            )
        )
    by_mg = {v: k for k, v in owner.items()}
    for h in req.rules.hedges:
        a, b = by_mg.get(h.primary), by_mg.get(h.hedge)
        if a is None or b is None:
            continue
        for comp in mg.get("settlement_comparisons") or []:
            ids = set((comp or {}).get("contract_ids") or [])
            if {a, b} <= ids and comp.get("verdict") != "equivalent":
                diffs = "; ".join(str(d) for d in comp.get("differences") or []) or str(comp.get("verdict"))
                checks.append(
                    PretradeCheck(
                        source=MG_SOURCE,
                        severity="warning",
                        message=f"settlement: hedge {h.hedge} on {h.primary} settles differently: {diffs}"[:300],
                        instrument_ids=[h.primary, h.hedge],
                        reference=ref_id,
                    )
                )
    stress = _range_checks(req, mg, owner, ref_id)
    checks.extend(c for c in stress if c.severity == "warning")
    covered = sorted(set(owner.values()))
    missing = [iid for iid in owners if iid not in covered]
    lines: list[str] = []
    if checks:
        lines.append(f"MarketGrid flagged {len(checks)} issue(s) before trading: {checks[0].message}"[:300])
    else:
        note = f"; it could not resolve {', '.join(missing)}" if missing else ""
        checks.append(
            PretradeCheck(
                source=MG_SOURCE,
                severity="info",
                message=(
                    f"checked {', '.join(covered) or 'no instruments'}: no stale or conflicting feed and no settlement "
                    f"mismatch between hedge legs{note}"
                )[:300],
                instrument_ids=covered,
                reference=ref_id,
            )
        )
        lines.append(f"MarketGrid pre-trade check: no stale or conflicting feed, hedge legs settle alike{note}.")
    for check in stress:
        if check.severity == "info":
            checks.append(check)
        if not any(check.message in line for line in lines):
            lines.append(check.message)
    return checks[:12], lines


# ---------------------------------------------------------------------------------------------
# hooks
# ---------------------------------------------------------------------------------------------
def plan_consultations(req: PositionForgeRequest) -> list[ConsultRequest]:
    out: list[ConsultRequest] = []
    for ref in _binaries_without_view(req):
        payload = thesislab_payload(req, ref)
        if payload is None:
            continue
        out.append(
            ConsultRequest(
                id=f"{THESISLAB_PREFIX}{ref.id}",
                target="thesislab",
                purpose=f"probability for {ref.symbol} ({ref.id})"[:200],
                payload=payload,
                timeout_seconds=150,
            )
        )
    if not any(c.source == MG_SOURCE for c in req.pretrade_checks):
        mg, _ = marketgrid_plan(req)
        if mg is not None:
            out.append(
                ConsultRequest(
                    id=MARKETGRID_ID,
                    target="marketgrid",
                    purpose="pre-trade check: fresh, consistent feeds and matching hedge settlement",
                    payload=mg,
                    timeout_seconds=150,
                )
            )
    return out


def _tl_view(req: PositionForgeRequest, ref: InstrumentRef, tl: dict[str, Any]) -> tuple[ProbabilityView | None, str]:
    prob = tl.get("probability")
    if not isinstance(prob, dict):
        status = tl.get("status", "no range")
        return None, f"ThesisLab gave no probability range for {ref.symbol} ({status})"
    try:
        lower, upper = float(prob["lower"]), float(prob["upper"])
        level = float(prob.get("level") or 0.9)
    except (KeyError, TypeError, ValueError):
        return None, f"ThesisLab's answer for {ref.symbol} had no usable range"
    as_of = _now(req)
    hint = contract_hint(ref, default_year=as_of.year)
    side = edge_side(req, ref, hint, tl)
    p = conservative_bound(lower, upper, side)
    if not 0.0 < p < 1.0:
        return (
            None,
            f"ThesisLab's conservative bound for {ref.symbol} is {p:g}: certainty cannot be sized, so it was not used",
        )
    record = tl.get("forecast_record") or {}
    fid = str(record.get("forecast_id") or (tl.get("metadata") or {}).get("request_id") or "unknown")[:60]
    issued = record.get("issued_at") or (tl.get("metadata") or {}).get("as_of")
    try:
        view_as_of = datetime.fromisoformat(str(issued).replace("Z", "+00:00")) if issued else as_of
    except ValueError:
        view_as_of = as_of
    which = "lower" if p == lower else "upper"
    side_txt = f"the {side.value.upper()} side" if side else "no clear side (the less confident bound)"
    view = ProbabilityView(
        instrument_id=ref.id,
        probability=p,
        source=f"{TL_SOURCE_PREFIX} {fid}",
        as_of=view_as_of,
        note=f"ThesisLab {level:.0%} range {lower:g}-{upper:g}; {which} bound used: conservative for {side_txt}",
    )
    line = (
        f"Asked ThesisLab about {ref.symbol}: {lower:g}-{upper:g} ({level:.0%} range). Using {p:g}, the {which} "
        f"bound, conservative for {side_txt} (forecast {fid})."
    )
    return view, line


def apply_consultations(
    req: PositionForgeRequest, results: list[ConsultResult]
) -> tuple[PositionForgeRequest, list[str]]:
    lines: list[str] = []
    by_id = {r.id: r for r in results}
    views = list(req.probability_views)
    checks = list(req.pretrade_checks)
    for ref in _binaries_without_view(req):
        rid = f"{THESISLAB_PREFIX}{ref.id}"
        result = by_id.get(rid)
        fallback = (
            f"{ref.id} has no probability view, so it is priced from your price view or the market; "
            "reply with a probability to use your own"
        )
        if result is None:
            if thesislab_payload(req, ref) is None:
                lines.append(
                    f"ThesisLab not asked about {ref.symbol}: its settlement terms cannot be read from the symbol; {fallback}."
                )
            else:
                lines.append(f"ThesisLab was not consulted for {ref.symbol}; {fallback}.")
            continue
        if not result.ok or not isinstance(result.payload, dict):
            why = result.error or result.status
            lines.append(f"ThesisLab skipped for {ref.symbol} ({result.status}: {why})"[:200] + f"; {fallback}.")
            continue
        view, line = _tl_view(req, ref, result.payload)
        if view is None:
            lines.append(f"{line}; {fallback}.")
            continue
        views = [v for v in views if v.instrument_id != ref.id] + [view]
        lines.append(line)
    mg_result = by_id.get(MARKETGRID_ID)
    if mg_result is not None:
        if mg_result.ok and isinstance(mg_result.payload, dict):
            new_checks, mg_lines = marketgrid_checks(req, mg_result.payload)
            checks = [c for c in checks if c.source != MG_SOURCE] + new_checks
            lines.extend(mg_lines)
        else:
            why = mg_result.error or mg_result.status
            lines.append(
                f"MarketGrid pre-trade check skipped ({mg_result.status}: {why})"[:240] + "; no feed check recorded."
            )
    if views == list(req.probability_views) and checks == list(req.pretrade_checks):
        return req, lines
    try:
        updated = PositionForgeRequest.model_validate(
            {
                **req.model_dump(mode="json"),
                "probability_views": [v.model_dump(mode="json") for v in views],
                "pretrade_checks": [c.model_dump(mode="json") for c in checks[:12]],
                # Advisory inputs must not move the optimizer through its random seed.
                **(
                    {"rng_seed": int(request_sha256(req)[:8], 16)}
                    if req.rng_seed is None and any(c.share_range for c in checks)
                    else {}
                ),
            }
        )
    except ValidationError as exc:
        lines.append(
            f"Consultation results could not be applied ({exc.error_count()} validation errors); running without them."
        )
        return req, lines
    return updated, lines
