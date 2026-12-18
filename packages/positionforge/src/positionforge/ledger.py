"""Event-sourced paper/testnet ledger.

Each portfolio is a JSONL file under ``<SNOWBANK_HOME>/positionforge/ledgers/<portfolio_id>.jsonl``.
Every event carries ``seq``, ``ts``, ``type``, ``payload``, ``prev_hash`` and ``hash`` =
sha256(canonical JSON of the other fields), so the file is a tamper-evident hash chain. State is
never stored; it is rebuilt by replaying events.

Accounting (per position, currency units):
    entry_mid_cost  = sum(mid_at_fill x size)      paid      = sum(fill_price x size)
    spread_slippage = |paid - entry_mid_cost|      fees      = sum(fill fees)
    price_pnl       = perps: d (mark - entry_mid_avg) qty;  binaries: mark_value qty - entry_mid_cost
    settlement_pnl  = binaries after settlement: payout x win x qty - entry_mid_cost
    total           = price_pnl + settlement_pnl - spread_slippage - fees - funding
    equity          = capital + sum(total)
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from snowbank_core.hashing import canonical_json, sha256_hex
from snowbank_core.redaction import redact

GENESIS = "0" * 64


class LedgerError(Exception):
    pass


class Ledger:
    def __init__(self, root: Path, portfolio_id: str) -> None:
        self.root = root
        self.portfolio_id = portfolio_id
        self.path = root / f"{portfolio_id}.jsonl"

    def exists(self) -> bool:
        return self.path.is_file()

    def events(self) -> list[dict[str, Any]]:
        if not self.path.is_file():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
        return out

    def head(self) -> tuple[int, str]:
        events = self.events()
        if not events:
            return 0, GENESIS
        return int(events[-1]["seq"]), str(events[-1]["hash"])

    def append(self, event_type: str, payload: dict[str, Any], ts: datetime) -> dict[str, Any]:
        seq, prev = self.head()
        body = {"seq": seq + 1, "ts": ts.isoformat(), "type": event_type, "payload": redact(payload), "prev_hash": prev}
        event = {**body, "hash": sha256_hex(canonical_json(body))}
        self.root.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        return event

    def verify(self) -> list[str]:
        problems: list[str] = []
        prev = GENESIS
        for i, event in enumerate(self.events(), start=1):
            body = {k: event[k] for k in ("seq", "ts", "type", "payload", "prev_hash")}
            if event.get("seq") != i:
                problems.append(f"event {i}: sequence {event.get('seq')} out of order")
            if event.get("prev_hash") != prev:
                problems.append(f"event {i}: prev_hash does not match the previous event")
            if sha256_hex(canonical_json(body)) != event.get("hash"):
                problems.append(f"event {i}: hash mismatch (record altered)")
            prev = str(event.get("hash"))
        return problems


def list_ledgers(root: Path) -> list[Path]:
    return sorted(root.glob("*.jsonl")) if root.is_dir() else []


def find_by_request(root: Path, request_sha256: str) -> str | None:
    """Portfolio id of a ledger created by exactly this request (its first event records the hash)."""
    if not root.is_dir():
        return None
    for path in sorted(root.glob(f"pf-*-{request_sha256[:6]}-*.jsonl")):
        try:
            with path.open(encoding="utf-8") as fh:
                first = json.loads(fh.readline() or "{}")
        except (OSError, json.JSONDecodeError):
            continue
        if (first.get("payload") or {}).get("request_sha256") == request_sha256:
            return path.stem
    return None


# ---------------------------------------------------------------------------------------------
# replay
# ---------------------------------------------------------------------------------------------
@dataclass
class PositionBook:
    instrument_id: str
    kind: str
    side: str
    payout: float = 1.0
    qty: float = 0.0
    paid: float = 0.0
    entry_mid_cost: float = 0.0
    fees: float = 0.0
    funding: float = 0.0
    realized_price_pnl: float = 0.0
    realized_spread: float = 0.0  # entry spread/slippage of quantity already closed
    settlement_pnl: float = 0.0
    settled: bool = False
    outcome: str | None = None
    mark: float | None = None  # perps: price; binaries: value of one contract of this side
    execution_mode: str = "paper"

    @property
    def direction(self) -> float:
        return -1.0 if self.side == "short" else 1.0

    @property
    def avg_entry(self) -> float:
        return self.paid / self.qty if self.qty else 0.0

    @property
    def entry_mid_avg(self) -> float:
        return self.entry_mid_cost / self.qty if self.qty else 0.0

    @property
    def spread_slippage(self) -> float:
        return abs(self.paid - self.entry_mid_cost) + self.realized_spread

    @property
    def price_pnl(self) -> float:
        if self.settled or self.qty == 0 or self.mark is None:
            return self.realized_price_pnl
        if self.kind == "perpetual":
            return self.realized_price_pnl + self.direction * (self.mark - self.entry_mid_avg) * self.qty
        return self.realized_price_pnl + self.mark * self.qty - self.entry_mid_cost

    @property
    def unrealized(self) -> float:
        if self.settled or self.qty == 0 or self.mark is None:
            return 0.0
        if self.kind == "perpetual":
            return self.direction * (self.mark - self.avg_entry) * self.qty
        return (self.mark - self.avg_entry) * self.qty

    @property
    def total(self) -> float:
        return self.price_pnl + self.settlement_pnl - self.spread_slippage - self.fees - self.funding


@dataclass
class LedgerState:
    portfolio_id: str
    capital: float = 0.0
    currency: str = "USD"
    execution_mode: str = "paper"
    created: dict[str, Any] = field(default_factory=dict)
    positions: dict[str, PositionBook] = field(default_factory=dict)
    orders: dict[str, dict[str, Any]] = field(default_factory=dict)
    fills: list[dict[str, Any]] = field(default_factory=list)
    settlements: list[dict[str, Any]] = field(default_factory=list)
    marks: list[dict[str, Any]] = field(default_factory=list)
    triggers: list[dict[str, Any]] = field(default_factory=list)
    last_ts: str | None = None

    @property
    def fees(self) -> float:
        return sum(p.fees for p in self.positions.values())

    @property
    def funding(self) -> float:
        return sum(p.funding for p in self.positions.values())

    @property
    def total_pnl(self) -> float:
        return sum(p.total for p in self.positions.values())

    @property
    def equity(self) -> float:
        return self.capital + self.total_pnl

    @property
    def unrealized(self) -> float:
        return sum(p.unrealized for p in self.positions.values())

    @property
    def realized(self) -> float:
        return self.total_pnl - self.unrealized

    @property
    def open_value(self) -> float:
        """Value of open positions: binaries at mark x qty, perps at unrealised P&L."""
        total = 0.0
        for p in self.positions.values():
            if p.settled or p.qty == 0:
                continue
            if p.kind == "binary":
                total += p.mark * p.qty if p.mark is not None else p.entry_mid_cost
            else:
                total += p.unrealized
        return total

    @property
    def cash(self) -> float:
        """Capital after premiums, fees, funding, settlements and realised P&L (equity - open value)."""
        return self.equity - self.open_value


def replay(events: list[dict[str, Any]]) -> LedgerState:
    if not events or events[0].get("type") != "portfolio_created":
        raise LedgerError("ledger must start with a portfolio_created event")
    first = events[0]["payload"]
    state = LedgerState(
        portfolio_id=str(first.get("portfolio_id")),
        capital=float(first.get("capital", 0.0)),
        currency=str(first.get("currency", "USD")),
        execution_mode=str(first.get("execution_mode", "paper")),
        created=first,
    )
    meta = {i["id"]: i for i in first.get("instruments", [])}
    for event in events[1:]:
        p = event["payload"]
        kind = event["type"]
        state.last_ts = event["ts"]
        if kind in ("order_placed", "order_updated"):
            state.orders[p["client_order_id"]] = {**state.orders.get(p["client_order_id"], {}), **p}
        elif kind == "fill":
            state.fills.append(p)
            iid = p["instrument_id"]
            info = meta.get(iid, {})
            pos = state.positions.get(iid)
            if pos is None:
                pos = PositionBook(
                    instrument_id=iid,
                    kind=str(info.get("kind", "perpetual")),
                    side=str(p["side"]),
                    payout=float(info.get("payout", 1.0)),
                    execution_mode=str(p.get("execution_mode", "paper")),
                )
                state.positions[iid] = pos
            size = float(p["size"])
            mid = float(p.get("mid_at_fill") or p["price"])
            if p.get("closing"):
                # reduce: realise price P&L vs the entry mid on the closed quantity
                closed = min(size, pos.qty)
                if pos.kind == "perpetual":
                    pos.realized_price_pnl += pos.direction * (float(p["price"]) - pos.entry_mid_avg) * closed
                else:
                    pos.realized_price_pnl += float(p["price"]) * closed - pos.entry_mid_avg * closed
                frac = closed / pos.qty if pos.qty else 0.0
                pos.realized_spread += abs(pos.paid - pos.entry_mid_cost) * frac
                pos.paid -= pos.paid * frac
                pos.entry_mid_cost -= pos.entry_mid_cost * frac
                pos.qty -= closed
                pos.fees += float(p.get("fee", 0.0))
            else:
                pos.qty += size
                pos.paid += float(p["price"]) * size
                pos.entry_mid_cost += mid * size
                pos.fees += float(p.get("fee", 0.0))
                if pos.mark is None:
                    pos.mark = mid  # valued at the entry mid until the first mark event
        elif kind == "funding_accrual":
            pos = state.positions.get(p["instrument_id"])
            if pos is not None:
                pos.funding += float(p["amount"])
        elif kind == "mark":
            state.marks.append(p)
            for iid, value in (p.get("values") or {}).items():
                pos = state.positions.get(iid)
                if pos is not None and value is not None:
                    pos.mark = float(value)
        elif kind == "settlement":
            state.settlements.append(p)
            pos = state.positions.get(p["instrument_id"])
            if pos is not None and p.get("status") == "settled":
                win = 1.0 if p.get("side_wins") else 0.0
                pos.settlement_pnl = pos.payout * win * pos.qty - pos.entry_mid_cost
                pos.settled = True
                pos.outcome = p.get("outcome")
                pos.mark = pos.payout * win
        elif kind == "trigger_fired":
            state.triggers.append(p)
    return state


def attribution(state: LedgerState) -> list[dict[str, float | str]]:
    rows: list[dict[str, float | str]] = []
    for iid, pos in sorted(state.positions.items()):
        rows.append(
            {
                "instrument_id": iid,
                "price_pnl": round(pos.price_pnl, 6),
                "funding_pnl": round(-pos.funding, 6),
                "fees": round(pos.fees, 6),
                "slippage": round(pos.spread_slippage, 6),
                "settlement_pnl": round(pos.settlement_pnl, 6),
                "total": round(pos.total, 6),
            }
        )
    return rows
