"""Polymarket read-only market metadata (Gamma) and order books (CLOB)."""

from __future__ import annotations

import json
from typing import Any

from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from positionforge.adapters.common import (
    AdapterResult,
    book_view,
    default_fee_model,
    observed,
    to_float,
    unavailable_snapshot,
    worst_status,
)
from positionforge.schemas import ContractTerms, FeeModel, InstrumentKind, InstrumentRef, InstrumentSnapshot

SOURCE = "polymarket"
GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"


def _get(ctx: RunContext, url: str, params: dict[str, Any] | None = None) -> LiveFetch:
    data, result = ctx.http.get_json(url, source=SOURCE, params=params)
    return LiveFetch(data=data, endpoint=result.url, latency_ms=result.latency_ms)


def _fetch(ctx: RunContext, resource: str, url: str, params: dict[str, Any] | None = None) -> SourcePayload:
    return ctx.gateway.fetch(SOURCE, resource, lambda: _get(ctx, url, params))


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def load(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    fee_default = default_fee_model(ref.venue, InstrumentKind.BINARY)
    sym = ref.symbol.strip()
    params = {"id": sym} if sym.isdigit() else {"slug": sym}
    market_p = _fetch(ctx, f"market:{sym}", f"{GAMMA}/markets", params)
    if not market_p.ok:
        return AdapterResult(
            unavailable_snapshot(ref, InstrumentKind.BINARY, f"market unavailable: {market_p.error}", fee_default)
        )
    rows = market_p.data if isinstance(market_p.data, list) else []
    if not rows or not isinstance(rows[0], dict):
        return AdapterResult(
            unavailable_snapshot(ref, InstrumentKind.BINARY, f"no Polymarket market for '{sym}'", fee_default)
        )
    m = rows[0]
    issues: list[str] = []
    outcomes = [str(o) for o in _json_list(m.get("outcomes"))]
    tokens = [str(t) for t in _json_list(m.get("clobTokenIds"))]
    if [o.lower() for o in outcomes] != ["yes", "no"] or len(tokens) != 2:
        return AdapterResult(
            unavailable_snapshot(
                ref, InstrumentKind.BINARY, f"market outcomes {outcomes} are not a Yes/No binary", fee_default
            )
        )
    books = []
    statuses = [market_p.status]
    for label, token in zip(("yes", "no"), tokens, strict=True):
        book_p = _fetch(ctx, f"book:{token}", f"{CLOB}/book", {"token_id": token})
        statuses.append(book_p.status)
        if book_p.ok and isinstance(book_p.data, dict):
            b = book_p.data
            bids = [(to_float(x.get("price")) or 0.0, to_float(x.get("size")) or 0.0) for x in b.get("bids") or []]
            asks = [(to_float(x.get("price")) or 0.0, to_float(x.get("size")) or 0.0) for x in b.get("asks") or []]
            books.append(
                book_view(
                    book_p,
                    side_label=label,
                    bids=bids,
                    asks=asks,
                    source_timestamp=parse_timestamp(b.get("timestamp")),
                    raw_field="bids/asks",
                )
            )
        else:
            issues.append(f"{label} book unavailable: {book_p.error}")

    schedule = m.get("feeSchedule") if isinstance(m.get("feeSchedule"), dict) else None
    if m.get("feesEnabled") and schedule and to_float(schedule.get("rate")) is not None:
        fee = FeeModel(
            kind="polymarket_schedule",
            rate=to_float(schedule.get("rate")),
            exponent=to_float(schedule.get("exponent")) or 1.0,
            source="observed",
            note="Polymarket taker fee = C x rate x (p x (1 - p))^exponent from the market feeSchedule; makers pay 0",
        )
    elif m.get("feesEnabled") is False:
        fee = FeeModel(kind="none", source="observed", note="feesEnabled=false on this market")
    else:
        fee = fee_default
    best_bid = to_float(m.get("bestBid"))
    best_ask = to_float(m.get("bestAsk"))
    mid = (best_bid + best_ask) / 2 if best_bid is not None and best_ask is not None else None
    closed = bool(m.get("closed"))
    accepting = bool(m.get("acceptingOrders", True))
    status = "closed" if closed else ("active" if m.get("active") and accepting else "halted")
    end = parse_timestamp(m.get("endDate"))
    rule_text = "\n".join(
        x
        for x in [
            f"Question: {m.get('question') or ''}",
            f"Description: {m.get('description') or ''}",
            f"Resolution source: {m.get('resolutionSource') or '(not set)'}",
            f"End date: {m.get('endDate')}",
        ]
        if x
    )
    structured = ContractTerms(
        comparator=None,
        settlement_time=end,
        resolution_mechanism="UMA optimistic oracle (Polymarket)",
        terms_source="structured_fields",
    )
    snap = InstrumentSnapshot(
        id=ref.id,
        venue=ref.venue,
        symbol=str(m.get("slug") or sym),
        kind=InstrumentKind.BINARY,
        display_name=f"Polymarket: {m.get('question') or sym}"[:200],
        underlying=None,
        status=status,
        tradable=ref.tradable and status == "active" and bool(books),
        reference_price=observed(
            market_p,
            mid,
            "probability",
            raw_field="bestBid/bestAsk",
            raw_value=f"{m.get('bestBid')}/{m.get('bestAsk')}",
            note="YES mid",
        ),
        volume_24h=observed(market_p, to_float(m.get("volume24hr")), "USDC", raw_field="volume24hr"),
        books=books,
        tick_size=to_float(m.get("orderPriceMinTickSize")) or 0.01,
        lot_size=1.0,
        min_size=to_float(m.get("orderMinSize")) or 1.0,
        terms=None,
        fee_model=fee,
        data_status=worst_status(statuses),
        issues=issues,
    )
    return AdapterResult(
        snapshot=snap,
        rule_text=rule_text,
        structured_terms=structured,
        extra={"uma_status": m.get("umaResolutionStatuses"), "outcome_prices": m.get("outcomePrices")},
    )
