"""Pipeline stage 1: effective rules, instrument data, settlement terms and the scenario model."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

import numpy as np
from snowbank_core.config import InferenceMode
from snowbank_core.inference.grounding import quote_in_source
from snowbank_core.marketdata import calendar, stats, yahoo
from snowbank_core.marketdata.client import perp_closes
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import DataStatus
from snowbank_core.timeutil import parse_timestamp

from positionforge.adapters import infer_kind, load_instrument, public
from positionforge.adapters.binance import klines, realized_vol, reference_spot
from positionforge.adapters.common import BINANCE_SYMBOLS, AdapterResult, normalize_underlying, to_float
from positionforge.payoff import price_condition
from positionforge.prompts import ConstraintDraft, constraints_task
from positionforge.scenarios import (
    PriceCondition,
    ScenarioSet,
    UnderlyingSpec,
    ViewConstraint,
    apply_views,
    build_grid,
    calibrate_drift,
    simulate,
)
from positionforge.schemas import (
    Assumption,
    InstrumentKind,
    InstrumentRef,
    InstrumentSnapshot,
    Observed,
    PositionForgeRequest,
    RiskLimits,
    TradingRules,
    Venue,
)
from positionforge.terms import resolve_terms

MAX_SETTLEMENT_LOOKAHEAD = timedelta(days=60)
DEFAULT_VOL = 0.60


def _only_plan_instructions(text: str) -> bool:
    """Recognize only whole instructions already enforced by execution.submit=false."""
    parts = {" ".join(p.split()) for p in re.split(r"[.!;,\n]+", text.lower()) if p.strip()}
    return bool(parts) and parts <= {"plan only", "plan-only", "do not submit", "do not submit orders"}


@dataclass
class Effective:
    limits: RiskLimits
    rules: TradingRules
    allowed_venues: set[Venue]
    time_stop: datetime
    eval_end: datetime
    assumptions: list[Assumption] = field(default_factory=list)
    parsed: ConstraintDraft | None = None


def effective_rules(req: PositionForgeRequest, ctx: RunContext, as_of: datetime) -> Effective:
    limits = req.limits.model_copy()
    rules = req.rules.model_copy()
    venues = set(req.allowed_venues or [i.venue for i in req.instruments])
    assumptions: list[Assumption] = []
    time_stop = rules.time_stop or req.horizon.horizon_end
    parsed: ConstraintDraft | None = None
    if rules.constraints_text and (req.execution.submit or not _only_plan_instructions(rules.constraints_text)):
        tz = "America/New_York"
        local = as_of.astimezone(ZoneInfo(tz))
        res = ctx.engine.run(
            constraints_task(
                text=rules.constraints_text,
                as_of_iso=as_of.isoformat(),
                as_of_weekday=local.strftime("%A"),
                timezone=tz,
            )
        )
        parsed = res.output
        if parsed is None:
            ctx.notice(
                "warning", "constraints_not_parsed", f"free-text constraints were not applied: {res.record.error}"
            )
        else:
            verified = {q.field for q in parsed.quotes if quote_in_source(q.quote, rules.constraints_text, min_chars=4)}

            def stricter(
                name: str, current: float | None, value: float | None, lower_is_stricter: bool = True
            ) -> float | None:
                if value is None:
                    return current
                if name not in verified:
                    ctx.notice(
                        "info",
                        "constraint_unverified",
                        f"parsed {name}={value} ignored: no verbatim quote in the constraints text",
                    )
                    return current
                if value <= 0 or (value > 1 and name.endswith("_pct")):
                    ctx.notice("warning", "constraint_out_of_range", f"parsed {name}={value} is out of range; ignored")
                    return current
                new = value if current is None else (min(current, value) if lower_is_stricter else max(current, value))
                if new != current:
                    assumptions.append(
                        Assumption(
                            name=name,
                            value=f"{new:g}",
                            source="parsed_constraint",
                            detail=f"stricter than the structured value {current}",
                        )
                    )
                return new

            limits.max_drawdown_pct = (
                stricter("max_drawdown_pct", limits.max_drawdown_pct, parsed.max_drawdown_pct)
                or limits.max_drawdown_pct
            )
            limits.max_position_pct = (
                stricter("max_position_pct", limits.max_position_pct, parsed.max_position_pct)
                or limits.max_position_pct
            )
            limits.max_loss_per_position_pct = stricter(
                "max_loss_per_position_pct", limits.max_loss_per_position_pct, parsed.max_loss_per_position_pct
            )
            if parsed.max_gross_leverage is not None:
                limits.max_gross_leverage = (
                    stricter("max_gross_leverage", limits.max_gross_leverage, parsed.max_gross_leverage)
                    or limits.max_gross_leverage
                )
            rules.stop_loss_pct = stricter("stop_loss_pct", rules.stop_loss_pct, parsed.stop_loss_pct)
            if parsed.take_profit_pct is not None and "take_profit_pct" in verified and rules.take_profit_pct is None:
                rules.take_profit_pct = parsed.take_profit_pct
                assumptions.append(
                    Assumption(name="take_profit_pct", value=f"{parsed.take_profit_pct:g}", source="parsed_constraint")
                )
            close_by = parse_timestamp(parsed.close_all_by_utc)
            if close_by is not None:
                if "close_all_by_utc" not in verified and "close_all_by" not in verified:
                    ctx.notice("info", "constraint_unverified", "parsed close-by time ignored: no verbatim quote")
                elif close_by <= as_of:
                    ctx.notice(
                        "warning",
                        "constraint_in_past",
                        f"parsed close-by {close_by.isoformat()} is not after as_of; ignored",
                    )
                elif close_by < time_stop:
                    time_stop = close_by
                    assumptions.append(
                        Assumption(
                            name="time_stop",
                            value=close_by.isoformat(),
                            source="parsed_constraint",
                            detail="free-text close-by is earlier than the structured time stop",
                        )
                    )
            for venue_text in parsed.excluded_venues:
                for v in list(venues):
                    if venue_text.lower().replace(" ", "") in v.value.replace("_", ""):
                        venues.discard(v)
                        assumptions.append(Assumption(name="excluded_venue", value=v.value, source="parsed_constraint"))
            for item in parsed.unparsed:
                if not req.execution.submit and _only_plan_instructions(item):
                    continue
                ctx.notice("info", "constraint_unmapped", f"constraint not mapped to a rule: {item}")
    rules.time_stop = time_stop
    eval_end = min(req.horizon.horizon_end, time_stop)
    return Effective(limits, rules, venues, time_stop, eval_end, assumptions, parsed)


# ---------------------------------------------------------------------------------------------
# instruments
# ---------------------------------------------------------------------------------------------
def load_all(req: PositionForgeRequest, ctx: RunContext) -> dict[str, AdapterResult]:
    refs = [r.model_copy(update={"kind": infer_kind(r)}) for r in req.instruments]
    with ThreadPoolExecutor(max_workers=min(6, len(refs))) as pool:
        results = list(pool.map(lambda r: load_instrument(ctx, r), refs))
    by_id = {r.snapshot.id: r for r in results}
    user_terms = {r.id: r.terms for r in req.instruments}
    binaries = [
        r
        for r in results
        if r.snapshot.kind is InstrumentKind.BINARY and r.snapshot.data_status is not DataStatus.UNAVAILABLE
    ]
    if ctx.settings.inference_mode in (InferenceMode.LIVE, InferenceMode.AUTO) and len(binaries) > 1:
        # live model calls are slow: extract terms in parallel
        with ThreadPoolExecutor(max_workers=min(4, len(binaries))) as pool:
            terms = list(pool.map(lambda r: resolve_terms(ctx, r, user_terms.get(r.snapshot.id)), binaries))
    else:
        # replays run in request order so the recorded call sequence (and the output) is byte-stable
        terms = [resolve_terms(ctx, r, user_terms.get(r.snapshot.id)) for r in binaries]
    for r, t in zip(binaries, terms, strict=True):
        r.snapshot.terms = t
        if t is not None and t.underlying and not r.snapshot.underlying:
            r.snapshot.underlying = t.underlying
    for r in results:
        if r.snapshot.kind is InstrumentKind.BINARY and r.snapshot.terms is None and user_terms.get(r.snapshot.id):
            from positionforge.terms import merge_terms

            r.snapshot.terms = merge_terms(
                r.snapshot.venue, r.structured_terms, None, r.rule_text, user_terms[r.snapshot.id], None
            )
    return by_id


# ---------------------------------------------------------------------------------------------
# scenario model
# ---------------------------------------------------------------------------------------------
@dataclass
class ModelBuild:
    scen: ScenarioSet
    ref_spot: dict[str, Observed]
    vol_source: dict[str, tuple[str, str | None]]
    event_prob: dict[str, tuple[float, str]]
    correlation: np.ndarray | None
    correlation_note: str
    excluded: dict[str, str]


def _correlation(
    ctx: RunContext, names: list[str], as_of: datetime, hourly: dict[str, list[tuple[datetime, float]]]
) -> tuple[np.ndarray | None, str]:
    if len(names) < 2:
        return None, "single underlying"
    series: list[dict[int, float]] = []
    for name in names:
        if name in hourly:
            series.append({int(t.timestamp() * 1000): v for t, v in hourly[name]})
            continue
        payload = klines(ctx, BINANCE_SYMBOLS.get(name, f"{name}USDT"))
        if not payload.ok or not isinstance(payload.data, list):
            return np.eye(len(names)), f"correlation unavailable ({name} candles missing): assumed 0"
        cutoff = min(as_of, payload.retrieved_at or as_of)
        closes = {
            int(end.timestamp() * 1000): price
            for row in payload.data
            if isinstance(row, list)
            and len(row) > 6
            and (end := parse_timestamp(row[6]))
            and end <= cutoff
            and (price := to_float(row[4])) is not None
            and price > 0
        }
        series.append(closes)
    common = sorted(set.intersection(*[set(s) for s in series]))
    if len(common) < 25:
        return np.eye(len(names)), "too few overlapping candles: correlation assumed 0"
    rets = []
    for s in series:
        vals = [s[t] for t in common]
        rets.append([math.log(b / a) for a, b in pairwise(vals) if a and b])
    if np.any(np.std(rets, axis=1) == 0):
        return np.eye(len(names)), "Constant hourly return series, correlation assumed zero"
    corr = np.corrcoef(np.array(rets))
    venues = "Hyperliquid" if set(names) <= hourly.keys() else "Binance and Hyperliquid" if hourly else "Binance"
    return corr, f"hourly log-return correlation over {len(common)} common candles ({venues})"


def _daily_correlation(
    ctx: RunContext, names: list[str], equities: dict[str, list[tuple[datetime, float]]], as_of: datetime
) -> tuple[np.ndarray | None, str]:
    if len(names) < 2:
        return None, "single underlying"
    aligned = []
    for name in names:
        if name in equities:
            closes = {t.date(): v for t, v in equities[name]}
        else:
            # Midnight UTC ends the preceding crypto day. Align on labels, excluding today's partial bar.
            closes = {(t - timedelta(days=1)).date(): v for t, v in public.daily_series(ctx, name, as_of)}
        aligned.append(closes)
    common = sorted(set.intersection(*(set(a) for a in aligned)))[-121:]
    if len(common) < 25:
        return np.eye(len(names)), "Fewer than 25 overlapping daily closes, correlation assumed zero"
    returns = np.array([stats.log_returns([a[d] for d in common]) for a in aligned])
    if np.any(np.std(returns, axis=1) == 0):
        return np.eye(len(names)), "Constant return series, correlation assumed zero"
    return (
        np.corrcoef(returns),
        f"Yahoo daily log-return correlation over {len(common)} shared dates. US session and UTC crypto closes are asynchronous.",
    )


def _fresh_reference(ctx: RunContext, snap: InstrumentSnapshot, as_of: datetime, limit: float) -> Observed | None:
    value = snap.reference_price
    if not value or value.value <= 0:
        return None
    at = value.provenance.source_timestamp or value.provenance.retrieved_at
    if at and -120 <= (as_of - at).total_seconds() <= limit:
        return value
    ctx.notice(
        "warning", "stale_reference", f"{snap.display_name} is outside the quote age limit and cannot anchor scenarios"
    )
    return None


def build_model(
    req: PositionForgeRequest,
    ctx: RunContext,
    data: dict[str, AdapterResult],
    eff: Effective,
    as_of: datetime,
    seed: int,
) -> ModelBuild:
    snaps = {k: v.snapshot for k, v in data.items()}
    excluded: dict[str, str] = {}
    underlyings: set[str] = set()
    for s in snaps.values():
        if s.data_status is DataStatus.UNAVAILABLE:
            continue
        if s.kind is InstrumentKind.PERPETUAL and s.underlying:
            underlyings.add(s.underlying)
        cond = price_condition(s.terms) if s.kind is InstrumentKind.BINARY else None
        if cond is not None and cond.when <= as_of + MAX_SETTLEMENT_LOOKAHEAD:
            underlyings.add(cond.underlying)
    for pv in req.price_views:
        u = normalize_underlying(pv.underlying)
        if u:
            underlyings.add(u)

    ref_spot: dict[str, Observed] = {}
    vol_source: dict[str, tuple[str, str | None]] = {}
    specs: dict[str, UnderlyingSpec] = {}
    views: list[ViewConstraint] = []
    years_h = max((eff.eval_end - as_of).total_seconds(), 1.0) / 3600 / (24 * 365)
    equities: dict[str, list[tuple[datetime, float]]] = {}
    hourly: dict[str, list[tuple[datetime, float]]] = {}
    for u in sorted(underlyings):
        references = [
            r for r in data.values() if r.snapshot.kind is InstrumentKind.REFERENCE and r.snapshot.underlying == u
        ]
        listing = next((r for r in references if r.snapshot.venue is Venue.YAHOO), None)
        has_hl = any(s.venue is Venue.HYPERLIQUID and s.underlying == u for s in snaps.values())
        spot = None
        if listing or u in yahoo.US_SYMBOLS:
            listing = listing or public.reference(
                ctx, InstrumentRef(id="equity", venue=Venue.YAHOO, symbol=u, tradable=False)
            )
            equities[u] = public.daily_series(ctx, u, as_of, listing)
            try:
                session = calendar.describe(as_of)
                if calendar.session_state(as_of) is calendar.SessionState.REGULAR:
                    spot = _fresh_reference(ctx, listing.snapshot, as_of, req.execution.max_quote_age_seconds)
            except calendar.CalendarRangeError as exc:
                session = str(exc)
            ctx.notice(
                "info",
                "equity_session",
                f"{u} · {session}. Risk uses completed sessions. Perpetuals trade continuously.",
            )
        else:
            for ref in references:
                if ref.snapshot.venue is Venue.BINANCE:
                    continue  # reference_spot below handles the Binance book
                spot = _fresh_reference(ctx, ref.snapshot, as_of, req.execution.max_quote_age_seconds)
                if spot:
                    break
            if spot is None and has_hl and not references:
                independent = public.reference(
                    ctx, InstrumentRef(id="spot", venue=Venue.COINBASE, symbol=u, tradable=False)
                )
                spot = _fresh_reference(ctx, independent.snapshot, as_of, req.execution.max_quote_age_seconds)
            if spot is None and (not has_hl or any(r.snapshot.venue is Venue.BINANCE for r in references)):
                spot = reference_spot(ctx, u)
        if spot is None:
            fallback = next(
                (
                    s.oracle_price or s.reference_price
                    for s in snaps.values()
                    if s.kind is InstrumentKind.PERPETUAL
                    and s.tradable
                    and s.underlying == u
                    and (s.oracle_price or s.reference_price)
                ),
                None,
            )
            if fallback is None:
                for s in snaps.values():
                    if s.underlying == u:
                        excluded[s.id] = f"no reference price for {u}"
                continue
            spot = fallback
            ctx.notice(
                "warning",
                "reference_price_fallback",
                f"Independent reference for {u} unavailable or closed. Using {spot.provenance.source} as the scenario anchor",
                [u],
            )
        ref_spot[u] = spot
        pview = next((v for v in req.price_views if normalize_underlying(v.underlying) == u), None)
        if has_hl and u not in equities and (len(underlyings) > 1 or not (pview and pview.volatility_annualized)):
            _, hourly[u] = perp_closes(ctx, u, as_of, "1h", 168, "168h")
        if pview and pview.volatility_annualized:
            sigma, vsrc, window = pview.volatility_annualized, "request", None
        else:
            if u in equities:
                daily = equities[u][-61:]
                if len(daily) < 25:
                    for s in snaps.values():
                        if s.underlying == u:
                            excluded[s.id] = (
                                f"Insufficient completed sessions for {u}. Supply an annualized volatility view."
                            )
                    ref_spot.pop(u)
                    continue
                rv = stats.realized_vol([v for _, v in daily], stats.TRADING_DAYS)
                window = (
                    f"Yahoo {u}, {len(daily)} regular closes through {daily[-1][0].date()}, annualized at 252 sessions"
                )
            elif has_hl:
                rv, window = public.hourly_vol(hourly[u], u, as_of)
            else:
                rv, window, _ = realized_vol(ctx, u)
            if rv is None or rv <= 0:
                if has_hl or u in equities:
                    for s in snaps.values():
                        if s.underlying == u:
                            excluded[s.id] = (
                                f"No reliable volatility for {u} ({window}). Supply an annualized volatility view."
                            )
                    ref_spot.pop(u)
                    continue
                sigma, vsrc = DEFAULT_VOL, "default"
                ctx.notice(
                    "critical",
                    "volatility_unobserved",
                    f"no realised volatility for {u} ({window}); {DEFAULT_VOL:.0%} annualised assumed",
                    [u],
                )
            else:
                sigma, vsrc = rv, "observed_realized"
        vol_source[u] = (vsrc, window)
        anchors: list[tuple[float, float, float]] = []
        for pv in [v for v in req.price_views if normalize_underlying(v.underlying) == u]:
            for a in pv.anchors:
                anchors.append((a.price, a.probability_above, years_h))
        for prob_view in req.probability_views:
            vsnap = snaps.get(prob_view.instrument_id)
            cond = price_condition(vsnap.terms) if vsnap and vsnap.kind is InstrumentKind.BINARY else None
            if cond and cond.underlying == u and cond.comparator in ("above", "above_or_equal"):
                yrs = max((cond.when - as_of).total_seconds(), 1.0) / 3600 / (24 * 365)
                anchors.append((cond.strike, prob_view.probability, yrs))
            elif cond and cond.underlying == u and cond.comparator in ("below", "below_or_equal"):
                yrs = max((cond.when - as_of).total_seconds(), 1.0) / 3600 / (24 * 365)
                anchors.append((cond.strike, 1 - prob_view.probability, yrs))
        mu = calibrate_drift(spot.value, sigma, anchors, pview.expected_return if pview else None, years_h)
        specs[u] = UnderlyingSpec(
            name=u, spot=spot.value, sigma=sigma, mu_prior=mu, vol_source=vsrc, reference_source=spot.provenance.source
        )

    # grid
    extra = [eff.eval_end]
    for s in snaps.values():
        cond = price_condition(s.terms) if s.kind is InstrumentKind.BINARY else None
        if cond and cond.underlying in specs and as_of < cond.when <= as_of + MAX_SETTLEMENT_LOOKAHEAD:
            extra.append(cond.when)
        elif s.terms and s.terms.settlement_time and as_of < s.terms.settlement_time <= eff.eval_end:
            extra.append(s.terms.settlement_time)
    grid_end = max(extra)
    grid = build_grid(as_of, grid_end, extra)
    eval_index = max(i for i, t in enumerate(grid) if t <= eff.eval_end + timedelta(seconds=30))

    # independent events
    event_prob: dict[str, tuple[float, str]] = {}
    views_by_id = {v.instrument_id: v for v in req.probability_views}
    for s in snaps.values():
        if s.kind is not InstrumentKind.BINARY or s.data_status is DataStatus.UNAVAILABLE:
            continue
        cond = price_condition(s.terms)
        if cond is not None and cond.underlying in specs and cond.when <= grid_end:
            continue
        view = views_by_id.get(s.id)
        if view is not None:
            event_prob[s.id] = (view.probability, f"buyer view ({view.source})")
        elif s.reference_price is not None:
            event_prob[s.id] = (min(max(s.reference_price.value, 0.001), 0.999), "market mid (no buyer view)")
        else:
            event_prob[s.id] = (0.5, "no view and no market price: 0.5 placeholder")
            ctx.notice("warning", "event_probability_placeholder", f"{s.id}: no view and no market price", [s.id])

    corr, corr_note = (
        _daily_correlation(ctx, sorted(specs), equities, as_of)
        if set(equities) & specs.keys()
        else _correlation(ctx, sorted(specs), as_of, hourly)
    )
    scen = simulate(
        as_of=as_of,
        grid=grid,
        specs=specs,
        correlation=corr,
        events={k: v[0] for k, v in event_prob.items()},
        n=req.scenario_count,
        seed=seed,
        basis_vol=req.costs.source_basis_vol_bps / 10_000,
        eval_index=eval_index,
    )
    # view constraints for entropy pooling
    for prob_view in req.probability_views:
        vsnap = snaps.get(prob_view.instrument_id)
        cond = price_condition(vsnap.terms) if vsnap and vsnap.kind is InstrumentKind.BINARY else None
        if cond is not None and cond.underlying in specs and cond.when <= grid_end:
            views.append(
                ViewConstraint(
                    label=f"P({prob_view.instrument_id} YES) [{cond.underlying}]",
                    target=prob_view.probability,
                    condition=cond,
                )
            )
    for pv in req.price_views:
        u = normalize_underlying(pv.underlying)
        if u not in specs:
            continue
        if pv.expected_return is not None:
            views.append(
                ViewConstraint(label=f"E[return to time stop] [{u}]", target=pv.expected_return, mean_return_of=u)
            )
        for a in pv.anchors:
            views.append(
                ViewConstraint(
                    label=f"P(price >= {a.price:g} at time stop) [{u}]",
                    target=a.probability_above,
                    condition=PriceCondition(
                        underlying=u,
                        when=grid[eval_index],
                        comparator="above_or_equal",
                        strike=a.price,
                        upper=None,
                        source_key=specs[u].reference_source,
                    ),
                )
            )
    scen = apply_views(scen, views)
    return ModelBuild(scen, ref_spot, vol_source, event_prob, corr, corr_note, excluded)


def view_age_hours(as_of: datetime, view_time: datetime | None) -> float | None:
    if view_time is None:
        return None
    return (as_of - view_time).total_seconds() / 3600


def iter_snapshots(data: dict[str, AdapterResult]) -> Iterable[InstrumentSnapshot]:
    return (r.snapshot for r in data.values())
