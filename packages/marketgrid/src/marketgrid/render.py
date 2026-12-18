"""Terminal-style Markdown report for a MarketGrid snapshot."""

from __future__ import annotations

from snowbank_core.render import esc, metadata_section, notices_section, num, provenance_line, table, ts

from marketgrid.schemas import MarketGridResponse, ObservedValue

STATUS_ICON = {"complete": "✅", "partial": "🟡", "insufficient_evidence": "⛔", "rejected": "⛔", "error": "⛔"}


def _age(o: ObservedValue) -> str:
    if o.age_seconds is None:
        return "?"
    a = o.age_seconds
    return f"{a:.0f}s" if a < 120 else f"{a / 60:.0f}m" if a < 7200 else f"{a / 3600:.1f}h"


def _v(x: float | None, digits: int = 2) -> str:
    if x is None:
        return "—"
    if x == 0:
        return "0"
    if abs(x) >= 1000:
        return f"{x:,.{digits}f}"
    if abs(x) < 0.01:
        return f"{x:.3g}" if abs(x) >= 1e-4 else f"{x:.2e}"  # small rates keep three significant digits
    if abs(x) < 1:
        return f"{x:.4f}"
    return f"{x:,.{max(digits, 2)}f}"


def render(r: MarketGridResponse) -> str:
    out: list[str] = []
    status = r.status.value
    headline = None
    if r.narrative.text:
        headline = r.narrative.text.split("\n\n")[0]
    out.append(f"# MarketGrid snapshot {STATUS_ICON.get(status, '')} {status.replace('_', ' ')}")
    if r.question:
        out.append(f"> **Question:** {esc(r.question)}")
    out.append(
        f"As of **{ts(r.metadata.as_of)}** · valid until **{ts(r.valid_until)}** · data `{r.metadata.data_mode}` · "
        f"inference `{r.metadata.inference.configured_mode}` · request `{r.metadata.request_id}`"
    )
    out.append(f"**Evidence:** {r.evidence.summary}")

    out.append("\n## Answer")
    if r.narrative.text:
        out.append(r.narrative.text)
        out.append(
            f"\n_Narrative: model output ({r.narrative.source.value}), every number verified against computed facts._"
        )
    else:
        out.append(f"_No narrative: {r.narrative.note or 'not available'}._")
    if headline is None and r.evidence.missing:
        out.append("Missing: " + "; ".join(r.evidence.missing))

    out.append("\n## Cross-venue comparison")
    if not r.comparisons:
        out.append("_No comparable prices or funding rates for this request._")
    for g in r.comparisons:
        pct = g.units == "fraction per year"

        def val(x: float | None, pct: bool = pct, measure: str = g.measure) -> str:
            if pct:
                return "—" if x is None else f"{x * 100:.2f}% APR"
            return _v(x, 2 if "price" in measure else 6)

        dispersion = f"dispersion {num(g.dispersion_bps, 1)} bps; " if g.dispersion_bps is not None else ""
        out.append(
            f"\n**{g.asset} — {g.measure}**: consensus **{val(g.consensus)}** "
            f"({g.consensus_method}; {dispersion}tolerance {g.tolerance_bps:g} bps"
            + (" of APR, absolute)" if pct else ")")
        )
        rows = []
        for e in g.entries:
            age = (
                ""
                if e.age_seconds is None
                else (f"{e.age_seconds:.0f}s" if e.age_seconds < 120 else f"{e.age_seconds / 60:.0f}m")
            )
            rows.append(
                [
                    e.venue.value,
                    e.network.value if e.network else "",
                    e.field,
                    val(e.value),
                    num(e.deviation_bps, 1),
                    e.status + ("" if e.included_in_consensus else " (not counted)"),
                    age,
                    e.data_status.value if e.data_status else "",
                ]
            )
        out.append(table(["venue", "net", "field", "value", "Δ bps", "status", "age", "data"], rows))

    extra = [
        o
        for o in r.snapshot
        if o.venue.value in {"glasser", "yahoo", "sec_edgar", "deribit", "coingecko", "defillama", "fear_greed"}
        and o.value is not None
    ]
    if extra:
        out.append("\n## Market and issuer data")
        out.append(
            table(
                ["source", "symbol", "field", "value", "unit", "freshness", "details"],
                [
                    [
                        o.venue.value,
                        o.symbol.venue_symbol,
                        o.field,
                        _v(o.value),
                        o.units,
                        o.freshness.value,
                        esc(o.provenance.note or ""),
                    ]
                    for o in extra
                ],
            )
        )
    contracts = list(r.settlement)
    if contracts:
        out.append("\n## Event contracts")
        metrics = {d.id: d for d in r.derived}
        rows = []
        for t in contracts:
            mid = metrics.get(f"implied_prob_mid:{t.instrument_id}")
            ref = metrics.get(f"reference_prob_lognormal:{t.instrument_id}")
            buy = metrics.get(f"breakeven_buy_yes:{t.instrument_id}")
            bid = next((o for o in r.snapshot if o.id == f"obs:{t.instrument_id}:yes_bid"), None)
            ask = next((o for o in r.snapshot if o.id == f"obs:{t.instrument_id}:yes_ask"), None)
            rows.append(
                [
                    f"{t.venue.value}{'-' + t.network.value if t.network and t.venue.value == '1024ex' else ''}",
                    t.contract_id,
                    (t.comparison or "") + (f" {t.strike:,.2f}" if t.strike else ""),
                    ts(t.settlement_time),
                    t.settlement_source or "unknown",
                    _v(bid.value if bid else None),
                    _v(ask.value if ask else None),
                    _v(mid.value if mid else None),
                    _v(ref.value if ref else None),
                    _v(buy.value if buy else None),
                ]
            )
        out.append(
            table(
                ["venue", "contract", "condition", "settles", "source", "bid", "ask", "mid", "ref P", "buy b/e"], rows
            )
        )
        out.append(
            "\n_ref P is a driftless lognormal reference from consensus spot and realized volatility, not a market quote._"
        )

        out.append("\n## Settlement interpretation")
        for t in contracts:
            out.append(f"\n**{t.venue.value} {t.contract_id}** — {esc(t.title)}")
            out.append(f"- Pays YES if: {t.outcome_condition or '(condition not extracted)'}")
            window = (
                f"{t.averaging_window_seconds}s average" if t.averaging_window_seconds else "single print / not stated"
            )
            out.append(
                f"- Source **{t.settlement_source or 'unknown'}** · observation **{ts(t.settlement_time)}** · "
                f"window {window} · extraction `{t.extraction}`"
                + (f" ({t.inference_source.value})" if t.inference_source else "")
            )
            for q in t.quotes[:4]:
                out.append(f"  - {'✓' if q.verified else '✗ unverified'} {q.field}: “{esc(q.text[:220])}”")
            for amb in t.ambiguities[:4]:
                out.append(f"  - ⚠ {esc(amb)}")
        if r.settlement_comparisons:
            out.append("\n**Cross-venue settlement comparison**")
            for c in r.settlement_comparisons:
                out.append(
                    f"- {' vs '.join(c.contract_ids)}: **{c.verdict.replace('_', ' ')}** — "
                    + ("; ".join(c.differences) if c.differences else "same source, time and window")
                )

    agents = sorted({o.instrument_id for o in r.snapshot if o.kind.value == "agent"})
    if agents:
        out.append("\n## Agent insights")
        titles = {i.id: i.title or i.venue_symbol for i in r.instruments}
        derived = {d.id: d for d in r.derived}
        cols = [
            ("listing_total_interactions", "listed total"),
            ("listing_recent_interactions", "listed recent"),
            ("asi1_total_interactions", "ASI:One total"),
            ("asi1_recent_interactions", "ASI:One recent"),
            ("asi1_recent_success_interactions", "recent ok"),
            ("asi1_recent_timedout_interactions", "recent timeouts"),
            ("recent_uptime", "uptime"),
            ("rating", "rating"),
        ]
        rows_a = []
        for inst in agents:
            vals = {o.field: o.value for o in r.snapshot if o.instrument_id == inst}
            success = derived.get(f"success_rate:{inst}")
            rows_a.append(
                [titles.get(inst, inst), inst.split(":")[-1][:18] + "…"]
                + [_v(vals.get(f), 2) if f in vals else "—" for f, _ in cols]
                + [_v(success.value, 3) if success and success.value is not None else "—"]
            )
        out.append(table(["agent", "address", *(c for _, c in cols), "success rate"], rows_a))
        out.append("_Listed counts come from the Agentverse search listing; ASI:One counts from agent analytics._")

    out.append("\n## Derived metrics")
    wanted = (
        "glasser_day_",
        "spread",
        "premium",
        "basis",
        "funding",
        "realized",
        "oracle",
        "slippage",
        "consensus",
        "success",
        "timeout",
        "overround",
        "depth",
        "return_",
        "session_return",
        "beta:",
        "correlation:",
        "peg_deviation",
        "revenue_growth_",
        "net_margin_",
        "atm_iv",
        "smile_iv",
        "option_prob",
    )
    shown = [d for d in r.derived if any(w in d.id for w in wanted) and d.value is not None]
    rows = [
        [
            d.name,
            d.instrument_ids[0] if d.instrument_ids else "",
            _v(d.value, 4 if abs(d.value or 0) < 10 else 2),
            d.units,
            d.formula,
            d.note or "",
        ]
        for d in shown
    ]
    if rows:
        out.append(table(["metric", "instrument", "value", "units", "formula", "note"], rows[:60]))
    else:
        out.append("_No derived metrics for this request._")

    out.append("\n## Flags")
    out.append("\n".join(f"- **{f.severity}** `{f.kind}` {esc(f.message)}" for f in r.flags) or "_No flags._")

    out.append("\n## Anomalies")
    if r.anomalies:
        for x in r.anomalies:
            out.append(f"- **{x.kind}** ({x.severity}): {esc(x.description)}")
            out.extend(f"  - possible: {esc(e)}" for e in x.possible_explanations)
    else:
        out.append("_No anomalies detected._")

    out.append("\n## Invalidation conditions")
    out.append(
        table(
            ["condition", "operator", "threshold", "current", "deadline"],
            [
                [
                    c.description,
                    c.operator,
                    f"[{_v(c.lower)}, {_v(c.upper)}]" if c.operator == "outside" else _v(c.threshold),
                    _v(c.current),
                    ts(c.deadline) if c.deadline else "",
                ]
                for c in r.invalidation
            ],
        )
    )

    out.append("\n## Evidence verdict")
    out.append(f"**{'Sufficient' if r.evidence.sufficient else 'Insufficient'}** — {r.evidence.summary}")
    out.extend(f"- ✓ {s}" for s in r.evidence.satisfied)
    out.extend(f"- ~ weak: {s}" for s in r.evidence.weak)
    out.extend(f"- ✗ missing: {s}" for s in r.evidence.missing)

    if r.compared_to or r.changes:
        out.append(f"\n## What changed since `{r.compared_to}`")
        out.append(
            table(
                ["key", "kind", "previous", "current", "Δ bps"],
                [[c.key, c.kind, c.previous or "", c.current or "", num(c.change_bps, 1)] for c in r.changes[:30]],
            )
        )

    out.append("\n## Instruments")
    out.append(
        table(
            ["id", "status", "resolution", "requested by", "note"],
            [[i.id, i.status, i.resolution, i.requested_by, i.note or (i.title or "")] for i in r.instruments],
        )
    )

    out.append("\n## Sources")
    out.append(
        table(
            ["source", "resource", "status", "retrieved", "latency", "note"],
            [
                [
                    s.source,
                    s.resource,
                    s.status.value + (" (synthetic)" if s.synthetic else ""),
                    ts(s.retrieved_at),
                    f"{s.latency_ms:.0f} ms" if s.latency_ms else "",
                    s.error or "",
                ]
                for s in r.sources
            ],
        )
    )

    out.append("\n## Notices")
    out.append(notices_section(r.notices))

    snap = r.snapshot
    out.append("\n## Provenance")
    limit = None if r.detail == "full" else 25 if r.detail == "summary" else 80
    for o in snap[:limit]:
        out.append(
            f"- `{o.id}` = {_v(o.value, 4)} {o.units} · {o.freshness.value} ({_age(o)}) · conf {o.confidence:.2f} · "
            f"{provenance_line(o.provenance)} · raw `{o.provenance.raw_field}`={esc(o.provenance.raw_value)}"
        )
    if limit and len(snap) > limit:
        out.append(f"- … {len(snap) - limit} more observations in the JSON output")

    out.append("\n## Run metadata")
    out.append(metadata_section(r.metadata))
    return "\n".join(out)
