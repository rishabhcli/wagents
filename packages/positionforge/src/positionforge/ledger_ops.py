"""Ledger operations: list, show, replay and mark (re-price, accrue funding, settle, check triggers)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from snowbank_core.hashing import sha256_hex
from snowbank_core.service import ProductService
from snowbank_core.timeutil import parse_timestamp

from positionforge.adapters import infer_kind, load_instrument
from positionforge.execution.paper import simulate_fill
from positionforge.ledger import Ledger, LedgerError, attribution, list_ledgers, replay
from positionforge.orders import build_order
from positionforge.schemas import ExecutionModeLabel, InstrumentKind, InstrumentRef, PositionForgeRequest, Side


def ledger_root(service: ProductService[Any, Any]) -> Any:
    return service.settings.home / "positionforge" / "ledgers"


def summarize(state: Any) -> dict[str, Any]:
    return {
        "portfolio_id": state.portfolio_id,
        "execution_mode": state.execution_mode,
        "capital": state.capital,
        "currency": state.currency,
        "equity": round(state.equity, 6),
        "cash": round(state.cash, 6),
        "realized_pnl": round(state.realized, 6),
        "unrealized_pnl": round(state.unrealized, 6),
        "fees_paid": round(state.fees, 6),
        "funding_paid": round(state.funding, 6),
        "positions": [
            {
                "instrument_id": iid,
                "side": p.side,
                "qty": p.qty,
                "avg_entry": round(p.avg_entry, 10),
                "mark": p.mark,
                "settled": p.settled,
                "outcome": p.outcome,
                "total_pnl": round(p.total, 6),
            }
            for iid, p in sorted(state.positions.items())
        ],
        "attribution": attribution(state),
        "orders": len(state.orders),
        "fills": len(state.fills),
        "marks": len(state.marks),
        "triggers_fired": state.triggers,
        "last_event_at": state.last_ts,
    }


def list_portfolios(service: ProductService[Any, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for path in list_ledgers(ledger_root(service)):
        ledger = Ledger(path.parent, path.stem)
        try:
            state = replay(ledger.events())
        except (LedgerError, ValueError, KeyError) as exc:
            out.append({"portfolio_id": path.stem, "error": str(exc)})
            continue
        out.append(
            {
                "portfolio_id": path.stem,
                "name": state.created.get("portfolio_name"),
                "mode": state.execution_mode,
                "equity": round(state.equity, 2),
                "events": len(ledger.events()),
            }
        )
    return out


def show(service: ProductService[Any, Any], portfolio_id: str) -> dict[str, Any]:
    ledger = Ledger(ledger_root(service), portfolio_id)
    if not ledger.exists():
        raise LedgerError(f"no ledger for {portfolio_id}")
    events = ledger.events()
    return {**summarize(replay(events)), "events": [{k: e[k] for k in ("seq", "ts", "type")} for e in events]}


def verify_and_replay(service: ProductService[Any, Any], portfolio_id: str) -> dict[str, Any]:
    ledger = Ledger(ledger_root(service), portfolio_id)
    if not ledger.exists():
        raise LedgerError(f"no ledger for {portfolio_id}")
    problems = ledger.verify()
    state = replay(ledger.events())
    return {"hash_chain_ok": not problems, "problems": problems, **summarize(state)}


def _side_value(snap: Any, side: str) -> float | None:
    label = "perp" if side in ("long", "short") else side
    book = next((b for b in snap.books if b.side_label == label), None)
    if book and book.bids and book.asks:
        return float((book.bids[0].price + book.asks[0].price) / 2)
    if snap.reference_price is not None:
        ref = float(snap.reference_price.value)
        if label == "perp":
            return ref
        return ref if side == "yes" else 1 - ref
    return None


def _settlement_result(snap: Any, extra: dict[str, Any], side: str) -> tuple[str | None, bool | None]:
    """Venue-reported outcome, if final. Returns (outcome label, side_wins)."""
    result = extra.get("result")
    if isinstance(result, str) and result.lower() in ("yes", "no"):
        outcome = result.lower()
        return outcome, outcome == side
    prices = extra.get("outcome_prices")
    if snap.status == "closed" and prices:
        try:
            import json

            vals = [float(x) for x in (json.loads(prices) if isinstance(prices, str) else prices)]
        except (ValueError, TypeError):
            vals = []
        if len(vals) == 2 and max(vals) >= 0.999:
            outcome = "yes" if vals[0] >= 0.999 else "no"
            return outcome, outcome == side
    return None, None


def mark(service: ProductService[Any, Any], portfolio_id: str, *, execute_exits: bool = False) -> dict[str, Any]:
    ledger = Ledger(ledger_root(service), portfolio_id)
    if not ledger.exists():
        raise LedgerError(f"no ledger for {portfolio_id}")
    if ledger.verify():
        raise LedgerError("ledger hash chain is broken; refusing to append (run `ledger replay` for details)")
    state = replay(ledger.events())
    created = state.created
    refs = {r["id"]: InstrumentRef.model_validate(r) for r in created.get("instrument_refs", [])}
    meta = {m["id"]: m for m in created.get("instruments", [])}
    rules = created.get("rules", {})
    ctx = service.new_context()
    actions: list[str] = []
    try:
        now: datetime = ctx.clock.now()
        last_mark = parse_timestamp(state.marks[-1]["as_of"]) if state.marks else parse_timestamp(created.get("as_of"))
        values: dict[str, float | None] = {}
        for iid, pos in sorted(state.positions.items()):
            if pos.settled or pos.qty <= 0 or iid not in refs:
                continue
            ref = refs[iid].model_copy(update={"kind": infer_kind(refs[iid])})
            res = load_instrument(ctx, ref)
            snap = res.snapshot
            value = _side_value(snap, pos.side)
            values[iid] = value
            info = meta.get(iid, {})
            if (
                res.rule_text is not None
                and info.get("rule_text_sha256")
                and sha256_hex(res.rule_text) != info["rule_text_sha256"]
            ):
                ledger.append(
                    "trigger_fired",
                    {
                        "trigger": "terms-change",
                        "instrument_id": iid,
                        "detail": "venue rule text changed since entry; re-validate hedges",
                    },
                    now,
                )
                actions.append(f"{iid}: settlement terms text changed")
            if pos.kind == "perpetual" and snap.funding_rate is not None and last_mark is not None:
                hours = max((now - last_mark).total_seconds() / 3600, 0.0)
                interval = snap.funding_interval_hours or float(info.get("funding_interval_hours") or 8.0)
                notional = pos.entry_mid_avg * pos.qty
                amount = pos.direction * snap.funding_rate.value * notional * hours / interval
                if hours > 0:
                    ledger.append(
                        "funding_accrual",
                        {
                            "instrument_id": iid,
                            "rate": snap.funding_rate.value,
                            "interval_hours": interval,
                            "hours": round(hours, 6),
                            "notional": notional,
                            "amount": amount,
                            "source_status": snap.data_status.value,
                        },
                        now,
                    )
            settle_at = parse_timestamp(info.get("settlement_time"))
            if pos.kind == "binary" and settle_at is not None and now >= settle_at:
                outcome, wins = _settlement_result(snap, res.extra, pos.side)
                if outcome is not None:
                    ledger.append(
                        "settlement",
                        {
                            "instrument_id": iid,
                            "status": "settled",
                            "outcome": outcome,
                            "side_wins": bool(wins),
                            "contracts": pos.qty,
                            "payout_per_contract": pos.payout,
                            "source": snap.venue.value,
                        },
                        now,
                    )
                    actions.append(f"{iid}: settled {outcome} ({'win' if wins else 'loss'})")
                else:
                    actions.append(f"{iid}: settlement time passed, venue result not final yet")
            if pos.kind == "perpetual" and value is not None:
                d = pos.direction
                move = d * (value - pos.avg_entry) / pos.avg_entry if pos.avg_entry else 0.0
                fired = None
                if rules.get("stop_loss_pct") and move <= -float(rules["stop_loss_pct"]):
                    fired = "stop_loss"
                elif rules.get("take_profit_pct") and move >= float(rules["take_profit_pct"]):
                    fired = "take_profit"
                elif rules.get("time_stop") and now >= parse_timestamp(rules["time_stop"]):  # type: ignore[operator]
                    fired = "time_stop"
                elif abs(move) >= float(rules.get("rebalance_price_move_pct") or 1.0):
                    fired = "rebalance"
                if fired:
                    ledger.append(
                        "trigger_fired", {"trigger": fired, "instrument_id": iid, "move": move, "mark": value}, now
                    )
                    actions.append(f"{iid}: {fired} triggered at mark {value:.6g} (move {move:+.2%})")
                    if execute_exits and fired in ("stop_loss", "take_profit", "time_stop"):
                        exit_side = Side.SHORT if pos.side == "long" else Side.LONG
                        dummy_req = PositionForgeRequest.model_validate(
                            {
                                "portfolio_name": "exit",
                                "capital": state.capital,
                                "instruments": [refs[iid].model_dump(mode="json")],
                                "limits": {"max_drawdown_pct": 1.0},
                                "horizon": {"horizon_end": "2100-01-01T00:00:00Z"},
                                "execution": {"order_style": "market", "time_in_force": "IOC"},
                            }
                        )
                        order = build_order(
                            portfolio_id=portfolio_id,
                            index=90 + len(state.orders),
                            snapshot=snap,
                            side=exit_side,
                            size=pos.qty,
                            request=dummy_req,
                            mode=ExecutionModeLabel.PAPER,
                            created_at=now,
                            leverage=1,
                        )
                        order = order.model_copy(update={"reduce_only": True})
                        done, fills = simulate_fill(order, snap, now)
                        ledger.append("order_placed", done.model_dump(mode="json"), now)
                        for f in fills:
                            payload = {
                                **f.model_dump(mode="json"),
                                "instrument_id": iid,
                                "side": pos.side,
                                "mid_at_fill": _side_value(snap, pos.side),
                                "closing": True,
                            }
                            ledger.append("fill", payload, now)
                        actions.append(f"{iid}: paper exit {done.status}")
            time_stop_at = parse_timestamp(rules.get("time_stop"))
            if (
                pos.kind == "binary"
                and time_stop_at is not None
                and now >= time_stop_at
                and not (settle_at is not None and now >= settle_at)
            ):
                ledger.append("trigger_fired", {"trigger": "time_stop", "instrument_id": iid}, now)
                actions.append(f"{iid}: time stop reached before settlement; close at the bid")
        ledger.append(
            "mark",
            {
                "as_of": now.isoformat(),
                "values": values,
                "source": "ledger mark",
                "data_mode": service.settings.data_mode.value,
            },
            now,
        )
    finally:
        ctx.close()
    result = summarize(replay(ledger.events()))
    result["actions"] = actions
    result["sources"] = [r.model_dump(mode="json") for r in ctx.gateway.reports]
    return result


__all__ = ["InstrumentKind", "list_portfolios", "mark", "show", "summarize", "verify_and_replay"]
