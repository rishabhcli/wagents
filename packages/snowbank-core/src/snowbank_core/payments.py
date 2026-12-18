"""Fetch.ai Agent Payment Protocol (seller role), testnet FET only.

Flow (``uagents_core.contrib.protocols.payment``, AgentPaymentProtocol 0.1.0):

    seller → buyer   RequestPayment(accepted_funds=[FET, fet_direct], recipient=<agent wallet>, reference=<id>)
    buyer  → seller  CommitPayment(funds, recipient, transaction_id=<tx hash>, reference)
    seller → buyer   CompletePayment(transaction_id)   after the tx is verified, then the paid work runs
                     CancelPayment(reason)             when verification fails

Verification never trusts the buyer's message: the transaction is read from the Fetch **Dorado
testnet** REST API and must be a successful ``MsgSend`` to this agent's wallet, in ``atestfet``, for at
least the quoted amount, carrying the payment reference as its memo, and never seen before (replay
protection). There is no mainnet path: ``Settings.payments`` must be ``"testnet"`` and the chain id must
be ``dorado-1``.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import httpx

from snowbank_core.config import Settings
from snowbank_core.errors import SnowbankError
from snowbank_core.logging import get_logger, log_event

_LOG = get_logger("payments")

TESTNET_CHAIN_ID = "dorado-1"
TESTNET_REST = "https://rest-dorado.fetch.ai"
TESTNET_DENOM = "atestfet"
ATTO = Decimal(10) ** 18
CURRENCY = "FET"
METHOD = "fet_direct"

# Testnet prices in FET, mirroring the USD price points in docs/<product>.md ("Marketplace description and
# pricing"). Summaries and fixture replays stay free; these are the premium actions.
PRICES: dict[str, dict[str, tuple[str, str]]] = {
    "marketgrid": {"full_snapshot": ("0.15", "Full MarketGrid snapshot with settlement interpretation")},
    "thesislab": {"full_dossier": ("0.75", "Live ThesisLab dossier (papers, evidence, walk-forward, paper call)")},
    "positionforge": {"testnet_execution": ("1.0", "PositionForge execution on 1024EX testnet with ledger")},
}


class PaymentError(SnowbankError):
    code = "payment_error"


@dataclass
class PendingPayment:
    reference: str
    sender: str
    product: str
    action: str
    amount: str
    recipient: str
    created_at: str
    expires_at: str
    context: dict[str, Any] = field(default_factory=dict)

    def expired(self, now: datetime) -> bool:
        return now >= datetime.fromisoformat(self.expires_at)


@dataclass
class Verification:
    ok: bool
    reason: str
    tx_hash: str | None = None
    paid_atto: int | None = None


def _to_atto(amount: str) -> int:
    try:
        value = Decimal(amount)
    except InvalidOperation as exc:
        raise PaymentError(f"invalid amount {amount!r}") from exc
    if value <= 0:
        raise PaymentError(f"amount must be positive, got {amount}")
    return int(value * ATTO)


class PaymentLedger:
    """Pending requests and spent transaction hashes, persisted under ``<home>/payments/<agent>.json``."""

    def __init__(self, settings: Settings, agent_name: str) -> None:
        self.path: Path = settings.home / "payments" / f"{agent_name}.json"

    def _load(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError):
            pass
        data.setdefault("pending", {})
        data.setdefault("spent", {})
        return data

    def _save(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def add(self, pending: PendingPayment) -> None:
        data = self._load()
        data["pending"][pending.reference] = pending.__dict__
        self._save(data)

    def get(self, reference: str) -> PendingPayment | None:
        raw = self._load()["pending"].get(reference)
        return PendingPayment(**raw) if raw else None

    def pop(self, reference: str) -> None:
        data = self._load()
        data["pending"].pop(reference, None)
        self._save(data)

    def is_spent(self, tx_hash: str) -> bool:
        return tx_hash.upper() in self._load()["spent"]

    def mark_spent(self, tx_hash: str, reference: str) -> None:
        data = self._load()
        data["spent"][tx_hash.upper()] = {"reference": reference, "at": datetime.now(UTC).isoformat()}
        self._save(data)


class PaymentGate:
    """Quote, verify and settle testnet FET payments for premium actions."""

    def __init__(
        self,
        settings: Settings,
        *,
        agent_name: str,
        recipient: str,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], datetime] | None = None,
        deadline_seconds: int = 600,
    ) -> None:
        if settings.payments != "testnet":
            raise PaymentError("payments are disabled (SNOWBANK_PAYMENTS must be 'testnet'; mainnet is not supported)")
        if not recipient.startswith("fetch1"):
            raise PaymentError("recipient must be a fetch1… wallet address")
        self.settings = settings
        self.agent_name = agent_name
        self.recipient = recipient
        self.ledger = PaymentLedger(settings, agent_name)
        self._transport = transport
        self._clock = clock or (lambda: datetime.now(UTC))
        self.deadline_seconds = deadline_seconds

    # -- quoting -------------------------------------------------------------------------------
    def price(self, product: str, action: str) -> tuple[str, str] | None:
        return PRICES.get(product, {}).get(action)

    def quote(self, *, sender: str, product: str, action: str, context: dict[str, Any] | None = None) -> Any:
        """Create a pending payment and the ``RequestPayment`` message to send to ``sender``."""
        from uagents_core.contrib.protocols.payment import Funds, RequestPayment

        priced = self.price(product, action)
        if priced is None:
            raise PaymentError(f"{product}/{action} is not a paid action")
        amount, description = priced
        now = self._clock()
        pending = PendingPayment(
            reference=f"sb-{uuid.uuid4().hex[:20]}",
            sender=sender,
            product=product,
            action=action,
            amount=amount,
            recipient=self.recipient,
            created_at=now.isoformat(),
            expires_at=(now + timedelta(seconds=self.deadline_seconds)).isoformat(),
            context=context or {},
        )
        self.ledger.add(pending)
        log_event(_LOG, 20, "payment requested", product=product, action=action, amount=amount, ref=pending.reference)
        return RequestPayment(
            accepted_funds=[Funds(amount=amount, currency=CURRENCY, payment_method=METHOD)],
            recipient=self.recipient,
            deadline_seconds=self.deadline_seconds,
            reference=pending.reference,
            description=f"{description} (Fetch testnet FET; send with memo = reference)",
            metadata={"network": TESTNET_CHAIN_ID, "denom": TESTNET_DENOM, "memo": pending.reference},
        )

    # -- verification --------------------------------------------------------------------------
    def _fetch_tx(self, tx_hash: str) -> dict[str, Any] | None:
        url = f"{TESTNET_REST}/cosmos/tx/v1beta1/txs/{tx_hash}"
        with httpx.Client(transport=self._transport, timeout=20.0) as client:
            resp = client.get(url)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        data: dict[str, Any] = resp.json()
        return data

    def verify(self, *, sender: str, reference: str | None, tx_hash: str, currency: str) -> Verification:
        if not reference:
            return Verification(False, "the commit carries no payment reference")
        pending = self.ledger.get(reference)
        if pending is None:
            return Verification(False, f"unknown payment reference {reference}")
        if pending.sender != sender:
            return Verification(False, "the payment reference belongs to another sender")
        if pending.expired(self._clock()):
            return Verification(False, "the payment request has expired; ask again for a new quote")
        if currency.upper() != CURRENCY:
            return Verification(False, f"expected {CURRENCY}, got {currency}")
        tx_hash = tx_hash.strip()
        if not tx_hash or any(c not in "0123456789abcdefABCDEF" for c in tx_hash):
            return Verification(False, "transaction_id is not a transaction hash")
        if self.ledger.is_spent(tx_hash):
            return Verification(False, "this transaction was already used for another payment", tx_hash)
        try:
            data = self._fetch_tx(tx_hash)
        except httpx.HTTPError as exc:
            return Verification(False, f"could not read the transaction from the testnet: {exc}", tx_hash)
        if data is None:
            return Verification(False, "transaction not found on Fetch testnet (dorado-1) yet; retry shortly", tx_hash)
        resp = data.get("tx_response") or {}
        if int(resp.get("code", 1)) != 0:
            return Verification(False, f"transaction failed on chain (code {resp.get('code')})", tx_hash)
        body = (data.get("tx") or {}).get("body") or {}
        if (body.get("memo") or "").strip() != reference:
            return Verification(False, "the transaction memo does not match the payment reference", tx_hash)
        need = _to_atto(pending.amount)
        paid = 0
        for msg in body.get("messages") or []:
            if msg.get("@type") != "/cosmos.bank.v1beta1.MsgSend" or msg.get("to_address") != self.recipient:
                continue
            for coin in msg.get("amount") or []:
                if coin.get("denom") == TESTNET_DENOM:
                    paid += int(coin.get("amount", "0"))
        if paid < need:
            return Verification(
                False,
                f"paid {Decimal(paid) / ATTO} testnet FET to this agent, {pending.amount} required",
                tx_hash,
                paid,
            )
        return Verification(True, "verified on Fetch testnet (dorado-1)", tx_hash, paid)

    def settle(self, reference: str, tx_hash: str) -> PendingPayment | None:
        """Mark a verified payment as spent and return its pending record (with the work context)."""
        pending = self.ledger.get(reference)
        self.ledger.mark_spent(tx_hash, reference)
        self.ledger.pop(reference)
        log_event(_LOG, 20, "payment settled", ref=reference, tx=tx_hash[:12])
        return pending


def build_payment_protocol(
    gate: PaymentGate,
    on_paid: Callable[[Any, str, PendingPayment], Any],
) -> Any:
    """Seller-side AgentPaymentProtocol. ``on_paid(ctx, sender, pending)`` runs the paid work (async)."""
    from uagents import Context, Protocol
    from uagents_core.contrib.protocols.payment import (
        CancelPayment,
        CommitPayment,
        CompletePayment,
        RejectPayment,
        payment_protocol_spec,
    )

    proto = Protocol(spec=payment_protocol_spec, role="seller")

    @proto.on_message(CommitPayment)
    async def on_commit(ctx: Context, sender: str, msg: Any) -> None:
        result = gate.verify(
            sender=sender, reference=msg.reference, tx_hash=msg.transaction_id, currency=msg.funds.currency
        )
        if not result.ok:
            await ctx.send(sender, CancelPayment(transaction_id=msg.transaction_id, reason=result.reason))
            return
        pending = gate.settle(str(msg.reference), msg.transaction_id)
        await ctx.send(sender, CompletePayment(transaction_id=msg.transaction_id))
        if pending is not None:
            await on_paid(ctx, sender, pending)

    @proto.on_message(RejectPayment)
    async def on_reject(ctx: Context, sender: str, msg: Any) -> None:
        log_event(_LOG, 20, "payment rejected by buyer", reason=(msg.reason or "")[:200])

    return proto
