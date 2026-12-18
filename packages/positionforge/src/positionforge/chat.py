"""PositionForge on the Agent Chat Protocol: what to ask, what to say, what to watch.

The shared chat layer (``snowbank_core.chat``) calls these through the ``ProductService`` hooks.
Nothing here computes a number: every figure shown comes from the response (or, for mark-to-market,
from the ledger), and every decision about money stays in the deterministic pipeline.

Review before execution: chat requests run plan-only first (``execution.submit=false``: orders,
sizes, risk and hedge checks, but no fills and no ledger). The summary's ``execute`` step carries
``execution.approved_plan`` = the plan's ``input_sha256``; the pipeline executes such a request only
if it is exactly that plan and only once.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from snowbank_core.chat.types import ChatSummary, FormFieldSpec, NextStep, SummaryRow, WatchCondition, WatchSpec
from snowbank_core.config import InferenceMode
from snowbank_core.errors import RequestValidationError
from snowbank_core.inference.grounding import find_numbers
from snowbank_core.market_links import find_market_links
from snowbank_core.render import money
from snowbank_core.schemas import DataStatus, ValidationIssue
from snowbank_core.timeutil import iso

from positionforge.adapters.ex1024 import is_perp_symbol
from positionforge.schemas import (
    ExecutionModeLabel,
    HedgeVerdict,
    InstrumentKind,
    InstrumentSnapshot,
    PositionForgeRequest,
    PositionForgeResponse,
    Side,
)

# Reserved draft keys: produced by ``draft_from_text`` / form cards, consumed by ``parse_request``.
MISSING_KEY = "missing_information"
EVENT_PROBABILITY_KEY = "event_probability"

STARTER_PROMPTS: tuple[str, ...] = (
    "BTC holds $44.5k into today's 5pm ET close: go long the Riverbit testnet BTC perp and hedge it with the "
    "nearest Kalshi BTC contract. $5k, max 8% drawdown.",
    "Long BTC on the Riverbit testnet perp until tomorrow noon ET, hedged with Polymarket's 'Bitcoin above 44k' "
    "market for tomorrow. $3,000, max 6% drawdown, at most 50% in one position.",
    "Hedge a Riverbit testnet BTC long with the Kalshi BTC contract nearest $44,500 for 5pm ET today, max 5% drawdown.",
    "I think there's a 60% chance BTC finishes above $45,000 at 5pm ET today. Size the Kalshi contract with "
    "$2,000 and a 10% max drawdown, paper only.",
)

VENUE_LABEL = {
    "riverbit_testnet": "Riverbit testnet",
    "1024ex_testnet": "1024EX testnet",
    "1024ex_mainnet": "1024EX",
    "kalshi": "Kalshi",
    "polymarket": "Polymarket",
    "binance": "Binance",
    "hyperliquid": "Hyperliquid",
    "coinbase": "Coinbase",
    "kraken": "Kraken",
    "deribit": "Deribit",
    "yahoo": "Yahoo",
}


# ---------------------------------------------------------------------------------------------
# form cards
# ---------------------------------------------------------------------------------------------
FORM_FIELDS: tuple[FormFieldSpec, ...] = (
    FormFieldSpec(
        name="capital",
        path="capital",
        label="Capital to allocate",
        kind="number",
        placeholder="5000",
        issue_fields=["capital"],
        missing_keys=["capital", "account size", "budget", "how much", "amount to invest", "notional"],
    ),
    FormFieldSpec(
        name="currency",
        path="currency",
        label="Currency",
        kind="select",
        required=False,
        options=[("USD", "USD"), ("USDC", "USDC"), ("USDT", "USDT")],
        issue_fields=["currency"],
        missing_keys=["currency"],
    ),
    FormFieldSpec(
        name="max_drawdown_pct",
        path="limits.max_drawdown_pct",
        label="Max drawdown (% of capital)",
        kind="number",
        placeholder="8",
        scale=0.01,
        issue_fields=["limits.max_drawdown_pct", "limits"],
        missing_keys=["drawdown", "max loss", "maximum loss", "risk limit", "risk tolerance", "loss limit"],
    ),
    FormFieldSpec(
        name="max_position_pct",
        path="limits.max_position_pct",
        label="Max per position (% of capital)",
        kind="number",
        required=False,
        placeholder="25",
        scale=0.01,
        issue_fields=["limits.max_position_pct"],
        missing_keys=["max position", "position size", "position limit", "per position", "position cap"],
    ),
    FormFieldSpec(
        name="horizon_end",
        path="horizon.horizon_end",
        label="Close positions by (UTC, e.g. 2026-12-18T22:00:00Z)",
        kind="text",
        placeholder="2026-12-18T22:00:00Z",
        issue_fields=["horizon.horizon_end", "horizon"],
        missing_keys=["horizon", "time frame", "timeframe", "holding period", "how long", "end time", "exit time"],
    ),
    FormFieldSpec(
        name="event_probability",
        path=EVENT_PROBABILITY_KEY,
        label="Your probability the event contract pays YES (0-1)",
        kind="number",
        required=False,
        placeholder="0.6",
        issue_fields=["probability_views"],
        missing_keys=["probability", "chance", "likelihood", "odds", "view on the"],
    ),
)


def _is_binary(item: dict[str, Any]) -> bool:
    kind = item.get("kind")
    if kind:
        return bool(kind == InstrumentKind.BINARY.value)
    venue = str(item.get("venue") or "")
    if venue in ("kalshi", "polymarket"):
        return True
    if venue in ("1024ex_testnet", "1024ex_mainnet"):
        return not is_perp_symbol(str(item.get("symbol") or ""))
    return False


def split_draft_extras(payload: Any, now: datetime) -> tuple[Any, list[str]]:
    """Consume the reserved draft keys: returns (request payload, missing_information phrases).

    ``event_probability`` (a form-card answer, 0-1 or a percentage) becomes a probability view on the
    first event contract that has none. The number is the buyer's own answer, never the model's.
    """
    if isinstance(payload, bytes | bytearray | str):
        try:
            decoded = json.loads(payload)
        except (ValueError, UnicodeDecodeError):
            return payload, []
        if not isinstance(decoded, dict) or not ({MISSING_KEY, EVENT_PROBABILITY_KEY} & decoded.keys()):
            return payload, []
        payload = decoded
    if not isinstance(payload, dict):
        return payload, []
    if not ({MISSING_KEY, EVENT_PROBABILITY_KEY} & payload.keys()):
        return payload, []
    out = dict(payload)
    raw_missing = out.pop(MISSING_KEY, None) or []
    missing = [str(m) for m in raw_missing if str(m).strip()] if isinstance(raw_missing, list) else []
    answer = out.pop(EVENT_PROBABILITY_KEY, None)
    if answer is not None and answer != "":
        try:
            prob: Any = float(answer)
            if 1.0 < prob <= 100.0:
                prob = prob / 100.0  # "60" in a 0-1 box means 60%
        except (TypeError, ValueError):
            prob = answer  # left for validation to name
        views = list(out.get("probability_views") or [])
        viewed = {v.get("instrument_id") for v in views if isinstance(v, dict)}
        instruments = [i for i in out.get("instruments") or [] if isinstance(i, dict)]
        target = next((i for i in instruments if _is_binary(i) and i.get("id") not in viewed), None)
        if target is not None:
            views.append(
                {
                    "instrument_id": target.get("id"),
                    "probability": prob,
                    "source": "your answer in chat",
                    "as_of": str(out.get("as_of") or now.isoformat()),
                }
            )
            out["probability_views"] = views
            missing = [m for m in missing if not _matches(m, "event_probability")]
    return out, missing


def _matches(phrase: str, field_name: str) -> bool:
    spec = next(f for f in FORM_FIELDS if f.name == field_name)
    low = phrase.lower()
    return any(k in low for k in spec.missing_keys)


def missing_issues(missing: list[str], issues: list[ValidationIssue]) -> list[ValidationIssue]:
    """missing_information phrases not already covered by a field issue, as extra validation issues."""
    covered = set()
    for spec in FORM_FIELDS:
        if any(
            i.field == f or i.field.startswith(f + ".") or i.field.startswith(f + "[")
            for i in issues
            for f in spec.issue_fields
        ):
            covered.add(spec.name)
    out = []
    for phrase in missing:
        names = {s.name for s in FORM_FIELDS if any(k in phrase.lower() for k in s.missing_keys)}
        if not names or names <= covered:
            continue  # optional facts no form field can supply, or already asked for by a field issue
        out.append(ValidationIssue(field=MISSING_KEY, problem=phrase.strip(), code="missing_information"))
    return out


def settle_execution_mode(draft: dict[str, Any]) -> None:
    """Testnet orders exist only for 1024EX testnet instruments; 'Riverbit testnet' alone means paper.

    The model sometimes reads the venue name as a request for testnet execution. Without a 1024EX
    testnet instrument that mode would only refuse at approval, so the draft falls back to paper,
    the safer mode, and an explicit JSON request is never changed.
    """
    ex = draft.get("execution") or {}
    if str(ex.get("mode", "")).lower() != "testnet":
        return
    if not any(str(i.get("venue")) == "1024ex_testnet" for i in draft.get("instruments") or []):
        draft["execution"] = {**ex, "mode": "paper"}


# ---------------------------------------------------------------------------------------------
# chat text -> draft
# ---------------------------------------------------------------------------------------------
def _slug_id(prefix: str, symbol: str, taken: set[str]) -> str:
    base = (prefix + re.sub(r"[^a-z0-9]+", "_", symbol.lower()).strip("_"))[:40].rstrip("_-")
    candidate, n = base, 2
    while candidate in taken:
        suffix = f"_{n}"
        candidate, n = base[: 40 - len(suffix)] + suffix, n + 1
    return candidate


def apply_market_links(payload: dict[str, Any], text: str, missing: list[str]) -> None:
    """Make every pasted Kalshi/Polymarket market link an instrument, even when the model missed it."""
    instruments: list[dict[str, Any]] = payload.setdefault("instruments", [])
    for item in instruments:  # a model that copied the URL as the symbol: use the ticker/slug in it
        sym = str(item.get("symbol") or "")
        if "://" in sym:
            links = [lk for lk in find_market_links(sym) if lk.kind in ("market", "market_slug")]
            if links:
                item["symbol"] = links[0].id
    have = {(str(i.get("venue")), str(i.get("symbol") or "").upper()) for i in instruments}
    taken = {str(i.get("id")) for i in instruments}
    for link in find_market_links(text):
        key = (link.venue, link.id.upper())
        if key in have:
            continue
        if link.venue == "kalshi" and link.kind == "market":
            iid = _slug_id("kalshi_", link.id, taken)
        elif link.venue == "polymarket" and link.kind == "market_slug":
            iid = _slug_id("poly_", link.id, taken)
        else:
            if link.url and not any(link.id.lower() in str(i.get("symbol") or "").lower() for i in instruments):
                missing.append(f"which {VENUE_LABEL[link.venue]} market (strike) in {link.id}")
            continue
        instruments.append({"id": iid, "venue": link.venue, "symbol": link.id})
        have.add(key)
        taken.add(iid)


# ---------------------------------------------------------------------------------------------
# helpers over a response
# ---------------------------------------------------------------------------------------------
def _fmt(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:,.6g}"


def _size(kind: InstrumentKind, value: float) -> str:
    return f"{value:,.0f}" if kind is InstrumentKind.BINARY else f"{value:,.6g}"


def _side(kind: InstrumentKind, side: Side | None) -> str:
    if side is None:
        return "-"
    return side.value.upper() if kind is InstrumentKind.BINARY else side.value


def _label(snap: InstrumentSnapshot | None, iid: str) -> str:
    if snap is None:
        return iid
    return f"{VENUE_LABEL.get(snap.venue.value, snap.venue.value)} {snap.symbol}"


def requested_mode(resp: PositionForgeResponse) -> str | None:
    """The mode a plan-only run would execute in (recorded as an assumption by the pipeline)."""
    hit = next((a for a in resp.assumptions if a.name == "execution_mode_requested"), None)
    return hit.value if hit else None


def is_plan_only(resp: PositionForgeResponse) -> bool:
    return resp.decision == "positions" and resp.execution_mode is ExecutionModeLabel.PLAN_ONLY


def pretrade_flags(resp: PositionForgeResponse) -> list[str]:
    return [n.message for n in resp.notices if n.code == "pretrade_check" and n.level != "info"]


def _flag_tag(message: str) -> str:
    body = message.split(": ", 1)[1] if ": " in message else message
    return body.split(":", 1)[0].strip()[:14] or "an issue"


def _held(resp: PositionForgeResponse) -> dict[str, tuple[Side, float]]:
    """Sizes the portfolio holds (fills when executed, planned sizes otherwise)."""
    if resp.fills:
        held: dict[str, dict[Side, float]] = {}
        for f in resp.fills:
            held.setdefault(f.instrument_id, {}).setdefault(f.side, 0.0)
            held[f.instrument_id][f.side] += f.size
        return {iid: max(sides.items(), key=lambda kv: kv[1]) for iid, sides in held.items()}
    return {a.instrument_id: (a.side, a.size) for a in resp.allocation if a.side is not None and a.size > 0}


# ---------------------------------------------------------------------------------------------
# summary
# ---------------------------------------------------------------------------------------------
def _headline(resp: PositionForgeResponse) -> str:
    cur = resp.currency
    snaps = {s.id: s for s in resp.instruments}
    legs = "; ".join(
        f"{_side(a.kind, a.side)} {_size(a.kind, a.size)} {_label(snaps.get(a.instrument_id), a.instrument_id)}"
        for a in resp.allocation
    )
    mode = requested_mode(resp)
    if resp.decision == "rejected":
        first = resp.rejection_reasons[0] if resp.rejection_reasons else "see the report"
        lines = [f"Rejected: {first}"[:300]]
    elif resp.decision == "no_position":
        why = resp.not_traded[0].reason if resp.not_traded else "no positive edge after costs"
        lines = [f"No position: {why}"[:300]]
    elif resp.execution_mode is ExecutionModeLabel.PLAN_ONLY:
        where = "1024EX testnet" if mode == "testnet" else "paper"
        lines = [f"Plan for review, not executed ({where} on approval): {legs}"[:300]]
    elif resp.execution_mode is ExecutionModeLabel.TESTNET:
        lines = [f"Executed on the 1024EX testnet (other venues on paper): {legs}"[:300]]
    else:
        lines = [f"Paper-executed: {legs}"[:300]]
    m = resp.metrics
    if m is not None:
        lines.append(
            f"Worst case {money(m.pnl.worst_case, cur)} · CVaR {money(m.pnl.cvar, cur)} · "
            f"expected {money(m.pnl.expected, cur)} on {money(resp.capital, cur)}"
        )
    if not resp.hedges:
        lines.append("No hedge requested.")
    elif all(h.verdict is HedgeVerdict.VALID and h.accepted for h in resp.hedges):
        lines.append(f"Every hedge is valid ({len(resp.hedges)} of {len(resp.hedges)}).")
    else:
        parts = [
            f"{h.hedge} hedging {h.primary}: {h.verdict.value}{'' if h.accepted else ' (rejected)'}"
            for h in resp.hedges
        ]
        lines.append(("Hedges: " + "; ".join(parts))[:200])
    return "\n".join(lines)[:600]


def _order_rows(resp: PositionForgeResponse, budget: int) -> list[SummaryRow]:
    snaps = {s.id: s for s in resp.instruments}
    fills: dict[str, list[Any]] = {}
    for f in resp.fills:
        fills.setdefault(f.client_order_id, []).append(f)
    rows = []
    for i, o in enumerate(resp.orders, start=1):
        snap = snaps.get(o.instrument_id)
        kind = snap.kind if snap else InstrumentKind.PERPETUAL
        side = o.side.value.upper() if kind is InstrumentKind.BINARY else o.side.value
        value = f"{o.action} {side} {_size(kind, o.size)} {o.order_type} @ {_fmt(o.limit_price)}"
        done = fills.get(o.client_order_id, [])
        for f in done:
            value += f" · filled {_size(kind, f.size)} @ {_fmt(f.price)}, fee {money(f.fee, resp.currency)}"
        value += f" ({o.execution_mode.value})" if done else f" · {o.status} ({o.execution_mode.value})"
        if o.reject_reason:
            value += f" · {o.reject_reason}"
        rows.append(SummaryRow(label=f"Order {i}: {_label(snap, o.instrument_id)}"[:60], value=value[:200]))
    if len(rows) > budget:
        extra = len(rows) - budget + 1
        rows = [*rows[: budget - 1], SummaryRow(label="More orders", value=f"{extra} more in the full report")]
    return rows


def _rows(resp: PositionForgeResponse) -> list[SummaryRow]:
    cur = resp.currency
    m = resp.metrics
    tail: list[SummaryRow] = []
    for n in resp.notices:
        if n.code == "pretrade_check" and n.message.startswith(
            ("MarketGrid: Glasser range: ", "MarketGrid: Glasser plan: ")
        ):
            label = (
                "Glasser · proposed size"
                if n.message.startswith("MarketGrid: Glasser plan: ")
                else "Glasser · size cap"
            )
            tail.append(SummaryRow(label=label, value=n.message.split(": ", 2)[2][:200]))
    tail = tail[:4]
    if m is not None:
        tail.append(
            SummaryRow(
                label="Expected P&L",
                value=f"{money(m.pnl.expected, cur)} (median {money(m.pnl.median, cur)}, "
                f"P(loss) {m.pnl.probability_of_loss:.1%})",
            )
        )
        tail.append(
            SummaryRow(
                label="Worst case / CVaR",
                value=f"{money(m.pnl.worst_case, cur)} worst scenario · {money(m.pnl.cvar, cur)} CVaR (tail mean) · "
                f"{money(m.max_loss_bound, cur)} max-loss bound",
            )
        )
        tail.append(
            SummaryRow(
                label="Max drawdown vs limit",
                value=f"P95 path drawdown {money(m.drawdown_p95, cur)} vs limit {money(m.drawdown_limit, cur)}",
            )
        )
        tail.append(
            SummaryRow(
                label="Costs (fees + spread/slippage + funding)",
                value=money(m.costs_total, cur),
            )
        )
        binding = list(m.binding_limits) or sorted(
            {f"{b} ({a.instrument_id})" for a in resp.allocation for b in a.binding_constraints}
        )
        tail.append(SummaryRow(label="Binding constraint", value=("; ".join(binding) or "none")[:200]))
    for h in resp.hedges:
        state = "accepted" if h.accepted else "rejected"
        tail.append(
            SummaryRow(
                label=f"Hedge {h.hedge} -> {h.primary}"[:60],
                value=f"{h.verdict.value}, {state}: {h.reasons[0] if h.reasons else 'no reason recorded'}"[:200],
            )
        )
    if resp.ledger is not None:
        tail.append(
            SummaryRow(
                label="Ledger",
                value=f"{resp.ledger.portfolio_id} · {resp.ledger.events_written} events · "
                f"head {(resp.ledger.head_hash or '')[:12]}",
            )
        )
    if resp.results is not None:
        tail.append(
            SummaryRow(
                label="Equity after entry",
                value=f"{money(resp.results.equity, cur)} (fees paid {money(resp.results.fees_paid, cur)})",
            )
        )
    tail = tail[:10]
    return [*_order_rows(resp, max(2, 12 - len(tail))), *tail][:12]


def _verification(resp: PositionForgeResponse) -> str:
    n = resp.narrative
    quotes = sum(1 for s in resp.instruments if s.terms for q in s.terms.quotes if q.verified)
    q_txt = f" · {quotes} settlement-rule quotes verified verbatim" if quotes else ""
    if n.text and n.grounding == "verified":
        count = len(find_numbers(n.text))
        return f"Narrative: {count} numbers checked against the computed results{q_txt}"[:240]
    if n.grounding == "withheld":
        bad = len(n.ungrounded_numbers)
        return (
            f"Narrative withheld: {bad} numbers did not match the computed results; every figure here comes from "
            f"the deterministic engine{q_txt}"
        )[:240]
    return f"Sizing, costs and scenario losses computed from the plan and market data{q_txt}"[:240]


def _caveats(resp: PositionForgeResponse) -> list[str]:
    out: list[str] = []
    flags = pretrade_flags(resp)
    if flags:
        more = f" (+{len(flags) - 1} more)" if len(flags) > 1 else ""
        out.append(f"{flags[0]}{more}"[:300])
    mode = requested_mode(resp) if is_plan_only(resp) else resp.execution_mode.value
    if is_plan_only(resp):
        out.append(
            "Nothing is executed until you approve. Approval re-runs this exact plan once; if it no longer "
            "matches, nothing is sent."
        )
    if resp.decision == "positions" and mode == "paper":
        out.append("Paper fills assume the decision-time order book; real fills would differ.")
    if resp.decision == "positions" and mode == "testnet":
        out.append(
            "1024EX testnet is not mainnet: books and prices differ and no mainnet route exists. Testnet sends need "
            "1024EX testnet API credentials; without them the send is refused and nothing is sent."
        )
    if any(s.data_status in (DataStatus.FIXTURE, DataStatus.CACHED) for s in resp.instruments):
        out.append("Market data in this run is replayed (fixture or cache), not live.")
    return out[:4]


def _credits(resp: PositionForgeResponse) -> list[str]:
    venues = {s.venue.value for s in resp.instruments}
    out = []
    if "riverbit_testnet" in venues:
        out.append("Riverbit testnet")
    if "1024ex_testnet" in venues:
        out.append("1024EX testnet")
    for v in resp.views:
        if v.user_source and v.user_source.startswith("ThesisLab forecast"):
            out.append(v.user_source[:120])
    if any(n.code == "pretrade_check" and n.message.startswith("MarketGrid") for n in resp.notices):
        out.append("MarketGrid pre-trade check")
    if any(n.code == "pretrade_check" and n.message.startswith("MarketGrid: Glasser range: ") for n in resp.notices):
        out.append("Glasser share-price range via MarketGrid")
    return list(dict.fromkeys(out))[:8]


def execute_step(resp: PositionForgeResponse) -> NextStep | None:
    """The review card's approve action: run this exact plan once, in the requested mode."""
    if not is_plan_only(resp):
        return None
    mode = requested_mode(resp) or "paper"
    flags = pretrade_flags(resp)
    if flags:
        label = f"Review: MarketGrid flagged {_flag_tag(flags[0])}"
    elif mode == "testnet":
        label = "Send to 1024EX testnet"
    else:
        label = "Paper-execute this plan"
    payload = {"execution": {"submit": True, "mode": mode, "approved_plan": resp.metadata.input_sha256}}
    return NextStep(label=label[:40], action="execute", payload=payload, primary=True)


def chat_summary(resp: PositionForgeResponse, watchable: bool) -> ChatSummary:
    steps: list[NextStep] = []
    approve = execute_step(resp)
    if approve is not None:
        steps.append(approve)
    executed = resp.decision == "positions" and resp.execution_mode is not ExecutionModeLabel.PLAN_ONLY
    if executed and resp.ledger is not None:
        steps.append(
            NextStep(
                label="Mark to market",
                action="revise",
                payload={"text": f"mark to market {resp.ledger.portfolio_id}"},
            )
        )
    if watchable:
        stops = any(t.kind in ("stop_loss", "take_profit") and t.level is not None for t in resp.triggers)
        steps.append(NextStep(label="Watch stops" if stops else "Watch risk limits", action="watch"))
    if resp.decision == "rejected" and any(r.startswith("required hedge") for r in resp.rejection_reasons):
        steps.append(
            NextStep(
                label="Retry with the hedge optional", action="revise", payload={"text": "make the hedge optional"}
            )
        )
    steps.append(NextStep(label="Full report", action="full_report"))
    return ChatSummary(
        headline=_headline(resp),
        rows=_rows(resp),
        references=_references(resp),
        verification=_verification(resp),
        caveats=_caveats(resp),
        credits=_credits(resp),
        next_steps=steps[:4],
        status=resp.status.value,
    )


def _references(resp: PositionForgeResponse) -> list[str]:
    """Venue data, probability view, pre-trade check and ledger provenance for chat."""
    refs: list[str] = []
    for s in resp.instruments:
        label = VENUE_LABEL.get(s.venue.value, s.venue.value)
        prov = (
            s.reference_price.provenance
            if s.reference_price is not None
            else (s.books[0].provenance if s.books else None)
        )
        if prov is not None:
            ts = iso(prov.source_timestamp or prov.retrieved_at) or "n/a"
            refs.append(f"{label} {s.symbol} ({s.data_status.value}): {ts} — {prov.endpoint or prov.source}"[:220])
        elif s.data_status is DataStatus.UNAVAILABLE:
            refs.append(f"{label} {s.symbol}: unavailable ({'; '.join(s.issues) or 'no data'})"[:220])
    for v in resp.views:
        if v.user_source:
            as_of_s = iso(v.user_as_of) or "as stated"
            refs.append(f"View ({v.instrument_id}): {v.user_source} ({as_of_s})"[:220])
    for n in resp.notices:
        if n.code == "pretrade_check":
            refs.append(f"Pre-trade check: {n.message}"[:220])
    if resp.ledger is not None:
        refs.append(
            f"Ledger {resp.ledger.portfolio_id}: {resp.ledger.events_written} event(s), head {(resp.ledger.head_hash or '')[:12]}"[
                :220
            ]
        )
    return list(dict.fromkeys(refs))[:30]


# ---------------------------------------------------------------------------------------------
# watches
# ---------------------------------------------------------------------------------------------
def watch_conditions(resp: PositionForgeResponse) -> list[WatchCondition]:
    """Stops / take-profits (mark vs level), drawdown vs limit and hedge validity, from the response."""
    cur = resp.currency
    snaps = {s.id: s for s in resp.instruments}
    held = _held(resp)
    out: list[WatchCondition] = []
    for t in resp.triggers:
        if t.kind not in ("stop_loss", "take_profit") or t.level is None or t.instrument_id not in held:
            continue
        snap = snaps.get(t.instrument_id)
        op = "<=" if "<=" in t.condition else ">="
        mark = snap.reference_price.value if snap and snap.reference_price else None
        word = "Stop" if t.kind == "stop_loss" else "Take-profit"
        out.append(
            WatchCondition(
                id=t.id,
                description=f"{word} on {t.instrument_id}: {t.condition} -> {t.action}"[:240],
                metric=f"{t.instrument_id} mark",
                comparator=op,  # type: ignore[arg-type]
                threshold=t.level,
                current=mark,
                unit=cur,
            )
        )
    m = resp.metrics
    if m is not None and held:
        out.append(
            WatchCondition(
                id="drawdown-p95",
                description=f"P95 path drawdown reaches the limit of {money(m.drawdown_limit, cur)}",
                metric="p95 path drawdown",
                comparator=">=",
                threshold=m.drawdown_limit,
                current=m.drawdown_p95,
                unit=cur,
            )
        )
    for h in resp.hedges:
        if h.primary in held or h.hedge in held:
            out.append(
                WatchCondition(
                    id=f"hedge-{h.primary}-{h.hedge}",
                    description=f"Hedge {h.hedge} on {h.primary} stops being accepted (now {h.verdict.value})"[:240],
                    metric="hedge accepted (1 yes, 0 no)",
                    comparator="==",
                    threshold=0.0,
                    current=1.0 if h.accepted else 0.0,
                )
            )
    return out[:10]


def recheck_request(request: PositionForgeRequest, resp: PositionForgeResponse) -> dict[str, Any]:
    """The held positions re-evaluated at the time the watch runs, plan-only (it can never trade)."""
    payload = request.model_dump(mode="json")
    payload["execution"] = {**payload["execution"], "submit": False, "approved_plan": None}
    held = _held(resp)
    if held:
        payload["fixed_positions"] = [
            {"instrument_id": iid, "side": side.value, "size": size} for iid, (side, size) in sorted(held.items())
        ]
    payload["pretrade_checks"] = []
    payload["as_of"] = None  # re-check at the moment it runs
    return payload


def watch_period(resp: PositionForgeResponse, conditions: list[WatchCondition]) -> int:
    gaps = [
        abs(c.current / c.threshold - 1)
        for c in conditions
        if c.metric.endswith(" mark") and c.current is not None and c.threshold
    ]
    if gaps and min(gaps) < 0.01:
        return 120
    if gaps and min(gaps) < 0.03:
        return 180
    return 300


def watch_spec(request: PositionForgeRequest | None, resp: PositionForgeResponse) -> WatchSpec | None:
    conditions = watch_conditions(resp)
    if not conditions or request is None:
        return None
    return WatchSpec(
        conditions=conditions,
        recheck_request=recheck_request(request, resp),
        period_seconds=watch_period(resp, conditions),
        label=f"{resp.portfolio_name}: stops and limits"[:120],
    )


# ---------------------------------------------------------------------------------------------
# timing
# ---------------------------------------------------------------------------------------------
# From the live runs in the audit logs (2026-12-18): Binance/venue data ~2-3 s; parse_constraints
# 2.4-2.6 s; extract_terms 6.5-7.1 s per contract (run in parallel live); narrative 9.2-12.2 s per
# draft, and about half the runs needed a second grounded draft (live totals 20.6 s and 33.8 s).
# The chat parse (positionforge.parse_request, comparable to marketgrid.parse_request's 4-5 s with a
# larger schema) is counted because the chat reply waits for it too.
DATA_SECONDS = 3.0
PARSE_SECONDS = 7.0
CONSTRAINTS_SECONDS = 2.5
TERMS_SECONDS = 7.0
NARRATIVE_SECONDS = 16.0  # 10.5 s per draft, a second draft about half the time
TESTNET_SECONDS = 2.0


def estimate_seconds(request: PositionForgeRequest, inference_mode: InferenceMode, *, chat: bool = False) -> int:
    model = inference_mode in (InferenceMode.LIVE, InferenceMode.AUTO)
    venues = {i.venue for i in request.instruments}
    total = DATA_SECONDS + 0.5 * max(0, len(venues) - 2)
    if model:
        total += PARSE_SECONDS + (0.0 if chat else NARRATIVE_SECONDS)
        if request.rules.constraints_text:
            total += CONSTRAINTS_SECONDS
        binaries = [i for i in request.instruments if _is_binary(i.model_dump(mode="json")) and i.tradable]
        if binaries:
            total += TERMS_SECONDS
    if request.execution.submit and request.execution.mode.strip().lower() == "testnet":
        total += TESTNET_SECONDS
    return int(min(120, max(5, round(total))))


def inference_unavailable(error: str | None) -> RequestValidationError:
    return RequestValidationError(
        [
            ValidationIssue(
                field="<root>",
                problem=f"could not parse the message without inference: {error}. "
                "Send a JSON request (GET /v1/schema/request).",
                code="inference_unavailable",
            )
        ]
    )
