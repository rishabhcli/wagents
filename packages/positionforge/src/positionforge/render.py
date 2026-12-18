"""Markdown portfolio report."""

from __future__ import annotations

from snowbank_core.render import (
    esc,
    metadata_section,
    money,
    notices_section,
    num,
    pct,
    provenance_line,
    status,
    table,
    ts,
)

from positionforge.schemas import ExecutionModeLabel, InstrumentKind, PositionForgeResponse

NO_ORDER_BANNER = "NO ORDERS — the decision is no position or a rejection; nothing was submitted or simulated."
BANNER = {
    ExecutionModeLabel.PAPER: "PAPER EXECUTION — simulated fills against observed books; no order reached any venue; no funds moved.",
    ExecutionModeLabel.TESTNET: "TESTNET EXECUTION — 1024EX testnet only; other venues simulated on paper; no mainnet route exists.",
    ExecutionModeLabel.PLAN_ONLY: "PLAN ONLY — nothing was submitted or simulated as filled.",
}


def _size(kind: InstrumentKind, value: float) -> str:
    return f"{value:,.0f}" if kind is InstrumentKind.BINARY else f"{value:,.6g}"


def render_markdown(r: PositionForgeResponse) -> str:
    cur = r.currency
    out: list[str] = [
        f"# PositionForge · {esc(r.portfolio_name)}",
        "",
        f"> **{BANNER[r.execution_mode] if r.decision == 'positions' else NO_ORDER_BANNER}**",
        *(
            []  # the paper banner already says everything the paper notice says
            if r.decision == "positions" and r.execution_mode is ExecutionModeLabel.PAPER
            else [f"> {esc(r.execution_notice)}"]
        ),
        "",
        f"**Status:** `{r.status.value}` · **Decision:** `{r.decision}` · **Capital:** {money(r.capital, cur)} "
        f"· **As of:** {ts(r.metadata.as_of)} · **Portfolio:** `{r.portfolio_id}`",
        "",
    ]
    if r.rejection_reasons:
        out += ["## Why this portfolio was rejected", ""]
        out += [f"- {esc(x)}" for x in r.rejection_reasons]
        out.append("")
    if r.narrative.text:
        out += [
            "## Summary",
            "",
            r.narrative.text,
            "",
            f"_Narrative: {r.narrative.source.value}, numbers verified against computed facts._",
            "",
        ]
    else:
        out += [
            "## Summary",
            "",
            f"_Narrative {r.narrative.grounding}: {esc(r.narrative.note or 'not available')}._",
            "",
        ]

    m = r.metrics
    if m is not None:
        out += ["## Risk and return (scenario-weighted, at the time stop)", ""]
        out.append(
            table(
                ["Metric", "Value"],
                [
                    ["Expected P&L", money(m.pnl.expected, cur)],
                    ["Median P&L", money(m.pnl.median, cur)],
                    ["5th / 95th percentile", f"{money(m.pnl.p05, cur)} / {money(m.pnl.p95, cur)}"],
                    [
                        "Worst scenario / best scenario",
                        f"{money(m.pnl.worst_case, cur)} / {money(m.pnl.best_case, cur)}",
                    ],
                    ["CVaR (tail mean)", money(m.pnl.cvar, cur)],
                    ["Probability of loss", pct(m.pnl.probability_of_loss, 1)],
                    ["Max-loss bound (analytic)", money(m.max_loss_bound, cur)],
                    ["P95 path drawdown vs limit", f"{money(m.drawdown_p95, cur)} vs {money(m.drawdown_limit, cur)}"],
                    ["Expected max drawdown", money(m.expected_max_drawdown, cur)],
                    ["Certainty equivalent (CARA)", money(m.certainty_equivalent, cur)],
                    ["Gross exposure / capital used", f"{money(m.gross_exposure, cur)} / {money(m.capital_used, cur)}"],
                    ["Estimated costs (fees + spread/slippage + funding)", money(m.costs_total, cur)],
                    ["Risk scale applied", num(m.scale_factor, 3)],
                ],
            )
        )
        if m.binding_limits:
            out += ["", "Binding limits: " + "; ".join(esc(b) for b in m.binding_limits)]
        out += [
            "",
            "Concentration by cluster: " + ", ".join(f"{k} {pct(v, 1)}" for k, v in m.concentration_by_cluster.items()),
        ]
        out += [
            "Concentration by venue: " + ", ".join(f"{k} {pct(v, 1)}" for k, v in m.concentration_by_venue.items()),
            "",
        ]

    if r.allocation:
        out += ["## Allocation", ""]
        out.append(
            table(
                [
                    "Instrument",
                    "Venue",
                    "Side",
                    "Size",
                    "Entry est.",
                    "Notional/premium",
                    "Weight",
                    "E[P&L]",
                    "Worst",
                    "Max-loss bound",
                    "Kelly f* / cap (group)",
                ],
                [
                    [
                        a.instrument_id,
                        a.venue.value,
                        a.side.value if a.side else "—",
                        _size(a.kind, a.size),
                        num(a.entry_price_estimate, 6),
                        money(a.notional, cur),
                        pct(a.weight_of_capital, 1),
                        money(a.expected_pnl, cur),
                        money(a.worst_case_pnl, cur),
                        money(a.max_loss_bound, cur),
                        f"{num(a.kelly_full_fraction, 3)} / {num(a.kelly_cap_fraction, 3)}",
                    ]
                    for a in r.allocation
                ],
            )
        )
        out.append("")
        for a in r.allocation:
            caps = ", ".join(f"{k} {v:,.4g}" for k, v in a.caps.items())
            notes = "; ".join(esc(c) for c in a.rationale_codes)
            out.append(
                f"- **{a.instrument_id}** caps (units): {caps}. Costs: fees {money(a.fees_estimate, cur)}, "
                f"spread/slippage {money(a.slippage_estimate, cur)}, funding {money(a.funding_estimate, cur)}. {notes}"
            )
        out.append("")
    elif r.decision == "no_position":
        out += [
            "## Allocation",
            "",
            "**No position.** Nothing clears the edge, utility and risk tests after costs.",
            "",
        ]
    if r.not_traded:
        out += ["Not traded:", *[f"- **{esc(n.key)}**: {esc(n.reason)}" for n in r.not_traded], ""]

    if r.orders:
        out += ["## Exact orders", ""]
        out.append(
            table(
                [
                    "Client order id",
                    "Mode",
                    "Venue",
                    "Symbol",
                    "Action",
                    "Side",
                    "Type",
                    "Limit",
                    "Size",
                    "TIF",
                    "Sent",
                    "Status",
                ],
                [
                    [
                        o.client_order_id,
                        o.execution_mode.value.upper(),
                        o.venue.value,
                        o.venue_symbol,
                        o.action,
                        o.side.value,
                        o.order_type,
                        num(o.limit_price, 6),
                        f"{o.size:,.6g}",
                        o.time_in_force,
                        o.submission or "-",
                        o.status + (f" ({o.reject_reason})" if o.reject_reason else ""),
                    ]
                    for o in r.orders
                ],
            )
        )
        out.append("")
        sent = [o for o in r.orders if o.submission in ("sent", "replayed")]
        for o in sent:
            how = "sent to" if o.submission == "sent" else "replayed from the recording of"
            out.append(
                f"- `{o.client_order_id}` was {how} the 1024EX testnet (api-testnet-stable.1024ex.com): "
                f"{o.status}{f', venue order id {o.venue_order_id}' if o.venue_order_id else ''}"
                f"{f' - venue reply: {esc(o.reject_reason)}' if o.reject_reason else ''}."
            )
        if sent:
            out.append("")
    if r.fills:
        out += ["## Fill ledger", ""]
        out.append(
            table(
                ["Fill", "Mode", "Instrument", "Side", "Price", "Size", "Notional", "Fee", "Slippage vs mid", "Book"],
                [
                    [
                        f.fill_id,
                        f.execution_mode.value.upper(),
                        f.instrument_id,
                        f.side.value,
                        num(f.price, 6),
                        f"{f.size:,.6g}",
                        money(f.notional, cur),
                        money(f.fee, cur, 4),
                        money(f.slippage_cost, cur, 4),
                        f"{status(f.book_status)} {ts(f.book_retrieved_at)}",
                    ]
                    for f in r.fills
                ],
            )
        )
        out.append("")
    if r.settlements:
        out += ["## Settlement ledger", ""]
        out.append(
            table(
                ["Instrument", "Status", "Settles at", "Contracts", "Payout/contract", "Index/source", "Mode"],
                [
                    [
                        s.instrument_id,
                        s.status,
                        ts(s.settlement_time),
                        f"{s.contracts:,.0f}",
                        num(s.payout_per_contract, 2),
                        s.source,
                        s.execution_mode.value.upper(),
                    ]
                    for s in r.settlements
                ],
            )
        )
        out.append("")
    if r.results:
        res = r.results
        out += [
            "## Results at decision time",
            "",
            f"Equity {money(res.equity, cur)} · cash {money(res.cash, cur)} · realised {money(res.realized_pnl, cur)} · "
            f"unrealised {money(res.unrealized_pnl, cur)} · fees {money(res.fees_paid, cur)} · funding {money(res.funding_paid, cur)}",
            f"_{esc(res.note)}_",
            "",
        ]
    if r.positions:
        out.append(
            table(
                ["Position", "Mode", "Side", "Size", "Avg entry", "Mark", "Unrealised", "Fees"],
                [
                    [
                        p.instrument_id,
                        p.execution_mode.value.upper(),
                        p.side.value,
                        f"{p.size:,.6g}",
                        num(p.avg_entry_price, 6),
                        num(p.mark_price, 6),
                        money(p.unrealized_pnl, cur),
                        money(p.fees_paid, cur, 4),
                    ]
                    for p in r.positions
                ],
            )
        )
        out.append("")

    if r.hedges:
        out += ["## Hedge validation", ""]
        for h in r.hedges:
            verdict = h.verdict.value.upper()
            out.append(
                f"### {h.primary} ← {h.hedge} ({h.relation}): **{verdict}**{' — accepted' if h.accepted else ' — not accepted'}"
            )
            out += [f"- {esc(x)}" for x in h.reasons]
            if h.ratio is not None:
                out.append(f"- Ratio {num(h.ratio, 6)} hedge units per primary unit ({esc(h.ratio_method or '')})")
            if h.unhedged_pnl_p05 is not None and h.hedged_pnl_p05 is not None:
                out.append(
                    f"- Per-unit 5th percentile P&L: unhedged {num(h.unhedged_pnl_p05, 4)}, hedged {num(h.hedged_pnl_p05, 4)}"
                )
            if h.basis_risk_note:
                out.append(f"- Basis: {esc(h.basis_risk_note)}")
            out.append("")
            out.append(
                table(
                    ["Term", h.primary, h.hedge, "Match"],
                    [
                        [
                            c.attribute,
                            c.primary or "—",
                            c.hedge or "—",
                            "✓"
                            if c.match
                            else (
                                "✗"
                                if c.match is False
                                else ("n/a" if (c.primary is None) != (c.hedge is None) else "?")
                            ),
                        ]
                        for c in h.comparisons
                    ],
                )
            )
            out.append("")

    if r.triggers:
        out += ["## Entry, exit, rebalance and time-stop triggers", ""]
        out.append(
            table(
                ["Trigger", "Kind", "Instrument", "Condition", "Action"],
                [[t.id, t.kind, t.instrument_id or "portfolio", t.condition, t.action] for t in r.triggers],
            )
        )
        out.append("")

    if r.views:
        out += ["## Views vs market", ""]
        out.append(
            table(
                [
                    "Contract",
                    "Buyer P(YES)",
                    "View source / age",
                    "Model P(YES)",
                    "YES bid / ask",
                    "Edge YES / NO after costs",
                ],
                [
                    [
                        v.instrument_id,
                        num(v.user_probability, 3),
                        f"{v.user_source or '—'} / {num(v.view_age_hours, 1)} h",
                        num(v.model_probability, 3),
                        f"{num(v.market_yes_bid, 3)} / {num(v.market_yes_ask, 3)}",
                        f"{num(v.edge_yes_after_costs, 4)} / {num(v.edge_no_after_costs, 4)}",
                    ]
                    for v in r.views
                ],
            )
        )
        out.append("")

    if r.scenario_model:
        sm = r.scenario_model
        out += [
            "## Scenario model",
            "",
            f"{esc(sm.method)}. {sm.scenario_count:,} scenarios × {sm.steps} steps, seed `{sm.rng_seed}`, effective sample "
            f"size {sm.effective_sample_size:,.0f}, entropy pooling {'converged' if sm.entropy_pooling_converged else 'NOT fully converged (see residuals)'}.",
            "",
        ]
        out.append(
            table(
                ["Underlying", "Anchor", "Vol (ann.)", "Vol source", "E[return] to time stop", "Drift (ann.)"],
                [
                    [
                        u.underlying,
                        f"{num(u.spot.value, 6)} ({u.spot.provenance.source}, {status(u.spot.provenance.data_status)})",
                        pct(u.volatility_annualized, 1),
                        u.realized_vol_window or u.volatility_source,
                        pct(u.expected_return_to_time_stop, 2),
                        pct(u.drift_annualized_posterior, 1),
                    ]
                    for u in sm.underlyings
                ],
            )
        )
        if sm.view_residuals:
            out += [
                "",
                table(
                    ["View", "Target", "Achieved", "Prior"],
                    [[v.view, num(v.target, 4), num(v.achieved, 4), num(v.prior, 4)] for v in sm.view_residuals],
                ),
            ]
        out += ["", "Equations:", *[f"- `{e}`" for e in sm.equations], ""]

    if r.attribution:
        out += ["## Attribution", ""]
        out.append(
            table(
                ["Instrument", "Basis", "Price", "Funding", "Fees", "Spread/slippage", "Settlement", "Total"],
                [
                    [
                        a.instrument_id,
                        a.basis,
                        money(a.price_pnl, cur),
                        money(a.funding_pnl, cur),
                        money(-a.fees, cur),
                        money(-a.slippage, cur),
                        money(a.settlement_pnl, cur),
                        money(a.total, cur),
                    ]
                    for a in r.attribution
                ],
            )
        )
        out.append("")

    out += ["## Instruments and provenance", ""]
    rows = []
    for s in r.instruments:
        ref = s.reference_price
        rows.append(
            [
                s.id,
                s.display_name,
                s.kind.value,
                s.status,
                status(s.data_status),
                num(ref.value, 6) if ref else "n/a",
                provenance_line(ref.provenance) if ref else "—",
            ]
        )
    out.append(table(["Id", "Instrument", "Kind", "Status", "Data", "Reference", "Provenance"], rows))
    out.append("")
    for s in r.instruments:
        if s.terms and s.kind is InstrumentKind.BINARY:
            t = s.terms
            out.append(
                f"- **{s.id} terms** ({t.terms_source}; extraction {t.inference_source or 'n/a'}): "
                f"{t.underlying or '?'} {t.comparator or '?'} {num(t.strike, 2) if t.strike else '—'} on "
                f"{esc(t.reference_index or t.settlement_source or 'unknown index')} at {ts(t.settlement_time)}"
                f"{f' (avg {t.averaging_window_seconds}s)' if t.averaging_window_seconds else ''}."
            )
            for q in t.quotes[:3]:
                out.append(f"  - {'verified' if q.verified else 'UNVERIFIED'} `{q.field}`: “{esc(q.quote[:220])}”")
            for amb in t.ambiguities[:3]:
                out.append(f"  - ambiguity: {esc(amb)}")
        if s.issues:
            out.append(f"- {s.id} issues: " + "; ".join(esc(i) for i in s.issues[:4]))
    out.append("")
    out += ["## Sources", ""]
    out.append(
        table(
            ["Source", "Resource", "Status", "Retrieved", "Latency", "Note"],
            [
                [
                    x.source,
                    x.resource,
                    status(x.status),
                    ts(x.retrieved_at),
                    num(x.latency_ms, 0),
                    x.error or (f"fixture {x.fixture_id}" if x.fixture_id else ""),
                ]
                for x in r.sources
            ],
        )
    )
    out.append("")
    out += ["## Assumptions", ""]
    out.append(
        table(
            ["Assumption", "Value", "Source", "Detail"],
            [[a.name, a.value, a.source, a.detail or ""] for a in r.assumptions],
        )
    )
    out += ["", "## Notices", "", notices_section(r.notices), ""]
    if r.ledger:
        out += [
            "## Ledger",
            "",
            f"`$SNOWBANK_HOME/{r.ledger.path}` · {r.ledger.events_written} events · "
            f"head `{(r.ledger.head_hash or '')[:16]}…` "
            f"(replay with `positionforge ledger replay {r.ledger.portfolio_id}`)",
            "",
        ]
    out += ["## Run record", "", metadata_section(r.metadata)]
    return "\n".join(out)
