"""Kalshi read-only contract metadata and order books (public trade-api v2).

Kalshi books list *bids* for YES and for NO. A YES ask at price p exists wherever someone bids
for NO at (1 - p), so YES asks are derived from NO bids (and vice versa) and labelled as derived.
Prices and sizes arrive as fixed-point strings (``*_dollars``, ``*_fp``).

``symbol`` is a market ticker (``KXBTCD-26DEC1817-T44999.99``) or ``EVENT@STRIKE``
(``KXBTCD-26DEC1817@45000``), which selects the market in that event whose floor strike is
closest to STRIKE.
"""

from __future__ import annotations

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
from positionforge.schemas import ContractTerms, InstrumentKind, InstrumentRef, InstrumentSnapshot

SOURCE = "kalshi"
BASE = "https://api.elections.kalshi.com/trade-api/v2"
SERIES_UNDERLYING = {"KXBTC": "BTC", "KXBTCD": "BTC", "KXETH": "ETH", "KXETHD": "ETH", "KXSOLD": "SOL", "KXSOL": "SOL"}
STRIKE_TYPE = {
    "greater": "above",
    "greater_or_equal": "above_or_equal",
    "less": "below",
    "less_or_equal": "below_or_equal",
    "between": "between",
}


def _get(ctx: RunContext, path: str, params: dict[str, Any] | None = None) -> LiveFetch:
    data, result = ctx.http.get_json(BASE + path, source=SOURCE, params=params)
    return LiveFetch(data=data, endpoint=result.url, latency_ms=result.latency_ms)


def _fetch(ctx: RunContext, resource: str, path: str, params: dict[str, Any] | None = None) -> SourcePayload:
    return ctx.gateway.fetch(SOURCE, resource, lambda: _get(ctx, path, params))


def resolve_ticker(ctx: RunContext, symbol: str) -> tuple[str | None, str | None, list[SourcePayload]]:
    """Return (ticker, issue, payloads) for a ticker or EVENT@STRIKE selector."""
    if "@" not in symbol:
        return symbol.strip().upper(), None, []
    event, _, strike_txt = symbol.partition("@")
    strike = to_float(strike_txt)
    if strike is None:
        return None, f"selector '{symbol}' needs a numeric strike after '@'", []
    payload = _fetch(ctx, f"markets:event:{event.upper()}", "/markets", {"event_ticker": event.upper(), "limit": 200})
    if not payload.ok or not isinstance(payload.data, dict):
        return None, f"event {event} unavailable: {payload.error}", [payload]
    markets = [m for m in payload.data.get("markets") or [] if to_float(m.get("floor_strike")) is not None]
    if not markets:
        return None, f"event {event} has no strike markets", [payload]
    best = min(markets, key=lambda m: abs((to_float(m.get("floor_strike")) or 0) - strike))
    return str(best.get("ticker")), None, [payload]


def load(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    fee = default_fee_model(ref.venue, InstrumentKind.BINARY)
    ticker, issue, pre = resolve_ticker(ctx, ref.symbol)
    if ticker is None:
        return AdapterResult(unavailable_snapshot(ref, InstrumentKind.BINARY, issue or "unresolved Kalshi symbol", fee))
    market_p = _fetch(ctx, f"market:{ticker}", f"/markets/{ticker}")
    if not market_p.ok or not isinstance(market_p.data, dict) or not isinstance(market_p.data.get("market"), dict):
        return AdapterResult(
            unavailable_snapshot(
                ref, InstrumentKind.BINARY, f"Kalshi market {ticker} unavailable: {market_p.error}", fee
            )
        )
    m = market_p.data["market"]
    issues: list[str] = []
    book_p = _fetch(ctx, f"orderbook:{ticker}", f"/markets/{ticker}/orderbook")
    books = []
    if book_p.ok and isinstance(book_p.data, dict):
        ob = book_p.data.get("orderbook_fp") or book_p.data.get("orderbook") or {}
        yes_bids = [(to_float(p) or 0.0, to_float(s) or 0.0) for p, s in (ob.get("yes_dollars") or ob.get("yes") or [])]
        no_bids = [(to_float(p) or 0.0, to_float(s) or 0.0) for p, s in (ob.get("no_dollars") or ob.get("no") or [])]
        if ob.get("yes") and not ob.get("yes_dollars"):  # legacy cents format
            yes_bids = [(p / 100.0, s) for p, s in yes_bids]
            no_bids = [(p / 100.0, s) for p, s in no_bids]
        books.append(
            book_view(
                book_p,
                side_label="yes",
                bids=yes_bids,
                asks=[(round(1 - p, 6), s) for p, s in no_bids],
                source_timestamp=None,
                raw_field="orderbook_fp.yes_dollars/no_dollars",
                derived_from="yes asks = 1 - no bids",
            )
        )
        books.append(
            book_view(
                book_p,
                side_label="no",
                bids=no_bids,
                asks=[(round(1 - p, 6), s) for p, s in yes_bids],
                source_timestamp=None,
                raw_field="orderbook_fp.no_dollars/yes_dollars",
                derived_from="no asks = 1 - yes bids",
            )
        )
        if not yes_bids and not no_bids:
            issues.append("order book is empty")
    else:
        issues.append(f"order book unavailable: {book_p.error}")

    series_ticker = str(m.get("event_ticker") or ticker).split("-")[0]
    series_p = _fetch(ctx, f"series:{series_ticker}", f"/series/{series_ticker}")
    sources_text = ""
    source_names: list[str] = []
    contract_url = None
    if series_p.ok and isinstance(series_p.data, dict):
        series = series_p.data.get("series") or {}
        srcs = [s for s in series.get("settlement_sources") or [] if isinstance(s, dict)]
        sources_text = "; ".join(f"{s.get('name')} ({s.get('url')})" for s in srcs)
        source_names = [str(s.get("name")) for s in srcs if s.get("name")]
        contract_url = series.get("contract_url")

    yes_bid = to_float(m.get("yes_bid_dollars"))
    yes_ask = to_float(m.get("yes_ask_dollars"))
    mid = (yes_bid + yes_ask) / 2 if yes_bid is not None and yes_ask is not None and yes_ask > 0 else None
    # The value is observed at close_time ("at 5 PM EST"); expected_expiration_time is when Kalshi
    # determines/pays the outcome, which can be minutes later.
    settle = parse_timestamp(m.get("close_time")) or parse_timestamp(m.get("expected_expiration_time"))
    comparator = STRIKE_TYPE.get(str(m.get("strike_type") or ""))
    status = str(m.get("status") or "unknown").lower()
    underlying = SERIES_UNDERLYING.get(series_ticker)
    structured = ContractTerms(
        underlying=underlying,
        comparator=comparator,  # type: ignore[arg-type]
        strike=to_float(m.get("floor_strike")),
        strike_upper=to_float(m.get("cap_strike")),
        settlement_time=settle,
        settlement_source="; ".join(source_names) or None,
        early_close_possible=bool(m.get("can_close_early")) if m.get("can_close_early") is not None else None,
        resolution_mechanism=(
            f"exchange-determined (Kalshi); expected expiration {m.get('expected_expiration_time')}; "
            f"settlement timer {m.get('settlement_timer_seconds')}s"
        ),
        terms_source="structured_fields",
    )
    rule_text = "\n".join(
        x
        for x in [
            f"Title: {m.get('title') or ''}",
            f"Yes subtitle: {m.get('yes_sub_title') or ''}",
            f"Rules: {m.get('rules_primary') or ''}",
            f"Additional rules: {m.get('rules_secondary') or ''}",
            f"Settlement sources: {sources_text}" if sources_text else "",
            f"Close time: {m.get('close_time')}; expected expiration: {m.get('expected_expiration_time')}",
            f"Contract terms document: {contract_url}" if contract_url else "",
        ]
        if x
    )
    if status not in {"active", "open"}:
        issues.append(f"market status is '{status}'")
    snap = InstrumentSnapshot(
        id=ref.id,
        venue=ref.venue,
        symbol=ticker,
        kind=InstrumentKind.BINARY,
        display_name=f"Kalshi {ticker}: {m.get('title') or ''} {m.get('yes_sub_title') or ''}".strip()[:200],
        underlying=underlying,
        status=status,
        tradable=ref.tradable and status in {"active", "open"} and bool(books),
        reference_price=observed(
            market_p,
            mid,
            "probability",
            raw_field="market.yes_bid_dollars/yes_ask_dollars",
            raw_value=f"{m.get('yes_bid_dollars')}/{m.get('yes_ask_dollars')}",
            source_timestamp=parse_timestamp(m.get("updated_time")),
            note="YES mid",
        ),
        open_interest=observed(
            market_p, to_float(m.get("open_interest_fp")), "contracts", raw_field="market.open_interest_fp"
        ),
        volume_24h=observed(market_p, to_float(m.get("volume_24h_fp")), "contracts", raw_field="market.volume_24h_fp"),
        books=books,
        tick_size=0.01,
        lot_size=1.0,
        min_size=1.0,
        terms=None,
        fee_model=fee,
        data_status=worst_status([market_p.status, book_p.status, *[p.status for p in pre]]),
        issues=issues,
    )
    return AdapterResult(
        snapshot=snap,
        rule_text=rule_text,
        structured_terms=structured,
        extra={"result": m.get("result"), "settlement_value": m.get("expiration_value")},
    )
