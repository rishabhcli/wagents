"""Markdown research dossier."""

from __future__ import annotations

from snowbank_core.render import (
    esc,
    metadata_section,
    notices_section,
    num,
    pct,
    provenance_line,
    status,
    table,
    ts,
)

from thesislab.schemas import ProbabilityRange, ScenarioNode, ThesisResponse


def _val(x: float | None, places: int = 6) -> str:
    """Up to ``places`` decimals with trailing zeros removed and thousands separators (2,499 · 3.29)."""
    if x is None:
        return "n/a"
    text = f"{x:,.{places}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _range(r: ProbabilityRange | None) -> str:
    if r is None:
        return "n/a"
    return f"{pct(r.lower, 1)} – {pct(r.upper, 1)} (median {pct(r.median, 1)}, {int(r.level * 100)}% interval)"


def _scenario_lines(node: ScenarioNode, depth: int = 0) -> list[str]:
    pad = "  " * depth
    line = (
        f"{pad}- **{node.node_id} {esc(node.label)}** — branch probability {pct(node.branch_probability, 1)}; "
        f"P(event) {_range(node.event_probability)}; condition: {esc(node.condition)}"
    )
    out = [line]
    for child in node.children:
        out.extend(_scenario_lines(child, depth + 1))
    return out


def render_dossier(r: ThesisResponse) -> str:
    lines: list[str] = []
    lines.append("# ThesisLab research dossier")
    lines.append("")
    lines.append(f"**Status:** `{status(r.status.value)}` · **Question:** {esc(r.question)}")
    if r.hypothesis:
        lines.append(f"**Hypothesis:** {esc(r.hypothesis)}")
    lines.append("")

    lines.append("## Forecast")
    if r.probability is None:
        lines.append(
            "**Insufficient evidence.** No estimator family could form a probability from the allowed sources. "
            "ThesisLab does not guess; see notices for what is missing."
        )
    else:
        ok = "within" if r.probability.within_acceptable_uncertainty else "**wider than**"
        lines.append(
            f"**P(target resolves YES): {_range(r.probability)}** — interval width {pct(r.probability.width, 1)}, "
            f"{ok} the acceptable width."
        )
        if r.model_averaging_alternative:
            lines.append(f"Model-averaging alternative (linear pool): {_range(r.model_averaging_alternative)}.")
        lines.append(f"Method: {esc(r.combination_method)}")
    lines.append("")

    if r.market_context:
        lines.append("## Market and issuer cross-checks")
        lines.append("These observations provide context and carry zero weight in the forecast.")
        lines.append(
            table(
                ["Source", "Measure", "Value", "Unit", "Details"],
                [
                    [
                        o.provenance.source,
                        o.name,
                        _val(o.value),
                        o.unit,
                        esc(o.provenance.note or o.provenance.document or ""),
                    ]
                    for o in r.market_context
                ],
            )
        )
    d = r.decision
    lines.append("## Paper decision")
    if d.action == "no_position":
        lines.append("**No position.**")
        lines.extend(f"- {esc(x)}" for x in d.reasons)
    else:
        lines.append(
            f"**{d.action.replace('_', ' ').upper()}** {d.contracts} contract(s) on {d.venue} `{d.market_id}` at limit "
            f"{num(d.limit_price, 4)} — cost {num(d.cost)}, max loss {num(d.max_loss)}, expected value {num(d.expected_value)} "
            f"({num(d.expected_value_per_contract, 4)}/contract), certainty-equivalent gain {num(d.certainty_equivalent_gain)}. "
            f"Kelly full {num(d.kelly_fraction_full, 4)}, applied {num(d.kelly_fraction_applied, 4)} at conservative "
            f"probability {num(d.probability_used, 4)}. Execution: **paper only**."
        )
        lines.append("Reasons: " + "; ".join(esc(x) for x in d.reasons))
    if d.checks:
        lines.append("")
        lines.append(
            table(
                ["Check", "Passed", "Detail"], [[c.name, "yes" if c.passed else "**no**", c.detail] for c in d.checks]
            )
        )
    lines.append("")

    if r.narrative.text:
        lines.append("## Analyst summary (model-written, every number checked against computed facts)")
        lines.append(r.narrative.text)
    else:
        lines.append("## Analyst summary")
        lines.append(f"_Narrative {r.narrative.grounding}: {esc(r.narrative.note or 'not available')}_")
        if r.narrative.ungrounded_numbers:
            lines.append(f"_Ungrounded numbers in the withheld draft: {', '.join(r.narrative.ungrounded_numbers)}_")
    lines.append("")

    t = r.target
    lines.append("## Target definition")
    obs = (
        f"{t.observable.source} `{t.observable.series}` ({t.observable.transform}, {t.observable.frequency})"
        if t.observable
        else "none"
    )
    lines.append(
        table(
            ["Field", "Value"],
            [
                ["Resolution definition", t.description],
                ["Observable", obs],
                [
                    "Comparator / threshold",
                    f"{t.comparator or 'n/a'} {_val(t.threshold) if t.threshold is not None else ''} {t.unit or ''}",
                ],
                [
                    "Effective threshold (after reported rounding)",
                    _val(t.effective_threshold),
                ],
                ["Resolution time / source", f"{ts(t.resolution_time)} · {t.resolution_source}"],
                ["Horizon", f"{num(t.horizon_hours, 1)} h"],
                ["Fields proposed by the model (code-verified)", ", ".join(t.filled_by_model) or "none"],
            ],
        )
    )
    if t.ambiguities:
        lines.append("")
        lines.append("Ambiguities flagged: " + "; ".join(esc(a) for a in t.ambiguities))
    if r.competing_hypotheses:
        lines.append("")
        lines.append("Competing hypotheses: " + "; ".join(esc(h) for h in r.competing_hypotheses))
    lines.append("")

    lines.append("## Signal families")
    rows = []
    for f in r.signal_families:
        if f.probability is not None:
            value = _range(f.probability)
        elif f.log_likelihood_ratio is not None:
            value = f"log LR {num(f.log_likelihood_ratio, 3, sign=True)} (range {num(f.log_lr_range[0], 3) if f.log_lr_range else ''}…{num(f.log_lr_range[1], 3) if f.log_lr_range else ''})"
        else:
            value = "—"
        rows.append(
            [
                f.family,
                f.role,
                f.status,
                num(f.weight, 3) if f.role == "estimator" else "—",
                value,
                f.rationale or f.reason or "",
                f.method,
            ]
        )
    lines.append(table(["Family", "Role", "Status", "Weight", "Output", "Rationale / reason", "Method"], rows))
    lines.append("")
    inputs = [(f.family, i) for f in r.signal_families for i in f.inputs]
    if inputs:
        lines.append("### Data inputs and provenance")
        lines.append(
            table(
                ["Family", "Input", "Value", "Unit", "Provenance"],
                [
                    [
                        fam,
                        i.name,
                        _val(i.value),
                        i.unit,
                        provenance_line(i.provenance),
                    ]
                    for fam, i in inputs
                ],
            )
        )
        lines.append("")

    if r.walk_forward:
        lines.append("## Walk-forward evaluation")
        lines.append(
            table(
                [
                    "Family",
                    "Cases",
                    "Window",
                    "Brier",
                    "Log loss",
                    "Baseline",
                    "Baseline Brier",
                    "Brier skill",
                    "Difference ± SE (effective cases)",
                    "Beyond noise",
                    "Positives",
                ],
                [
                    [
                        w.family,
                        w.n_cases,
                        w.window,
                        num(w.brier, 4),
                        num(w.log_loss, 4),
                        w.baseline,
                        num(w.baseline_brier, 4),
                        num(w.brier_skill, 3, sign=True),
                        f"{num(w.brier_difference, 4, sign=True)} ± {num(w.brier_difference_se, 4)} "
                        f"(~{w.effective_cases:.0f})",
                        "yes" if w.skill_significant else "no",
                        w.positives,
                    ]
                    for w in r.walk_forward
                ],
            )
        )
        lines.append("")

    lines.append("## Evidence table")
    if not r.evidence:
        lines.append("_No literature or company evidence was extracted._")
    else:
        lines.append(
            table(
                [
                    "Id",
                    "Family",
                    "Grade",
                    "Direction",
                    "Type",
                    "Claim (model extraction)",
                    "Verified passage",
                    "Source",
                ],
                [
                    [
                        e.evidence_id,
                        e.family,
                        e.grade + (" ⚠" if e.caveat else ""),
                        e.direction,
                        f"{e.evidence_type} / {e.identification}",
                        e.claim + (f" _(caveat: {e.caveat})_" if e.caveat else ""),
                        (f"“{e.passage}”" if e.passage else "_not verified — not presented as sourced fact_"),
                        f"{e.citation.title} ({e.citation.year or 'n.d.'}) {e.citation.url or ''} [{e.citation.text_basis}]",
                    ]
                    for e in r.evidence
                ],
            )
        )
        interp = [e for e in r.evidence if e.interpretation]
        if interp:
            lines.append("")
            lines.append("Interpretation (model, kept separate from the evidence):")
            lines.extend(f"- {e.evidence_id}: {esc(e.interpretation)}" for e in interp)
    lines.append("")
    if r.probability is not None:
        lean = "YES" if r.probability.median >= 0.5 else "NO"
        lines.append(
            f"**Strongest evidence against the forecast's lean ({lean}, median {pct(r.probability.median, 1)}):** "
            + (", ".join(r.strongest_opposing_evidence) or "none identified")
        )
    lines.append("")

    if r.scenario_tree:
        lines.append("## Scenario tree")
        for node in r.scenario_tree:
            lines.extend(_scenario_lines(node))
        lines.append("")

    if r.ablation:
        lines.append("## Ablation (remove one family at a time)")
        lines.append(
            table(
                ["Removed", "Median", "Interval", "Width", "Δ width", "Decision", "Changed"],
                [
                    [
                        a.removed_family,
                        pct(a.median, 1),
                        f"{pct(a.lower, 1)}–{pct(a.upper, 1)}",
                        pct(a.width, 1),
                        pct(a.width_change, 1, sign=True),
                        a.decision,
                        "**yes**" if a.decision_changed else "no",
                    ]
                    for a in r.ablation
                ],
            )
        )
        lines.append("")
    if r.sensitivity:
        lines.append("## Sensitivity")
        lines.append(
            table(
                ["Parameter", "Change", "Median", "Interval"],
                [
                    [s.parameter, s.change, pct(s.median, 1), f"{pct(s.lower, 1)}–{pct(s.upper, 1)}"]
                    for s in r.sensitivity
                ],
            )
        )
        lines.append("")

    if r.market_comparison:
        c = r.market_comparison
        m = c.market
        lines.append("## Market vs model")
        lines.append(
            table(
                ["Field", "Value"],
                [
                    ["Market", f"{m.venue} `{m.market_id}` — {m.title or ''}"],
                    ["Same event as the target", f"{'yes' if m.same_event else '**no**'} — {m.same_event_reason}"],
                    [
                        "YES bid / ask / mid / last",
                        f"{num(m.yes_bid, 4)} / {num(m.yes_ask, 4)} / {num(m.mid, 4)} / {num(m.last, 4)}",
                    ],
                    ["Depth at best ask", num(m.depth_at_ask, 2)],
                    [
                        "Model lower / median / upper",
                        f"{num(c.model_lower, 4)} / {num(c.model_median, 4)} / {num(c.model_upper, 4)}",
                    ],
                    [
                        "Fees per contract (YES / NO)",
                        f"{num(c.fee_per_contract_yes, 4)} / {num(c.fee_per_contract_no, 4)}",
                    ],
                    ["Slippage", num(c.slippage, 4)],
                    ["All-in cost YES / NO", f"{num(c.cost_yes, 4)} / {num(c.cost_no, 4)}"],
                    [
                        "Conservative edge YES / NO",
                        f"{num(c.edge_yes_conservative, 4, sign=True)} / {num(c.edge_no_conservative, 4, sign=True)}",
                    ],
                    ["Quote provenance", provenance_line(m.provenance)],
                ],
            )
        )
        if m.settlement_text:
            lines.append("")
            lines.append(f"Settlement terms: _{esc(m.settlement_text[:600])}_")
        lines.append("")

    lines.append("## Equations")
    lines.append(
        table(
            ["Id", "Kind", "Expression", "Meaning", "Citation", "Passage verified"],
            [
                [
                    e.equation_id,
                    e.kind,
                    f"`{e.expression}`",
                    e.meaning,
                    e.citation_id or "—",
                    "—" if e.passage_verified is None else ("yes" if e.passage_verified else "**no**"),
                ]
                for e in r.equations
            ],
        )
    )
    lines.append("")
    lines.append("## Assumptions")
    lines.extend(
        f"- **{a.assumption_id}** ({a.kind}{', ' + a.source_id if a.source_id else ''}): {esc(a.text)}"
        for a in r.assumptions
    )
    lines.append("")
    lines.append("## Limitations")
    lines.extend(f"- {esc(x)}" for x in r.limitations) if r.limitations else lines.append(
        "- None beyond the stated assumptions."
    )
    lines.append("")
    lines.append("## Invalidation conditions")
    if r.invalidation_conditions:
        lines.append(
            table(
                ["Id", "Condition", "Metric", "Rule", "Current"],
                [
                    [
                        i.condition_id,
                        i.description,
                        i.metric,
                        f"{i.comparator} {num(i.threshold, 4)}",
                        num(i.current_value, 4) if i.current_value is not None else "n/a",
                    ]
                    for i in r.invalidation_conditions
                ],
            )
        )
    else:
        lines.append("_None computable from the available families._")
    lines.append("")
    lines.append("## Monitoring triggers")
    lines.append(
        table(
            ["Id", "Trigger", "Source", "Condition", "Action"],
            [[m.trigger_id, m.description, m.source, m.condition, m.action] for m in r.monitoring_triggers],
        )
    )
    lines.append("")
    if r.forecast_record:
        fr = r.forecast_record
        lines.append("## Forecast record (score later with `thesislab score`)")
        lines.append(
            table(
                ["Field", "Value"],
                [
                    ["Forecast id", f"`{fr.forecast_id}`"],
                    ["Issued / resolves", f"{ts(fr.issued_at)} → {ts(fr.resolution_time)}"],
                    [
                        "Range / scoring probability",
                        f"{pct(fr.lower, 1)}–{pct(fr.upper, 1)} / {num(fr.scoring_probability, 4)}",
                    ],
                    [
                        "Market probability at issue",
                        num(fr.market_probability_at_issue, 4) if fr.market_probability_at_issue is not None else "n/a",
                    ],
                    ["Model version / evidence hash", f"{fr.model_version} / `{fr.evidence_sha256[:16]}…`"],
                ],
            )
        )
        lines.append("")
    lines.append("## Sources")
    lines.append(
        table(
            ["Source", "Resource", "Status", "Retrieved", "Detail"],
            [
                [
                    s.source,
                    s.resource,
                    status(s.status) + (" (synthetic)" if s.synthetic else ""),
                    ts(s.retrieved_at),
                    s.error or s.endpoint or "",
                ]
                for s in r.sources
            ],
        )
    )
    lines.append("")
    lines.append("## Notices")
    lines.append(notices_section(r.notices))
    lines.append("")
    lines.append("## Run metadata")
    lines.append(metadata_section(r.metadata))
    return "\n".join(lines)
