"""Event-sourced ledger: hash chain, tamper evidence, replayed P&L, settlement and attribution."""

from __future__ import annotations

import itertools
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from positionforge.ledger import GENESIS, Ledger, LedgerError, attribution, list_ledgers, replay

pytestmark = pytest.mark.unit

T0 = datetime(2026, 12, 18, 12, tzinfo=UTC)


def build(root: Path) -> Ledger:
    led = Ledger(root, "pf-test")
    led.append(
        "portfolio_created",
        {
            "portfolio_id": "pf-test",
            "capital": 10_000.0,
            "currency": "USD",
            "execution_mode": "paper",
            "instruments": [
                {"id": "perp", "kind": "perpetual", "payout": 1.0},
                {"id": "bin", "kind": "binary", "payout": 1.0},
            ],
        },
        T0,
    )
    led.append("order_placed", {"client_order_id": "o1", "instrument_id": "perp", "status": "filled"}, T0)
    led.append(
        "fill",
        {
            "instrument_id": "perp",
            "side": "long",
            "size": 0.1,
            "price": 100_010.0,
            "mid_at_fill": 100_000.0,
            "fee": 4.5,
            "execution_mode": "paper",
        },
        T0,
    )
    led.append(
        "fill",
        {
            "instrument_id": "bin",
            "side": "no",
            "size": 100,
            "price": 0.53,
            "mid_at_fill": 0.525,
            "fee": 1.75,
            "execution_mode": "paper",
        },
        T0,
    )
    return led


def test_hash_chain_and_tamper_detection(tmp_path: Path) -> None:
    led = build(tmp_path)
    events = led.events()
    assert events[0]["prev_hash"] == GENESIS and led.verify() == []
    assert all(e["prev_hash"] == p["hash"] for p, e in itertools.pairwise(events))
    assert led.head() == (4, events[-1]["hash"])
    lines = led.path.read_text().splitlines()
    doctored = json.loads(lines[2])
    doctored["payload"]["price"] = 90_000.0  # rewrite history: a better fill
    lines[2] = json.dumps(doctored)
    led.path.write_text("\n".join(lines) + "\n")
    problems = led.verify()
    assert any("hash mismatch" in p for p in problems)
    assert list_ledgers(tmp_path) == [led.path]


def test_replay_rebuilds_pnl_from_events(tmp_path: Path) -> None:
    led = build(tmp_path)
    state = replay(led.events())
    perp, binary = state.positions["perp"], state.positions["bin"]
    # at the entry mids: only the costs are realised
    assert perp.spread_slippage == pytest.approx(1.0) and binary.spread_slippage == pytest.approx(0.5)
    assert state.total_pnl == pytest.approx(-(1.0 + 4.5 + 0.5 + 1.75))
    assert state.equity == pytest.approx(10_000.0 + state.total_pnl)
    led.append("mark", {"values": {"perp": 101_000.0, "bin": 0.40}}, T0)
    led.append("funding_accrual", {"instrument_id": "perp", "amount": 0.75}, T0)
    marked = replay(led.events())
    assert marked.positions["perp"].price_pnl == pytest.approx(0.1 * 1_000.0)
    assert marked.positions["bin"].price_pnl == pytest.approx(100 * 0.40 - 100 * 0.525)
    assert marked.funding == pytest.approx(0.75)
    assert marked.equity == pytest.approx(marked.cash + marked.open_value)  # accounting identity
    led.append("settlement", {"instrument_id": "bin", "status": "settled", "side_wins": True, "outcome": "no"}, T0)
    settled = replay(led.events()).positions["bin"]
    assert settled.settled and settled.settlement_pnl == pytest.approx(100 * 1.0 - 100 * 0.525)
    rows = {r["instrument_id"]: r for r in attribution(replay(led.events()))}
    assert rows["bin"]["fees"] == pytest.approx(1.75) and rows["perp"]["funding_pnl"] == pytest.approx(-0.75)


def test_closing_fill_realises_pnl(tmp_path: Path) -> None:
    led = build(tmp_path)
    led.append(
        "fill",
        {
            "instrument_id": "perp",
            "side": "long",
            "size": 0.1,
            "price": 100_500.0,
            "mid_at_fill": 100_505.0,
            "fee": 4.5,
            "closing": True,
            "execution_mode": "paper",
        },
        T0,
    )
    pos = replay(led.events()).positions["perp"]
    assert pos.qty == pytest.approx(0.0)
    assert pos.realized_price_pnl == pytest.approx(0.1 * (100_500.0 - 100_000.0))
    assert pos.fees == pytest.approx(9.0)
    # bought 0.1 at 100,010 and sold at 100,500: +49 before fees, +40 after; the entry spread stays counted
    assert pos.total == pytest.approx(0.1 * (100_500.0 - 100_010.0) - 9.0)


@pytest.mark.failure
def test_replay_requires_a_creation_event(tmp_path: Path) -> None:
    with pytest.raises(LedgerError):
        replay([])
    with pytest.raises(LedgerError):
        replay([{"type": "fill", "payload": {}, "ts": T0.isoformat()}])


def test_secrets_are_redacted_before_writing(tmp_path: Path) -> None:
    led = Ledger(tmp_path, "pf-redact")
    led.append(
        "portfolio_created",
        {"portfolio_id": "pf-redact", "capital": 1.0, "note": "api_key=sk-live-abcdefghijklmnopqrstuvwxyz0123456789"},
        T0,
    )
    assert "abcdefghijklmnopqrstuvwxyz0123456789" not in led.path.read_text()
