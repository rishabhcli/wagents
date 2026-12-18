"""PositionForge pipeline: views and data in, sized paper portfolio and audited ledger out."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx
import numpy as np
from snowbank_core.config import DataMode
from snowbank_core.hashing import content_hash, sha256_hex
from snowbank_core.render import money
from snowbank_core.runtime import RunContext, run_grounded
from snowbank_core.schemas import DataStatus, InferenceSource, Narrative, ResultStatus

from positionforge.costs import fee, round_down
from positionforge.execution import testnet_exec
from positionforge.execution.paper import simulate_fill
from positionforge.execution.safety import check_mode
from positionforge.execution.testnet import Ex1024TestnetClient, TestnetUnavailable
from positionforge.hedges import assess
from positionforge.ledger import Ledger, attribution, find_by_request, replay
from positionforge.model_inputs import Effective, ModelBuild, build_model, effective_rules, load_all, view_age_hours
from positionforge.optimizer import Group, Limits, evaluate_units, max_feasible_scale, optimize
from positionforge.orders import build_order, limit_price_for, validate_order
from positionforge.payoff import UNREALISABLE_EVENT_NOTE, Leg, binary_leg, perp_leg, price_condition
from positionforge.prompts import narrative_task
from positionforge.risk import kelly_binary, kelly_linear, stats
from positionforge.schemas import (
    AllocationLine,
    Assumption,
    AttributionLine,
    ExecutionModeLabel,
    FillRecord,
    HedgeAssessment,
    InstrumentKind,
    InstrumentSnapshot,
    LedgerRef,
    NotTraded,
    PaperOrder,
    PnLSummary,
    PortfolioMetrics,
    PositionForgeRequest,
    PositionForgeResponse,
    PositionState,
    ResolvedView,
    ScenarioModel,
    SettlementRecord,
    Side,
    Trigger,
    UnderlyingModel,
    Venue,
    ViewResidual,
    plan_sha256,
    request_sha256,
)

PERP_SIDES = (Side.LONG, Side.SHORT)
ROUTING_FACT = {
    "sent": "signed and sent to the 1024EX testnet",
    "replayed": "signed and sent to the 1024EX testnet",
    "not_sent": "not sent",
    "simulated": "paper simulation against the observed book",
}
BINARY_SIDES = (Side.YES, Side.NO)


@dataclass
class Plan:
    groups: list[Group] = field(default_factory=list)
    sizes: dict[str, tuple[Side, float]] = field(default_factory=dict)
    legs: dict[str, Leg] = field(default_factory=dict)
    no_edge: dict[str, str] = field(default_factory=dict)
    caps: dict[str, dict[str, float]] = field(default_factory=dict)
    kelly: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    scale: float = 1.0
    binding: list[str] = field(default_factory=list)
    rejection: list[str] = field(default_factory=list)


def fact_numbers(facts: Any) -> list[float]:
    """Every number in the facts, including numbers written inside strings (trigger levels, reasons)."""
    from snowbank_core.inference.grounding import find_numbers
    from snowbank_core.runtime import collect_numbers

    numbers = collect_numbers(facts)

    def walk(obj: Any) -> None:
        if isinstance(obj, str):
            numbers.extend(v for _, v, _ in find_numbers(obj))
        elif isinstance(obj, dict):
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list | tuple):
            for v in obj:
                walk(v)

    walk(facts)
    numbers += [n * 100 for n in numbers if abs(n) <= 1.5]
    return numbers


def _side_mid(snap: InstrumentSnapshot, side: Side) -> float | None:
    label = "perp" if side in PERP_SIDES else side.value
    book = next((b for b in snap.books if b.side_label == label), None)
    if book and book.bids and book.asks:
        return (book.bids[0].price + book.asks[0].price) / 2
    if side in PERP_SIDES and snap.reference_price:
        return snap.reference_price.value
    if snap.reference_price is not None:
        return snap.reference_price.value if side is Side.YES else 1 - snap.reference_price.value
    return None


def _quote_age(snap: InstrumentSnapshot, as_of: datetime) -> float | None:
    stamps = [b.source_timestamp or b.provenance.retrieved_at for b in snap.books]
    times: list[datetime] = [t for t in stamps if t is not None]
    if not times:
        return None
    return (as_of - min(times)).total_seconds()


def _rule_hash(text: str | None) -> str | None:
    return sha256_hex(text) if text else None


def _yes_indicator(scen: Any, snap: InstrumentSnapshot) -> np.ndarray | None:
    cond = price_condition(snap.terms)
    if cond is not None and cond.underlying in scen.prices and cond.when <= scen.stamps[-1]:
        return np.asarray(scen.indicator(cond), dtype=float)
    draws = scen.events.get(snap.id)
    return draws.astype(float) if draws is not None else None


class Pipeline:
    def __init__(
        self, request: PositionForgeRequest, ctx: RunContext, *, transport: httpx.BaseTransport | None
    ) -> None:
        self.req = request
        self.ctx = ctx
        self.transport = transport
        self.as_of = request.as_of or ctx.clock.now()
        self.req_hash = request_sha256(request)
        # an approved chat plan re-runs with the reviewed plan's seed, so its scenarios match the review
        seed_hash = request.execution.approved_plan or self.req_hash
        self.seed = request.rng_seed if request.rng_seed is not None else int(seed_hash[:8], 16)
        self.portfolio_id = f"pf-{self.as_of:%Y%m%dT%H%M}-{self.req_hash[:6]}-{ctx.request_id[-6:]}"
        self.mode = check_mode(request.execution.mode)
        self.assumptions: list[Assumption] = []

    # ------------------------------------------------------------------------------------------
    def run(self) -> PositionForgeResponse:
        req, ctx, as_of = self.req, self.ctx, self.as_of
        self._request_notes()
        eff = effective_rules(req, ctx, as_of)
        self.assumptions.extend(eff.assumptions)
        data = load_all(req, ctx)
        self.data = data
        snaps = {k: v.snapshot for k, v in data.items()}
        self._data_notices(snaps, eff)
        model = build_model(req, ctx, data, eff, as_of, self.seed)
        for iid, why in model.excluded.items():
            ctx.notice("warning", "instrument_unmodelled", f"{iid}: {why}", [iid])
        scen = model.scen
        self._weights = scen.weights
        legs = self._legs(snaps, model, eff)
        views = self._views(snaps, legs, scen)
        hedges, plan = self._plan(snaps, legs, model, eff)

        decision = "positions"
        rejection = list(plan.rejection)
        if req.horizon.decision_deadline and as_of > req.horizon.decision_deadline:
            rejection.append(
                f"decision deadline {req.horizon.decision_deadline.isoformat()} has passed (as_of {as_of.isoformat()})"
            )
        exec_label, exec_note = self._execution_label()
        if exec_label is None:
            rejection.append(exec_note)
        if rejection:
            decision = "rejected"
        elif not plan.sizes:
            decision = "no_position"

        allocation: list[AllocationLine] = []
        metrics = None
        if plan.sizes and decision != "rejected":
            _, allocation, metrics = self._finalize(plan, snaps, model, eff)
            if not plan.sizes:
                decision = "no_position"
        elif plan.sizes and decision == "rejected":
            # report the evaluated structure so the buyer sees what was refused
            _, allocation, metrics = self._finalize(plan, snaps, model, eff)

        self._share_stress(allocation, snaps)
        orders: list[PaperOrder] = []
        fills: list[FillRecord] = []
        label = exec_label or ExecutionModeLabel.PLAN_ONLY
        if decision != "no_position" and plan.sizes:
            orders, fills = self._execute(
                plan, snaps, eff, label if decision == "positions" else ExecutionModeLabel.PLAN_ONLY
            )
        ledger_ref, state = self._ledger(orders, fills, snaps, eff, label, decision)
        positions, results, realized = self._positions(state, snaps, label)
        attribution_lines = self._expected_attribution(plan) + realized
        settlements = self._settlements(plan, snaps, label)
        triggers = self._triggers(plan, snaps, eff, hedges)
        self._assumptions(snaps, model, eff)
        status = self._status(decision, snaps)
        narrative = (
            Narrative.for_chat()
            if self.ctx.chat
            else self._narrative(decision, label, allocation, metrics, hedges, triggers, views, rejection, plan, orders)
        )
        if not ctx.chat and narrative.source is InferenceSource.UNAVAILABLE and status is ResultStatus.COMPLETE:
            status = ResultStatus.PARTIAL
        return PositionForgeResponse(
            status=status,
            decision=decision,  # type: ignore[arg-type]
            execution_mode=label if decision == "positions" else ExecutionModeLabel.PLAN_ONLY,
            execution_notice=exec_note
            if decision == "positions"
            else (
                "NO ORDERS: the decision is no position; nothing was submitted or simulated."
                if decision == "no_position"
                else "NO ORDERS EXECUTED: the portfolio was rejected; any orders shown are plan-only."
            ),
            portfolio_id=self.portfolio_id,
            portfolio_name=req.portfolio_name,
            capital=req.capital,
            currency=req.currency,
            instruments=list(snaps.values()),
            views=views,
            scenario_model=self._scenario_summary(model, eff),
            allocation=allocation,
            metrics=metrics,
            hedges=hedges,
            orders=orders,
            fills=fills,
            settlements=settlements,
            positions=positions,
            results=results,
            attribution=attribution_lines,
            triggers=triggers,
            assumptions=self.assumptions,
            rejection_reasons=rejection,
            not_traded=[NotTraded(key=k, reason=v) for k, v in sorted(plan.no_edge.items())],
            ledger=ledger_ref,
            narrative=narrative,
            notices=list(ctx.notices),
            sources=sorted(ctx.gateway.reports, key=lambda rep: (rep.source, rep.resource)),
            metadata=ctx.metadata(as_of=as_of, input_sha256=self.req_hash, rng_seed=self.seed),
        )

    # ------------------------------------------------------------------------------------------
    def _share_stress(self, allocation: list[AllocationLine], snaps: dict[str, InstrumentSnapshot]) -> None:
        """Reprice the actual proposed size at the adverse extreme, independently of the optimizer."""
        limits = self.req.limits
        budget = self.req.capital * min(limits.max_drawdown_pct, limits.max_loss_per_position_pct or 1.0)
        for check in self.req.pretrade_checks:
            span = check.share_range
            if not span or check.source != "MarketGrid":
                continue
            for leg in allocation:
                if (
                    leg.instrument_id not in check.instrument_ids
                    or leg.side not in PERP_SIDES
                    or leg.entry_price_estimate is None
                    or leg.size <= 0
                ):
                    continue
                snap = snaps[leg.instrument_id]
                if snap.underlying != span.asset or snap.data_status != span.data_status:
                    continue
                if not -120 <= (self.as_of - span.as_of).total_seconds() <= self.req.execution.max_quote_age_seconds:
                    self.ctx.notice(
                        "warning", "range_expired", f"{leg.instrument_id}: Glasser range outside quote tolerance"
                    )
                    continue
                price = span.low if leg.side == Side.LONG else span.high
                pnl = leg.size * (price - leg.entry_price_estimate) * (1 if leg.side == Side.LONG else -1)
                self.ctx.notice(
                    "warning" if pnl < -budget else "info",
                    "pretrade_check",
                    f"MarketGrid: Glasser plan: {leg.instrument_id} gross P&L {money(pnl, 'USD')} at ${price:,.2f} "
                    f"vs ${budget:,.2f} loss limit · {span.data_status} quote {span.as_of.isoformat()}",
                    [leg.instrument_id],
                )

    def _request_notes(self) -> None:
        """Pre-trade checks become notices; plan-only runs record the mode an approval would use."""
        ex = self.req.execution
        for check in self.req.pretrade_checks:
            self.ctx.notice(check.severity, "pretrade_check", f"{check.source}: {check.message}", check.instrument_ids)
        if not ex.submit:
            self.assumptions.append(
                Assumption(
                    name="execution_mode_requested",
                    value=self.mode,
                    source="request",
                    detail="plan only (execution.submit=false): nothing is submitted, filled or written to a ledger",
                )
            )
        if ex.approved_plan:
            self.assumptions.append(
                Assumption(
                    name="approved_plan",
                    value=ex.approved_plan,
                    source="request",
                    detail="input_sha256 of the plan-only run the buyer approved before this execution",
                )
            )

    def _data_notices(self, snaps: dict[str, InstrumentSnapshot], eff: Effective) -> None:
        ctx = self.ctx
        max_age = self.req.execution.max_quote_age_seconds
        for s in snaps.values():
            if s.data_status is DataStatus.UNAVAILABLE:
                ctx.notice("warning", "instrument_unavailable", f"{s.id}: {'; '.join(s.issues) or 'no data'}", [s.id])
                continue
            if s.data_status in (DataStatus.FIXTURE, DataStatus.CACHED):
                ctx.notice(
                    "info", "instrument_not_live", f"{s.id}: market data is {s.data_status.value}, not live", [s.id]
                )
            if s.venue not in eff.allowed_venues and s.kind is not InstrumentKind.REFERENCE:
                ctx.notice(
                    "warning", "venue_not_allowed", f"{s.id}: venue {s.venue.value} is not allowed; not traded", [s.id]
                )
            age = _quote_age(s, self.as_of)
            if s.venue is Venue.HYPERLIQUID and s.tradable:
                retrieved = s.reference_price.provenance.retrieved_at if s.reference_price else None
                if (
                    age is None
                    or age < -120
                    or not retrieved
                    or not -120 <= (self.as_of - retrieved).total_seconds() <= max_age
                ):
                    s.tradable = False
                    s.issues.append("Hyperliquid book or mark is missing, stale or future-dated")
                    ctx.notice("warning", "invalid_perp_time", s.issues[-1], [s.id])
            if age is not None and age > max_age and s.tradable:
                s.tradable = False
                s.issues.append(f"order book is {age:,.0f}s old (limit {max_age:,.0f}s): not traded")
                ctx.notice(
                    "warning",
                    "stale_book",
                    f"{s.id}: order book {age:,.0f}s old exceeds {max_age:,.0f}s; not traded",
                    [s.id],
                )
            if s.kind is InstrumentKind.BINARY and s.terms and s.terms.ambiguities:
                ctx.notice("info", "terms_ambiguities", f"{s.id}: " + "; ".join(s.terms.ambiguities[:4]), [s.id])
            if (
                s.kind is InstrumentKind.BINARY
                and s.terms
                and s.terms.settlement_time
                and s.terms.settlement_time <= self.as_of
            ):
                s.tradable = False
                ctx.notice("warning", "contract_expired", f"{s.id}: settlement time has passed", [s.id])

    def _legs(
        self, snaps: dict[str, InstrumentSnapshot], model: ModelBuild, eff: Effective
    ) -> dict[tuple[str, Side], Leg]:
        req, scen = self.req, model.scen
        refs = {r.id: r for r in req.instruments}
        out: dict[tuple[str, Side], Leg] = {}
        for s in snaps.values():
            if (
                s.kind is InstrumentKind.REFERENCE
                or s.data_status is DataStatus.UNAVAILABLE
                or s.id in model.excluded
                or not s.tradable  # stale book, expired contract or marked non-tradable: never sized
            ):
                continue
            if s.venue not in eff.allowed_venues:
                continue
            allowed = refs[s.id].allowed_sides
            if s.kind is InstrumentKind.PERPETUAL:
                if not s.underlying or s.underlying not in model.ref_spot:
                    continue
                for side in PERP_SIDES:
                    if allowed and side not in allowed:
                        continue
                    leg = perp_leg(
                        s,
                        side,
                        scen,
                        ref_spot=model.ref_spot[s.underlying].value,
                        eval_end=eff.eval_end,
                        stop_loss_pct=eff.rules.stop_loss_pct,
                        take_profit_pct=eff.rules.take_profit_pct,
                        funding_override=req.costs.funding_rate_per_interval.get(s.id),
                        max_slippage_bps=req.costs.max_slippage_bps,
                        participation=req.costs.max_book_participation,
                        fixed_slippage_bps=req.costs.fixed_slippage_bps
                        if req.costs.slippage_model == "fixed_bps"
                        else None,
                        gross_leverage_for_margin=float(req.execution.leverage),
                        limit_price=self._limit(s, side),
                    )
                    if leg is not None:
                        out[(s.id, side)] = leg
            else:
                prob = model.event_prob.get(s.id, (0.5, ""))[0]
                for side in BINARY_SIDES:
                    if allowed and side not in allowed:
                        continue
                    leg = binary_leg(
                        s,
                        side,
                        scen,
                        eval_end=eff.eval_end,
                        event_key=s.id,
                        event_probability=prob,
                        max_slippage_bps=req.costs.max_slippage_bps,
                        participation=req.costs.max_book_participation,
                        limit_price=self._limit(s, side),
                    )
                    if leg is not None:
                        out[(s.id, side)] = leg
        return out

    def _limit(self, snap: InstrumentSnapshot, side: Side) -> float | None:
        """The limit price the order for this leg will carry (None for market orders)."""
        if self.req.execution.order_style != "limit":
            return None
        return limit_price_for(snap, side, self.req.execution.limit_offset_bps)

    def _views(
        self, snaps: dict[str, InstrumentSnapshot], legs: dict[tuple[str, Side], Leg], scen: Any
    ) -> list[ResolvedView]:
        out = []
        by_id = {v.instrument_id: v for v in self.req.probability_views}
        for s in snaps.values():
            if s.kind is not InstrumentKind.BINARY:
                continue
            view = by_id.get(s.id)
            ind = _yes_indicator(scen, s) if s.data_status is not DataStatus.UNAVAILABLE else None
            model_p = float(np.dot(ind, scen.weights)) if ind is not None else None
            yes_book = next((b for b in s.books if b.side_label == "yes"), None)
            bid = yes_book.bids[0].price if yes_book and yes_book.bids else None
            ask = yes_book.asks[0].price if yes_book and yes_book.asks else None
            mid = (bid + ask) / 2 if bid is not None and ask is not None else None
            payout = s.terms.payout_per_contract if s.terms else 1.0
            yes_leg, no_leg = legs.get((s.id, Side.YES)), legs.get((s.id, Side.NO))
            edge_yes = (
                model_p * payout - yes_leg.entry_price - yes_leg.entry_fee_per_unit
                if (yes_leg and model_p is not None)
                else None
            )
            edge_no = (
                (1 - model_p) * payout - no_leg.entry_price - no_leg.entry_fee_per_unit
                if (no_leg and model_p is not None)
                else None
            )
            age = view_age_hours(self.as_of, view.as_of) if view else None
            if age is not None and age > 24:
                self.ctx.notice("warning", "stale_view", f"{s.id}: the buyer's view is {age:.0f} h old", [s.id])
            if age is not None and age < -0.1:
                self.ctx.notice("warning", "view_from_future", f"{s.id}: view timestamp is after as_of", [s.id])
            out.append(
                ResolvedView(
                    instrument_id=s.id,
                    user_probability=view.probability if view else None,
                    user_source=view.source if view else None,
                    user_as_of=view.as_of if view else None,
                    model_probability=model_p,
                    market_yes_bid=bid,
                    market_yes_ask=ask,
                    market_implied_mid=mid,
                    edge_yes_after_costs=edge_yes,
                    edge_no_after_costs=edge_no,
                    view_age_hours=age,
                )
            )
        return out

    # ------------------------------------------------------------------------------------------
    def _plan(
        self, snaps: dict[str, InstrumentSnapshot], legs: dict[tuple[str, Side], Leg], model: ModelBuild, eff: Effective
    ) -> tuple[list[HedgeAssessment], Plan]:
        req, scen = self.req, model.scen
        w = scen.weights
        plan = Plan()

        def ev(leg: Leg) -> float:
            return float(np.dot(leg.pnl, w))

        def best(iid: str) -> Leg | None:
            cands = [leg for (i, _), leg in legs.items() if i == iid]
            return max(cands, key=lambda leg: ev(leg) / max(leg.unit_notional, 1e-12)) if cands else None

        hedge_specs = list(eff.rules.hedges)
        hedge_ids = {h.hedge for h in hedge_specs}
        hedges: list[HedgeAssessment] = []
        grouped: set[str] = set()
        groups: list[Group] = []
        for spec in hedge_specs:
            p_leg = best(spec.primary)
            h_leg: Leg | None = None
            if p_leg is not None:
                cands = [leg for (i, _), leg in legs.items() if i == spec.hedge]
                if spec.relation == "offset_same_event":
                    opposite = {Side.YES: Side.NO, Side.NO: Side.YES}.get(p_leg.side)
                    h_leg = legs.get((spec.hedge, opposite)) if opposite else None
                elif cands:

                    def corr(leg: Leg, p_leg: Leg = p_leg) -> float:
                        a, b = p_leg.pnl, leg.pnl
                        ma, mb = np.dot(a, w), np.dot(b, w)
                        cov = np.dot((a - ma) * (b - mb), w)
                        sd = np.sqrt(np.dot((a - ma) ** 2, w) * np.dot((b - mb) ** 2, w))
                        return float(cov / sd) if sd > 0 else 0.0

                    h_leg = min(cands, key=corr)
            primary_snap, hedge_snap = snaps[spec.primary], snaps[spec.hedge]
            mirror = False
            if spec.relation == "offset_same_event":
                slugs = {primary_snap.symbol, hedge_snap.symbol}
                for snap in (primary_snap, hedge_snap):
                    mirror_slug = self._mirror_slug(snap)
                    if mirror_slug and mirror_slug in slugs:
                        mirror = True
            basis_bps = None
            if primary_snap.underlying in model.ref_spot and primary_snap.reference_price is not None:
                ref = model.ref_spot[primary_snap.underlying].value
                basis_bps = (primary_snap.reference_price.value / ref - 1) * 10_000
            a = assess(
                spec,
                primary_snap,
                hedge_snap,
                p_leg,
                h_leg,
                w,
                primary_exit=eff.eval_end,
                mirror_link=mirror,
                observed_basis_bps=basis_bps,
            )
            if a.accepted and p_leg is not None and h_leg is not None and a.ratio:
                cluster = primary_snap.underlying or spec.primary
                key = f"{spec.primary}+{spec.hedge}"
                if spec.ratio is None and spec.relation == "protective":
                    a = self._choose_ratio(a, key, p_leg, h_leg, cluster, model, eff)
                g = Group(key=key, legs=[(p_leg, 1.0), (h_leg, a.ratio or 0.0)], cluster=cluster)
                groups.append(g)
                grouped.update({spec.primary, spec.hedge})
                hedges.append(a)
                continue
            hedges.append(a)
            if spec.required:
                plan.rejection.append(
                    f"required hedge {spec.primary} <- {spec.hedge} is {a.verdict.value}: " + "; ".join(a.reasons[:3])
                )
            else:
                self.ctx.notice(
                    "warning",
                    "hedge_not_accepted",
                    f"optional hedge {spec.primary} <- {spec.hedge} is {a.verdict.value}; legs evaluated independently",
                    [spec.primary, spec.hedge],
                )

        fixed = {f.instrument_id: f for f in (req.fixed_positions or [])}
        if fixed:
            return hedges, self._fixed_plan(plan, fixed, legs, snaps, model, eff, hedges)

        min_edge = eff.rules.min_edge_bps / 10_000
        for s in snaps.values():
            if s.id in grouped:
                continue
            leg = best(s.id)
            if leg is None:
                if s.kind is not InstrumentKind.REFERENCE:
                    plan.no_edge[s.id] = (
                        s.issues[-1] if (not s.tradable and s.issues) else "not tradable or no usable book"
                    )
                continue
            edge = ev(leg) / max(leg.unit_notional, 1e-12)
            if edge <= min_edge:
                why = f"no positive edge after costs on any allowed side (best {leg.side.value}: {edge * 1e4:+.1f} bps of notional)"
                if UNREALISABLE_EVENT_NOTE in leg.notes:
                    settle = s.terms.settlement_time.isoformat() if s.terms and s.terms.settlement_time else "unknown"
                    why += (
                        f"; it settles at {settle}, after the time stop {eff.eval_end.isoformat()}, so the view cannot "
                        "pay out inside the horizon (extend horizon_end past settlement to trade it)"
                    )
                plan.no_edge[s.id] = why
                continue
            if s.id in hedge_ids and s.id not in grouped:
                self.ctx.notice(
                    "info", "hedge_leg_standalone", f"{s.id} traded on its own edge, not as a hedge", [s.id]
                )
            groups.append(Group(key=s.id, legs=[(leg, 1.0)], cluster=s.underlying or s.id))
        plan.groups = groups
        self._caps(plan, model, eff)
        if plan.rejection:
            return hedges, plan
        limits = self._limits(eff)
        sol = optimize(groups, w, limits)
        plan.scale, plan.binding = sol.scale, sol.binding
        self._round(plan, sol.units, snaps)
        return hedges, plan

    def _choose_ratio(
        self, a: HedgeAssessment, key: str, p_leg: Leg, h_leg: Leg, cluster: str, model: ModelBuild, eff: Effective
    ) -> HedgeAssessment:
        """Utility-optimal coverage among {100%, 75%, 50%} of the minimum-variance ratio h*."""
        h_star = float(a.ratio or 0.0)
        w = model.scen.weights
        best: tuple[float, float] | None = None
        tried: list[str] = []
        for frac in (1.0, 0.75, 0.5):
            ratio = h_star * frac
            trial = Plan(groups=[Group(key=key, legs=[(p_leg, 1.0), (h_leg, ratio)], cluster=cluster)])
            self._caps(trial, model, eff)
            sol = optimize(trial.groups, w, self._limits(eff))
            ce = sol.evaluation.ce
            tried.append(f"{frac:.0%} -> CE {ce:,.2f}")
            if best is None or ce > best[1] + 1e-9:
                best = (frac, ce)
        frac, ce = best or (1.0, 0.0)
        chosen = h_star * frac
        hedged_p05 = None
        if chosen > 0:
            from positionforge.risk import wquantile

            hedged_p05 = wquantile(p_leg.pnl + chosen * h_leg.pnl, w, 0.05)
        return a.model_copy(
            update={
                "ratio": chosen,
                "ratio_method": (
                    f"{frac:.0%} of the minimum-variance ratio h*={h_star:,.4g} (coverage options by certainty equivalent: "
                    + "; ".join(tried)
                    + "; at least 50% coverage is kept because the hedge is part of the thesis)"
                ),
                "hedged_pnl_p05": hedged_p05,
            }
        )

    def _mirror_slug(self, snap: InstrumentSnapshot) -> str | None:
        """1024EX markets can mirror a Polymarket market; the link is a structured venue field."""
        result = self.data.get(snap.id)
        slug = result.extra.get("polymarket_slug") if result else None
        return str(slug) if slug else None

    def _limits(self, eff: Effective) -> Limits:
        lim = eff.limits
        return Limits(
            capital=self.req.capital,
            max_drawdown=lim.max_drawdown_pct * self.req.capital,
            cvar_confidence=lim.cvar_confidence,
            max_gross_leverage=lim.max_gross_leverage,
            max_concentration=lim.max_concentration_pct,
            risk_aversion=lim.risk_aversion,
        )

    def _caps(self, plan: Plan, model: ModelBuild, eff: Effective) -> None:
        cap_amt = self.req.capital
        lim = eff.limits
        w = model.scen.weights
        for g in plan.groups:
            caps: dict[str, float] = {}
            caps["position_size"] = min(
                lim.max_position_pct * cap_amt / max(leg.unit_notional * m, 1e-12) for leg, m in g.legs
            )
            pnl = g.pnl()
            worst = max(-float(pnl[w > 1e-12].min()), 1e-9)
            if len(g.legs) == 1:
                worst = max(worst, g.legs[0][0].max_loss_per_unit)
            if lim.max_loss_per_position_pct is not None:
                caps["loss_budget"] = lim.max_loss_per_position_pct * cap_amt / worst
            notional = g.notional_per_unit()
            leg0 = g.legs[0][0]
            if len(g.legs) == 1 and leg0.kind is InstrumentKind.BINARY:
                win = (leg0.pnl > 0).astype(float)
                f_star = kelly_binary(float(np.dot(win, w)), leg0.entry_price + leg0.entry_fee_per_unit)
            else:
                f_star = kelly_linear(pnl, w, notional)
            caps["kelly"] = lim.kelly_fraction * f_star * cap_amt / max(notional, 1e-12)
            plan.kelly[g.key] = (f_star, lim.kelly_fraction * f_star)
            caps["liquidity"] = min(leg.liquidity_cap_units / m for leg, m in g.legs)
            caps["concentration"] = lim.max_concentration_pct * cap_amt / max(notional, 1e-12)
            g.caps = caps
            plan.caps[g.key] = dict(caps)
            zero = [k for k, v in caps.items() if v <= 0]
            if zero:
                ev_unit = float(np.dot(pnl, w))
                why = f"cap {', '.join(zero)} is zero"
                if "kelly" in zero:
                    why += f": expected P&L per unit after all costs is {ev_unit:+.4f}"
                    if len(g.legs) > 1:
                        why += " (the required hedge costs more than the primary's edge)"
                plan.no_edge[g.key] = why

    def _round(self, plan: Plan, units: dict[str, float], snaps: dict[str, InstrumentSnapshot]) -> None:
        plan.sizes.clear()
        plan.legs.clear()
        for g in plan.groups:
            u = units.get(g.key, 0.0)
            if u <= 0:
                continue
            sized: list[tuple[Leg, float]] = []
            for leg, mult in g.legs:
                snap = snaps[leg.instrument_id]
                lot = snap.lot_size if leg.kind is InstrumentKind.PERPETUAL else 1.0
                size = round_down(u * mult, lot)
                ok = size > 0 and (not snap.min_size or size >= snap.min_size - 1e-12)
                if ok and leg.kind is InstrumentKind.PERPETUAL and snap.min_notional:
                    ok = size * leg.entry_price >= snap.min_notional
                if not ok:
                    sized = []
                    self.ctx.notice(
                        "info",
                        "below_venue_minimum",
                        f"{g.key}: {leg.instrument_id} size {u * mult:.6g} is below the venue minimum after rounding; group not traded",
                        [leg.instrument_id],
                    )
                    break
                sized.append((leg, size))
            for leg, size in sized:
                plan.sizes[leg.instrument_id] = (leg.side, size)
                plan.legs[leg.instrument_id] = leg

    def _fixed_plan(
        self,
        plan: Plan,
        fixed: dict[str, Any],
        legs: dict[tuple[str, Side], Leg],
        snaps: dict[str, InstrumentSnapshot],
        model: ModelBuild,
        eff: Effective,
        hedges: list[HedgeAssessment],
    ) -> Plan:
        groups = []
        units: dict[str, float] = {}
        for iid, fp in fixed.items():
            leg = legs.get((iid, fp.side))
            if leg is None:
                plan.rejection.append(
                    f"fixed position {iid} {fp.side.value}: no tradable leg (data, venue or side unavailable)"
                )
                continue
            groups.append(Group(key=iid, legs=[(leg, 1.0)], cluster=snaps[iid].underlying or iid))
            units[iid] = fp.size
        plan.groups = groups
        self._caps(plan, model, eff)
        limits = self._limits(eff)
        ev = evaluate_units(groups, units, model.scen.weights, limits)
        for g in groups:
            u = units[g.key]
            leg = g.legs[0][0]
            if u * leg.unit_notional > eff.limits.max_position_pct * self.req.capital + 1e-9:
                plan.rejection.append(
                    f"{g.key}: position {u * leg.unit_notional:,.2f} exceeds max_position_pct "
                    f"({eff.limits.max_position_pct:.0%} = {eff.limits.max_position_pct * self.req.capital:,.2f})"
                )
            liq = leg.liquidity_cap_units
            if u > liq + 1e-9:
                plan.rejection.append(
                    f"{g.key}: size {u:g} exceeds visible liquidity within the slippage band ({liq:g})"
                )
        if ev.violations:
            alpha = max_feasible_scale(groups, units, model.scen.weights, limits)
            plan.rejection.extend(f"fixed positions breach a limit: {v}" for v in ev.violations)
            plan.rejection.append(f"largest compliant scale for the requested positions: {alpha:.3f}x")
        self._round(plan, units, snaps)
        return plan

    # ------------------------------------------------------------------------------------------
    def _finalize(
        self, plan: Plan, snaps: dict[str, InstrumentSnapshot], model: ModelBuild, eff: Effective
    ) -> tuple[Any, list[AllocationLine], PortfolioMetrics]:
        req, scen = self.req, model.scen
        w = scen.weights
        limits = self._limits(eff)
        for _ in range(2):
            exact: dict[str, Leg] = {}
            for iid, (side, size) in plan.sizes.items():
                exact[iid] = self._rebuild(snaps[iid], side, size, model, eff) or plan.legs[iid]
            groups = [
                Group(key=iid, legs=[(leg, 1.0)], cluster=snaps[iid].underlying or iid) for iid, leg in exact.items()
            ]
            units = {iid: plan.sizes[iid][1] for iid in exact}
            ev = evaluate_units(groups, units, w, limits)
            if not ev.violations or req.fixed_positions:
                break
            alpha = max_feasible_scale(groups, units, w, limits)
            plan.binding = sorted(set(plan.binding + ev.violations))
            plan.scale *= alpha
            self._round(plan, {g.key: units[g.key] * alpha for g in groups}, snaps)
            if not plan.sizes:
                break
        plan.legs.update(exact)
        if not plan.sizes:
            return None, [], None  # type: ignore[return-value]
        if not req.fixed_positions and ev.ce <= 0:
            self.ctx.notice(
                "info",
                "no_positive_certainty_equivalent",
                f"certainty equivalent {ev.ce:,.2f} is not positive after costs: no position taken",
            )
            plan.sizes.clear()
            return None, [], None  # type: ignore[return-value]
        allocation = []
        cap_amt = req.capital
        for iid, (side, size) in sorted(plan.sizes.items()):
            leg = exact[iid]
            snap = snaps[iid]
            pnl = leg.pnl * size
            group = next((g for g in plan.groups if any(lg.instrument_id == iid for lg, _ in g.legs)), None)
            group_key = group.key if group else iid
            mult = next((m for lg, m in group.legs if lg.instrument_id == iid), 1.0) if group else 1.0
            group_units = size / mult if mult > 0 else size
            f_star, f_cap = plan.kelly.get(group_key, (None, None))
            binding = [
                name
                for name, cap in plan.caps.get(group_key, {}).items()
                if cap > 0 and abs(cap - group_units) / max(cap, 1e-12) < 0.02
            ]
            codes = []
            if "+" in group_key:
                codes.append(f"hedge group {group_key}")
            if leg.holds_to_settlement:
                codes.append("held to settlement")
            codes.extend(f"exit:{k}={v:.0%}" for k, v in leg.exit_reason_counts.items() if v > 0)
            allocation.append(
                AllocationLine(
                    instrument_id=iid,
                    venue=snap.venue,
                    kind=snap.kind,
                    side=side,
                    size=size,
                    entry_price_estimate=leg.entry_price,
                    notional=size * leg.unit_notional,
                    weight_of_capital=size * leg.unit_notional / cap_amt,
                    margin_required=size * leg.margin_per_unit,
                    expected_pnl=float(np.dot(pnl, w)),
                    worst_case_pnl=float(pnl[w > 1e-12].min()),
                    max_loss_bound=size * leg.max_loss_per_unit,
                    kelly_full_fraction=f_star,
                    kelly_cap_fraction=f_cap,
                    caps=plan.caps.get(group_key, {}),
                    binding_constraints=binding + (plan.binding if plan.scale < 0.999 else []),
                    fees_estimate=size
                    * (
                        leg.entry_fee_per_unit
                        + (leg.exit_cost_per_unit if leg.kind is InstrumentKind.PERPETUAL else 0.0)
                    ),
                    funding_estimate=size * leg.funding_per_unit_expected,
                    slippage_estimate=size * (leg.spread_per_unit + leg.slippage_per_unit),
                    rationale_codes=codes + leg.notes[:2],
                )
            )
        total_pnl = ev.pnl
        net: dict[str, float] = {}
        for iid, (side, size) in plan.sizes.items():
            snap = snaps[iid]
            key = snap.underlying or iid
            leg = exact[iid]
            sign = -1.0 if side in (Side.SHORT,) else 1.0
            net[key] = net.get(key, 0.0) + sign * size * leg.unit_notional
        venues: dict[str, float] = {}
        for iid, (_, size) in plan.sizes.items():
            v = snaps[iid].venue.value
            venues[v] = venues.get(v, 0.0) + size * exact[iid].unit_notional / cap_amt
        bound = sum(size * exact[iid].max_loss_per_unit for iid, (_, size) in plan.sizes.items())
        dd = ev.drawdown_p95
        from positionforge.risk import path_max_drawdown

        paths = np.zeros_like(next(iter(exact.values())).path)
        for iid, (_, size) in plan.sizes.items():
            paths = paths + exact[iid].path * size
        exp_dd = float(np.dot(path_max_drawdown(paths), w)) if plan.sizes else 0.0
        costs_total = sum(a.fees_estimate + a.slippage_estimate + max(a.funding_estimate, 0.0) for a in allocation)
        metrics = PortfolioMetrics(
            capital=cap_amt,
            pnl=stats(total_pnl, w, eff.limits.cvar_confidence),
            max_loss_bound=bound,
            drawdown_p95=dd,
            drawdown_limit=eff.limits.max_drawdown_pct * cap_amt,
            expected_max_drawdown=exp_dd,
            certainty_equivalent=ev.ce,
            expected_utility_gain=ev.ce,
            gross_exposure=ev.gross,
            net_exposure_by_underlying=net,
            concentration_by_cluster={k: v / cap_amt for k, v in ev.cluster_gross.items()},
            concentration_by_venue=venues,
            capital_used=ev.capital_used,
            costs_total=costs_total,
            scale_factor=plan.scale,
            binding_limits=plan.binding + ev.violations,
        )
        return ev, allocation, metrics

    def _rebuild(
        self, snap: InstrumentSnapshot, side: Side, size: float, model: ModelBuild, eff: Effective
    ) -> Leg | None:
        req, scen = self.req, model.scen
        if snap.kind is InstrumentKind.PERPETUAL:
            return perp_leg(
                snap,
                side,
                scen,
                ref_spot=model.ref_spot[snap.underlying or ""].value,
                eval_end=eff.eval_end,
                stop_loss_pct=eff.rules.stop_loss_pct,
                take_profit_pct=eff.rules.take_profit_pct,
                funding_override=req.costs.funding_rate_per_interval.get(snap.id),
                max_slippage_bps=req.costs.max_slippage_bps,
                participation=req.costs.max_book_participation,
                fixed_slippage_bps=req.costs.fixed_slippage_bps if req.costs.slippage_model == "fixed_bps" else None,
                gross_leverage_for_margin=float(req.execution.leverage),
                walk_size=size,
                limit_price=self._limit(snap, side),
            )
        prob = model.event_prob.get(snap.id, (0.5, ""))[0]
        return binary_leg(
            snap,
            side,
            scen,
            eval_end=eff.eval_end,
            event_key=snap.id,
            event_probability=prob,
            max_slippage_bps=req.costs.max_slippage_bps,
            participation=req.costs.max_book_participation,
            walk_size=size,
            limit_price=self._limit(snap, side),
        )

    # ------------------------------------------------------------------------------------------
    def _execution_label(self) -> tuple[ExecutionModeLabel | None, str]:
        ex = self.req.execution
        if not ex.submit:
            return (
                ExecutionModeLabel.PLAN_ONLY,
                "PLAN ONLY: orders were built and validated but not submitted (execution.submit=false).",
            )
        if ex.approved_plan:
            # A chat approval executes exactly the reviewed plan, and only once.
            if ex.approved_plan != plan_sha256(self.req):
                return None, (
                    "REFUSED: this request differs from the plan that was approved (execution.approved_plan does not "
                    "match), so nothing was submitted. Review the new plan and approve it."
                )
            done = find_by_request(self.ctx.settings.home / "positionforge" / "ledgers", self.req_hash)
            if done:
                return None, (
                    f"REFUSED: this approved plan was already executed as {done}; nothing was submitted again. "
                    "Ask for a fresh plan to trade again."
                )
        if self.mode == "paper":
            return ExecutionModeLabel.PAPER, (
                "PAPER: every order is simulated against the observed order book. No order reaches any venue; no funds move."
            )
        present, _ = testnet_exec.credentials_status(self.ctx, self.req_hash)
        replay = self.ctx.settings.data_mode is DataMode.FIXTURE
        if present:
            if replay:
                return ExecutionModeLabel.TESTNET, (
                    "TESTNET (replayed): the recorded 1024EX testnet replies are replayed in fixture mode; nothing is "
                    "sent. Every other venue is simulated on paper (labelled per order). No mainnet order route exists."
                )
            return ExecutionModeLabel.TESTNET, (
                "TESTNET: 1024EX testnet orders are signed and sent to api-testnet-stable.1024ex.com; every other venue "
                "is simulated on paper (labelled per order). No mainnet order route exists."
            )
        if ex.allow_paper_fallback:
            self.ctx.notice(
                "warning",
                "testnet_credentials_missing",
                "EX1024_TESTNET_API_KEY/SECRET are not configured; executed on paper as allow_paper_fallback permits",
            )
            return ExecutionModeLabel.PAPER, (
                "PAPER (testnet requested): 1024EX testnet credentials are not configured, so orders were simulated on paper "
                "because allow_paper_fallback=true."
            )
        when = " (as recorded)" if replay else ""
        return None, (
            f"REFUSED: testnet execution needs EX1024_TESTNET_API_KEY and EX1024_TESTNET_API_SECRET (environment or "
            f"~/.snowbank/secrets.env); none were configured{when}. Nothing was sent. Re-run with execution.mode='paper' "
            "or allow_paper_fallback=true."
        )

    def _execute(
        self, plan: Plan, snaps: dict[str, InstrumentSnapshot], eff: Effective, label: ExecutionModeLabel
    ) -> tuple[list[PaperOrder], list[FillRecord]]:
        orders: list[PaperOrder] = []
        fills: list[FillRecord] = []
        client: Ex1024TestnetClient | None = None

        def testnet_client() -> Ex1024TestnetClient:
            nonlocal client
            if client is None:
                client = Ex1024TestnetClient(self.ctx.settings, self.ctx.clock, transport=self.transport)
            return client

        try:
            for i, (iid, (side, size)) in enumerate(sorted(plan.sizes.items()), start=1):
                snap = snaps[iid]
                venue_mode = label
                if label is ExecutionModeLabel.TESTNET and snap.venue.value != "1024ex_testnet":
                    venue_mode = ExecutionModeLabel.PAPER
                order = build_order(
                    portfolio_id=self.portfolio_id,
                    index=i,
                    snapshot=snap,
                    side=side,
                    size=size,
                    request=self.req,
                    mode=venue_mode,
                    created_at=self.as_of,
                    leverage=self.req.execution.leverage,
                )
                reason = validate_order(order, snap, self.req, self.as_of, eff.allowed_venues)
                if reason:
                    orders.append(order.model_copy(update={"status": "rejected", "reject_reason": reason}))
                    self.ctx.notice("warning", "order_rejected", f"{order.client_order_id}: {reason}", [iid])
                    continue
                if venue_mode is ExecutionModeLabel.PLAN_ONLY:
                    orders.append(order)
                    continue
                if venue_mode is ExecutionModeLabel.PAPER:
                    done, new_fills = simulate_fill(order, snap, self.as_of)
                    orders.append(
                        done.model_copy(update={"execution_mode": ExecutionModeLabel.PAPER, "submission": "simulated"})
                    )
                    fills.extend(new_fills)
                    continue
                order, fill = self._send_testnet(order, i, snap, testnet_client)
                orders.append(order)
                if fill is not None:
                    fills.append(fill)
        finally:
            if client is not None:
                client.close()
        return orders, fills

    def _send_testnet(
        self, order: PaperOrder, index: int, snap: InstrumentSnapshot, client: Any
    ) -> tuple[PaperOrder, FillRecord | None]:
        path = "/api/v1/perp/orders" if snap.kind is InstrumentKind.PERPETUAL else "/api/v1/prediction/orders"
        try:
            key = testnet_exec.order_key(self.req_hash, index, snap.id)
            body = order.wire_payload or {}
            result, how, sent = testnet_exec.send(
                self.ctx, client, key, path, body, book_live=snap.data_status is DataStatus.LIVE
            )
        except TestnetUnavailable as exc:
            result, how, sent = testnet_exec.not_sent(exc.message), "not_sent", None
        if how == "replayed" and sent is not None:
            # report exactly what was sent at recording time, not what today's replayed book would give
            price = sent.get("price")
            order = order.model_copy(
                update={
                    "wire_payload": sent,
                    "limit_price": float(price) if price is not None else order.limit_price,
                }
            )
        reply = result.raw or None
        if not result.ok:
            self.ctx.notice(
                "warning", "testnet_order_not_filled", f"{order.client_order_id}: {result.error}", [snap.id]
            )
            return order.model_copy(
                update={
                    "status": "rejected",
                    "reject_reason": f"testnet: {result.error}",
                    "submission": how,
                    "venue_response": reply,
                }
            ), None
        filled = result.filled or 0.0
        status = "filled" if filled >= order.size - 1e-9 else ("partially_filled" if filled > 0 else "submitted")
        done = order.model_copy(
            update={
                "status": status,
                "venue_order_id": result.venue_order_id,
                "submission": how,
                "venue_response": reply,
                "reject_reason": result.error if status != "filled" else None,
            }
        )
        if filled <= 0:
            return done, None
        price = result.avg_price or order.limit_price or 0.0
        mid = _side_mid(snap, order.side)
        payout = snap.terms.payout_per_contract if snap.terms else 1.0
        return done, FillRecord(
            fill_id=f"{order.client_order_id}-t1",
            client_order_id=order.client_order_id,
            instrument_id=snap.id,
            venue=snap.venue,
            side=order.side,
            price=price,
            size=filled,
            notional=price * filled,
            fee=fee(snap.fee_model, price=price, size=filled, payout=payout),
            slippage_cost=abs(price - mid) * filled if mid is not None else 0.0,
            liquidity="taker",
            execution_mode=ExecutionModeLabel.TESTNET,
            filled_at=self.as_of,
            book_status=snap.data_status,
            book_retrieved_at=snap.books[0].provenance.retrieved_at if snap.books else None,
        )

    def _ledger(
        self,
        orders: list[PaperOrder],
        fills: list[FillRecord],
        snaps: dict[str, InstrumentSnapshot],
        eff: Effective,
        label: ExecutionModeLabel,
        decision: str,
    ) -> tuple[LedgerRef | None, Any]:
        if decision != "positions" or not orders or label is ExecutionModeLabel.PLAN_ONLY:
            return None, None  # plan-only runs never write a ledger
        root = self.ctx.settings.home / "positionforge" / "ledgers"
        ledger = Ledger(root, self.portfolio_id)
        instruments = []
        for s in snaps.values():
            instruments.append(
                {
                    "id": s.id,
                    "venue": s.venue.value,
                    "symbol": s.symbol,
                    "kind": s.kind.value,
                    "payout": s.terms.payout_per_contract if s.terms else 1.0,
                    "settlement_time": s.terms.settlement_time.isoformat()
                    if s.terms and s.terms.settlement_time
                    else None,
                    "funding_interval_hours": s.funding_interval_hours,
                    "fee_model": s.fee_model.model_dump(mode="json"),
                    "terms_sha256": content_hash(
                        s.terms.model_dump(mode="json", exclude={"quotes", "inference_source"})
                    )
                    if s.terms
                    else None,
                    "rule_text_sha256": _rule_hash(self.data[s.id].rule_text),
                }
            )
        ledger.append(
            "portfolio_created",
            {
                "portfolio_id": self.portfolio_id,
                "portfolio_name": self.req.portfolio_name,
                "capital": self.req.capital,
                "currency": self.req.currency,
                "execution_mode": label.value,
                "as_of": self.as_of.isoformat(),
                "request_sha256": self.req_hash,
                "request_id": self.ctx.request_id,
                "instrument_refs": [r.model_dump(mode="json") for r in self.req.instruments],
                "instruments": instruments,
                "rules": {
                    "stop_loss_pct": eff.rules.stop_loss_pct,
                    "take_profit_pct": eff.rules.take_profit_pct,
                    "time_stop": eff.time_stop.isoformat(),
                    "rebalance_price_move_pct": eff.rules.rebalance_price_move_pct,
                },
                "limits": eff.limits.model_dump(mode="json"),
                **({"approved_plan": self.req.execution.approved_plan} if self.req.execution.approved_plan else {}),
                **(
                    {"pretrade_checks": [c.model_dump(mode="json") for c in self.req.pretrade_checks]}
                    if self.req.pretrade_checks
                    else {}
                ),
            },
            self.as_of,
        )
        fills_by_order = {f.client_order_id: f for f in fills}
        for order in orders:
            ledger.append("order_placed", order.model_dump(mode="json"), self.as_of)
            fill = fills_by_order.get(order.client_order_id)
            if fill is not None:
                mid = _side_mid(snaps[fill.instrument_id], fill.side)
                ledger.append(
                    "fill", {**fill.model_dump(mode="json"), "mid_at_fill": mid, "closing": False}, self.as_of
                )
        for iid, s in snaps.items():
            if s.kind is InstrumentKind.BINARY and any(f.instrument_id == iid for f in fills):
                ledger.append(
                    "settlement",
                    {
                        "instrument_id": iid,
                        "status": "pending",
                        "settlement_time": s.terms.settlement_time.isoformat()
                        if s.terms and s.terms.settlement_time
                        else None,
                    },
                    self.as_of,
                )
        values = {}
        for f in fills:
            values[f.instrument_id] = _side_mid(snaps[f.instrument_id], f.side)
        if values:
            ledger.append(
                "mark", {"as_of": self.as_of.isoformat(), "values": values, "source": "decision-time books"}, self.as_of
            )
        state = replay(ledger.events())
        seq, head = ledger.head()
        return (
            LedgerRef(
                portfolio_id=self.portfolio_id,
                path=f"positionforge/ledgers/{self.portfolio_id}.jsonl",  # relative to SNOWBANK_HOME
                events_written=seq,
                head_hash=head,
            ),
            state,
        )

    def _positions(
        self, state: Any, snaps: dict[str, InstrumentSnapshot], label: ExecutionModeLabel
    ) -> tuple[list[PositionState], PnLSummary | None, list[AttributionLine]]:
        if state is None:
            return [], None, []
        positions = [
            PositionState(
                instrument_id=iid,
                side=Side(p.side),
                size=p.qty,
                avg_entry_price=p.avg_entry,
                mark_price=p.mark,
                unrealized_pnl=p.unrealized,
                realized_pnl=p.total - p.unrealized,
                fees_paid=p.fees,
                funding_paid=p.funding,
                execution_mode=ExecutionModeLabel(p.execution_mode),
            )
            for iid, p in sorted(state.positions.items())
        ]
        results = PnLSummary(
            as_of=self.as_of,
            realized_pnl=state.realized,
            unrealized_pnl=state.unrealized,
            fees_paid=state.fees,
            funding_paid=state.funding,
            cash=state.cash,
            equity=state.equity,
            note="replayed from the event ledger at decision time: spread, slippage and entry fees are realised immediately",
        )
        rows = [AttributionLine(basis="realized_to_date", **r) for r in attribution(state)]  # type: ignore[arg-type]
        return positions, results, rows

    def _expected_attribution(self, plan: Plan) -> list[AttributionLine]:
        out = []
        for iid, (_, size) in sorted(plan.sizes.items()):
            leg = plan.legs[iid]
            weights = self._weights
            total = float(np.dot(leg.pnl, weights)) * size
            fees = size * (
                leg.entry_fee_per_unit + (leg.exit_cost_per_unit if leg.kind is InstrumentKind.PERPETUAL else 0.0)
            )
            slip = size * (leg.spread_per_unit + leg.slippage_per_unit)
            funding = size * leg.funding_per_unit_expected
            gross = total + fees + slip + funding
            out.append(
                AttributionLine(
                    instrument_id=iid,
                    price_pnl=0.0 if leg.holds_to_settlement else gross,
                    funding_pnl=-funding,
                    fees=fees,
                    slippage=slip,
                    settlement_pnl=gross if leg.holds_to_settlement else 0.0,
                    total=total,
                    basis="expected_at_horizon",
                )
            )
        return out

    def _settlements(
        self, plan: Plan, snaps: dict[str, InstrumentSnapshot], label: ExecutionModeLabel
    ) -> list[SettlementRecord]:
        out = []
        for iid, (_, size) in sorted(plan.sizes.items()):
            snap = snaps[iid]
            if snap.kind is not InstrumentKind.BINARY:
                continue
            terms = snap.terms
            out.append(
                SettlementRecord(
                    instrument_id=iid,
                    status="pending",
                    settlement_time=terms.settlement_time if terms else None,
                    outcome=None,
                    payout_per_contract=terms.payout_per_contract if terms else 1.0,
                    contracts=size,
                    amount=None,
                    source=(terms.reference_index or terms.settlement_source or "unknown") if terms else "unknown",
                    execution_mode=label,
                )
            )
        return out

    def _triggers(
        self, plan: Plan, snaps: dict[str, InstrumentSnapshot], eff: Effective, hedges: list[HedgeAssessment]
    ) -> list[Trigger]:
        out: list[Trigger] = []
        rules = eff.rules
        for iid, (side, size) in sorted(plan.sizes.items()):
            leg = plan.legs[iid]
            snap = snaps[iid]
            limit_txt = f"{leg.entry_price:.6g}"
            out.append(
                Trigger(
                    id=f"entry-{iid}",
                    kind="entry",
                    instrument_id=iid,
                    condition=f"fill {side.value} {size:g} at or better than {limit_txt} (IOC remainder cancelled)",
                    level=leg.entry_price,
                    action="enter position",
                )
            )
            if leg.kind is InstrumentKind.PERPETUAL:
                d = 1.0 if side is Side.LONG else -1.0
                if rules.stop_loss_pct:
                    lvl = leg.entry_price * (1 - d * rules.stop_loss_pct)
                    op = "<=" if d > 0 else ">="
                    out.append(
                        Trigger(
                            id=f"stop-{iid}",
                            kind="stop_loss",
                            instrument_id=iid,
                            condition=f"{snap.symbol} mark {op} {lvl:.6g}",
                            level=lvl,
                            action=f"close {iid} at market (reduce-only)",
                        )
                    )
                if rules.take_profit_pct:
                    lvl = leg.entry_price * (1 + d * rules.take_profit_pct)
                    op = ">=" if d > 0 else "<="
                    out.append(
                        Trigger(
                            id=f"tp-{iid}",
                            kind="take_profit",
                            instrument_id=iid,
                            condition=f"{snap.symbol} mark {op} {lvl:.6g}",
                            level=lvl,
                            action=f"close {iid}",
                        )
                    )
                move = rules.rebalance_price_move_pct
                out.append(
                    Trigger(
                        id=f"rebalance-{iid}",
                        kind="rebalance",
                        instrument_id=iid,
                        condition=f"|mark / {leg.entry_price:.6g} - 1| >= {move:g} or funding rate changes sign",
                        level=None,
                        action="re-run PositionForge with the ledger marks and resize",
                    )
                )
            elif snap.terms and snap.terms.settlement_time:
                out.append(
                    Trigger(
                        id=f"settle-{iid}",
                        kind="settlement",
                        instrument_id=iid,
                        condition=f"settlement observed at {snap.terms.settlement_time.isoformat()}",
                        at_time=snap.terms.settlement_time,
                        action="record the venue result in the settlement ledger (positionforge ledger mark)",
                    )
                )
        if plan.sizes:
            out.append(
                Trigger(
                    id="time-stop",
                    kind="time_stop",
                    instrument_id=None,
                    condition=f"time >= {eff.eval_end.isoformat()}",
                    at_time=eff.eval_end,
                    action="close every open position that has not settled",
                )
            )
            out.append(
                Trigger(
                    id="terms-change",
                    kind="rebalance",
                    instrument_id=None,
                    condition="any contract's settlement terms hash differs from the ledger record",
                    action="stop adding risk; re-run hedge validation",
                )
            )
        for h in hedges:
            if h.accepted:
                h_snap = snaps[h.hedge]
                if h_snap.terms and h_snap.terms.settlement_time:
                    out.append(
                        Trigger(
                            id=f"hedge-expiry-{h.hedge}",
                            kind="hedge_expiry",
                            instrument_id=h.hedge,
                            condition=f"hedge settles at {h_snap.terms.settlement_time.isoformat()}",
                            at_time=h_snap.terms.settlement_time,
                            action=f"close or re-hedge {h.primary} when the hedge settles",
                        )
                    )
        if self.req.horizon.decision_deadline:
            out.append(
                Trigger(
                    id="deadline",
                    kind="deadline",
                    instrument_id=None,
                    condition=f"time > {self.req.horizon.decision_deadline.isoformat()}",
                    at_time=self.req.horizon.decision_deadline,
                    action="cancel unfilled orders; place no new ones",
                )
            )
        return out

    def _assumptions(self, snaps: dict[str, InstrumentSnapshot], model: ModelBuild, eff: Effective) -> None:
        add = self.assumptions.append
        for u, spot in model.ref_spot.items():
            add(
                Assumption(
                    name=f"{u} scenario anchor",
                    value=f"{spot.value:.6g}",
                    source="observed",
                    detail=f"{spot.provenance.source} {spot.provenance.note or ''}".strip(),
                )
            )
            vsrc, window = model.vol_source.get(u, ("default", None))
            spec = model.scen.specs.get(u)
            if spec:
                add(
                    Assumption(
                        name=f"{u} volatility (annualised)",
                        value=f"{spec.sigma:.4f}",
                        source="observed"
                        if vsrc == "observed_realized"
                        else ("request" if vsrc == "request" else "default_assumption"),
                        detail=window,
                    )
                )
        add(Assumption(name="correlation", value=model.correlation_note, source="derived"))
        for iid, (p, why) in model.event_prob.items():
            add(
                Assumption(
                    name=f"{iid} event probability",
                    value=f"{p:.4f}",
                    source="request" if why.startswith("buyer") else "observed",
                    detail=why,
                )
            )
        for s in snaps.values():
            if s.kind is InstrumentKind.REFERENCE or s.data_status is DataStatus.UNAVAILABLE:
                continue
            add(
                Assumption(
                    name=f"{s.id} fee model", value=s.fee_model.kind, source=s.fee_model.source, detail=s.fee_model.note
                )
            )
            if s.kind is InstrumentKind.PERPETUAL:
                rate = self.req.costs.funding_rate_per_interval.get(s.id)
                add(
                    Assumption(
                        name=f"{s.id} funding",
                        value=f"{(rate if rate is not None else (s.funding_rate.value if s.funding_rate else 0.0)):.8f} per {s.funding_interval_hours or 8:g}h",
                        source="request"
                        if rate is not None
                        else ("observed" if s.funding_rate else "default_assumption"),
                        detail="current rate assumed to persist over the holding period",
                    )
                )
                if s.underlying in model.ref_spot and s.reference_price:
                    basis = s.reference_price.value / model.ref_spot[s.underlying].value - 1
                    add(
                        Assumption(
                            name=f"{s.id} venue basis",
                            value=f"{basis * 1e4:.2f} bps",
                            source="observed",
                            detail="venue mark vs reference held constant through the horizon",
                        )
                    )
        add(
            Assumption(
                name="index basis at settlement",
                value=f"{self.req.costs.source_basis_vol_bps:g} bps std-dev",
                source="request",
                detail="different settlement indices diverge by this much at the settlement instant",
            )
        )
        add(
            Assumption(
                name="stops",
                value=f"evaluated on a {len(model.scen.stamps)}-point grid",
                source="derived",
                detail="intra-step gaps beyond a stop are captured as gap losses",
            )
        )
        add(Assumption(name="exit costs", value="observed half-spread plus taker fee", source="observed"))

    def _status(self, decision: str, snaps: dict[str, InstrumentSnapshot]) -> ResultStatus:
        if decision == "rejected":
            return ResultStatus.REJECTED
        tradable = [s for s in snaps.values() if s.kind is not InstrumentKind.REFERENCE]
        if tradable and all(s.data_status is DataStatus.UNAVAILABLE for s in tradable):
            return ResultStatus.INSUFFICIENT_EVIDENCE
        partial = any(s.data_status is DataStatus.UNAVAILABLE for s in snaps.values()) or any(
            c.source is InferenceSource.UNAVAILABLE for c in self.ctx.engine.calls
        )
        return ResultStatus.PARTIAL if partial else ResultStatus.COMPLETE

    def _narrative(
        self,
        decision: str,
        label: ExecutionModeLabel,
        allocation: list[AllocationLine],
        metrics: PortfolioMetrics | None,
        hedges: list[HedgeAssessment],
        triggers: list[Trigger],
        views: list[ResolvedView],
        rejection: list[str],
        plan: Plan,
        orders: list[PaperOrder],
    ) -> Narrative:
        def r(x: float | None, nd: int = 2) -> float | None:
            return None if x is None else round(float(x), nd)

        facts: dict[str, Any] = {
            "decision": decision,
            "execution_mode": label.value if decision == "positions" else "plan_only",
            "capital": r(self.req.capital),
            "currency": self.req.currency,
            "as_of": self.as_of.isoformat(),
            "allocation": [
                {
                    "instrument": a.instrument_id,
                    "role": next(
                        (
                            (
                                "hedge leg (protection; may cost expected value)"
                                if a.instrument_id == g.key.split("+")[1]
                                else "primary leg of a hedged pair"
                            )
                            for g in plan.groups
                            if "+" in g.key and a.instrument_id in g.key.split("+")
                        ),
                        "standalone position",
                    ),
                    "side": a.side.value if a.side else None,
                    "size": r(a.size, 6),
                    "notional": r(a.notional),
                    "expected_pnl": r(a.expected_pnl),
                    "worst_case_pnl": r(a.worst_case_pnl),
                    "max_loss_bound": r(a.max_loss_bound),
                }
                for a in allocation
            ],
            "metrics": None
            if metrics is None
            else {
                "expected_pnl": r(metrics.pnl.expected),
                "p05_pnl": r(metrics.pnl.p05),
                "cvar": r(metrics.pnl.cvar),
                "worst_case_pnl": r(metrics.pnl.worst_case),
                "probability_of_loss": r(metrics.pnl.probability_of_loss, 4),
                "drawdown_p95": r(metrics.drawdown_p95),
                "drawdown_limit": r(metrics.drawdown_limit),
                "certainty_equivalent": r(metrics.certainty_equivalent),
                "scale_factor": r(metrics.scale_factor, 4),
                "binding_limits": metrics.binding_limits,
            },
            "hedges": [
                {
                    "primary": h.primary,
                    "hedge": h.hedge,
                    "verdict": h.verdict.value,
                    "reasons": h.reasons,
                    "ratio": r(h.ratio, 6),
                }
                for h in hedges
            ],
            "views": [
                {
                    "instrument": v.instrument_id,
                    "buyer_probability": r(v.user_probability, 4),
                    "model_probability": r(v.model_probability, 4),
                    "market_mid": r(v.market_implied_mid, 4),
                }
                for v in views
            ],
            "triggers": [
                {"kind": t.kind, "instrument": t.instrument_id, "condition": t.condition} for t in triggers[:12]
            ],
            "not_traded": plan.no_edge,
            "rejection_reasons": rejection,
            "orders": [
                {
                    "instrument": o.instrument_id,
                    "mode": o.execution_mode.value,
                    "status": o.status,
                    # mode-invariant: a live submission and its fixture replay are the same event
                    "routing": ROUTING_FACT.get(o.submission or "", "planned only"),
                    "venue_reply": o.reject_reason,
                }
                for o in orders
            ],
        }
        facts["reporting_conventions"] = {
            "percentiles": [5, 50, 95],
            "cvar_confidence": self.req.limits.cvar_confidence,
        }
        numbers = fact_numbers(facts)
        grounded = run_grounded(
            self.ctx.engine,
            lambda fb: narrative_task(facts, fb),
            lambda out: [out.summary, out.hedge_reasoning, *out.key_risks, out.plan_changes_if],
            numbers,
        )
        if grounded.narrative.source is InferenceSource.UNAVAILABLE:
            self.ctx.notice("warning", "inference_unavailable", grounded.narrative.note or "narrative unavailable")
        elif grounded.narrative.grounding == "withheld":
            self.ctx.notice("warning", "narrative_withheld", grounded.narrative.note or "narrative withheld")
        return grounded.narrative

    def _scenario_summary(self, model: ModelBuild, eff: Effective) -> ScenarioModel:
        scen = model.scen
        unders = []
        for u, spec in scen.specs.items():
            s = scen.prices[u]
            terminal = s[:, scen.eval_index]
            years = max(scen.years[scen.eval_index], 1e-9)
            implied = float(np.log(max(np.dot(terminal, scen.weights) / spec.spot, 1e-12)) / years)
            vsrc, window = model.vol_source.get(u, ("default", None))
            unders.append(
                UnderlyingModel(
                    underlying=u,
                    spot=model.ref_spot[u],
                    volatility_annualized=spec.sigma,
                    volatility_source="request"
                    if vsrc == "request"
                    else "default"
                    if vsrc == "default"
                    else "observed_realized",
                    realized_vol_window=window,
                    drift_annualized_posterior=implied,
                    expected_return_to_time_stop=float(np.dot(terminal, scen.weights) / spec.spot - 1.0),
                    views_applied=[
                        lbl for lbl, *_ in scen.residuals if f"[{u}]" in lbl or f"{u} " in lbl or f"[{u}" in lbl
                    ][:8],
                )
            )
        return ScenarioModel(
            method="correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling",
            scenario_count=scen.n,
            steps=len(scen.stamps) - 1,
            rng_seed=scen.seed,
            underlyings=unders,
            independent_events=sorted(scen.events),
            view_residuals=[ViewResidual(view=lbl, target=t, achieved=a, prior=p) for lbl, t, a, p in scen.residuals],
            effective_sample_size=scen.effective_sample_size(),
            entropy_pooling_converged=scen.converged,
            equations=[
                "ln S(t+dt) = ln S(t) + (mu - sigma^2/2) dt + sigma sqrt(dt) Z,  Z ~ N(0, Corr)",
                "settlement value on index I at t: S(t) exp(e_I,t),  e ~ N(0, b^2), e = 0 for the "
                + (
                    "Binance reference"
                    if all(s.reference_source == "binance" for s in scen.specs.values())
                    else "underlying's scenario anchor"
                ),
                "q = argmin KL(q || p) s.t. E_q[g_j] = v_j  (entropy pooling)",
                "CE = -(C / gamma) ln E_q[exp(-gamma X / C)]",
                "binary Kelly f* = (p - c) / (1 - c);  linear Kelly f* = E[r] / Var[r];  cap = kelly_fraction x f*",
                "CVaR_c = E_q[X | X in worst (1 - c) tail]",
            ],
        )
