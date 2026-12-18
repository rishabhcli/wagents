"""Payment Protocol gate: testnet-only, verified against the chain, replay-protected (offline fakes)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from snowbank_core.config import load_settings
from snowbank_core.payments import TESTNET_DENOM, PaymentError, PaymentGate

RECIPIENT = "fetch1sellerxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
SENDER = "agent1qbuyer"
HASH = "A" * 64


def _tx(
    memo: str, amount_atto: int, *, to: str = RECIPIENT, code: int = 0, denom: str = TESTNET_DENOM
) -> dict[str, Any]:
    return {
        "tx": {
            "body": {
                "memo": memo,
                "messages": [
                    {
                        "@type": "/cosmos.bank.v1beta1.MsgSend",
                        "from_address": "fetch1buyer",
                        "to_address": to,
                        "amount": [{"denom": denom, "amount": str(amount_atto)}],
                    }
                ],
            }
        },
        "tx_response": {"code": code, "txhash": HASH},
    }


def _gate(tmp_path: Path, tx: dict[str, Any] | None, clock: datetime | None = None) -> PaymentGate:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "rest-dorado.fetch.ai"
        if tx is None:
            return httpx.Response(404, json={"code": 5, "message": "tx not found"})
        return httpx.Response(200, json=tx)

    settings = load_settings(home=tmp_path, payments="testnet")
    now = clock or datetime(2026, 12, 18, 18, 0, tzinfo=UTC)
    return PaymentGate(
        settings, agent_name="thesislab", recipient=RECIPIENT, transport=httpx.MockTransport(handler), clock=lambda: now
    )


def test_payments_must_be_enabled_for_testnet(tmp_path: Path) -> None:
    with pytest.raises(PaymentError, match="disabled"):
        PaymentGate(load_settings(home=tmp_path), agent_name="x", recipient=RECIPIENT)


def test_quote_then_verified_payment_settles_once(tmp_path: Path) -> None:
    gate = _gate(tmp_path, None)
    req = gate.quote(sender=SENDER, product="thesislab", action="full_dossier", context={"request": {"q": 1}})
    assert req.accepted_funds[0].currency == "FET" and req.accepted_funds[0].amount == "0.75"
    assert req.recipient == RECIPIENT and req.metadata["network"] == "dorado-1"
    paid = _gate(tmp_path, _tx(req.reference, 750_000_000_000_000_000))
    ok = paid.verify(sender=SENDER, reference=req.reference, tx_hash=HASH, currency="FET")
    assert ok.ok, ok.reason
    pending = paid.settle(req.reference, HASH)
    assert pending is not None and pending.context == {"request": {"q": 1}}
    again = paid.verify(sender=SENDER, reference=req.reference, tx_hash=HASH, currency="FET")
    assert not again.ok  # reference consumed and tx spent


@pytest.mark.parametrize(
    ("tx_kwargs", "reason"),
    [
        ({"amount_atto": 10**17}, "required"),
        ({"amount_atto": 10**18, "to": "fetch1someoneelse"}, "required"),
        ({"amount_atto": 10**18, "code": 5}, "failed on chain"),
        ({"amount_atto": 10**18, "denom": "afet"}, "required"),
    ],
)
def test_bad_transactions_are_refused(tmp_path: Path, tx_kwargs: dict[str, Any], reason: str) -> None:
    req = _gate(tmp_path, None).quote(sender=SENDER, product="thesislab", action="full_dossier")
    gate = _gate(tmp_path, _tx(req.reference, **tx_kwargs))
    out = gate.verify(sender=SENDER, reference=req.reference, tx_hash=HASH, currency="FET")
    assert not out.ok and reason in out.reason


def test_wrong_memo_sender_missing_tx_and_expiry(tmp_path: Path) -> None:
    req = _gate(tmp_path, None).quote(sender=SENDER, product="thesislab", action="full_dossier")
    assert (
        "memo"
        in _gate(tmp_path, _tx("other", 10**18))
        .verify(sender=SENDER, reference=req.reference, tx_hash=HASH, currency="FET")
        .reason
    )
    assert (
        "another sender"
        in _gate(tmp_path, _tx(req.reference, 10**18))
        .verify(sender="agent1qother", reference=req.reference, tx_hash=HASH, currency="FET")
        .reason
    )
    assert (
        "not found"
        in _gate(tmp_path, None).verify(sender=SENDER, reference=req.reference, tx_hash=HASH, currency="FET").reason
    )
    late = datetime(2026, 12, 18, 18, 0, tzinfo=UTC) + timedelta(hours=1)
    assert (
        "expired"
        in _gate(tmp_path, _tx(req.reference, 10**18), clock=late)
        .verify(sender=SENDER, reference=req.reference, tx_hash=HASH, currency="FET")
        .reason
    )
    assert (
        "not a transaction hash"
        in _gate(tmp_path, None)
        .verify(sender=SENDER, reference=req.reference, tx_hash="0xnothex!", currency="FET")
        .reason
    )


def test_unpriced_action_is_refused(tmp_path: Path) -> None:
    with pytest.raises(PaymentError, match="not a paid action"):
        _gate(tmp_path, None).quote(sender=SENDER, product="marketgrid", action="summary")


def test_payment_protocol_builds() -> None:
    from snowbank_core.payments import build_payment_protocol

    class _G:
        pass

    async def on_paid(ctx: Any, sender: str, pending: Any) -> None:
        return None

    proto = build_payment_protocol(_G(), on_paid)  # type: ignore[arg-type]
    assert proto.name == "AgentPaymentProtocol"
