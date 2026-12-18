"""Testnet order routing with record and replay.

* ``live`` / ``auto`` data mode: an order for a 1024EX-testnet instrument whose order book is live is
  signed and sent to the testnet host (the only allowlisted order host). The venue's reply is
  recorded as a fixture when ``--record-fixtures`` is on.
* ``fixture`` data mode: nothing is sent and no secret is read. The recorded reply for the same
  order (same request, order index and instrument) is replayed together with the body that was
  actually sent, labelled ``replayed``; without a recording the order is reported as not sent.
* ``cached`` data mode, or a book that is not live: nothing is sent.

Whether credentials were configured at recording time is recorded too (a boolean, never the key),
so a fixture replay reproduces the original refusal or submission on any machine.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from snowbank_core.config import DataMode
from snowbank_core.hashing import content_hash
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import DataStatus
from snowbank_core.sources import SourcePayload

from positionforge.execution.testnet import (
    BASE_URL,
    Ex1024TestnetClient,
    SubmitResult,
    credentials_present,
    parse_submit,
)

ORDERS_SOURCE = "1024ex_testnet_orders"
How = Literal["sent", "replayed", "not_sent"]


def order_key(request_sha256: str, index: int, instrument_id: str) -> str:
    """Identifies one order of one request: independent of the book, so a replay finds its recording."""
    return f"order:{request_sha256[:24]}:{index:02d}:{instrument_id}"


def _record(ctx: RunContext, resource: str, data: dict[str, Any], endpoint: str | None) -> None:
    if not ctx.settings.record_fixtures:
        return
    ctx.gateway.write_fixture(
        SourcePayload(
            source=ORDERS_SOURCE,
            resource=resource,
            status=DataStatus.LIVE,
            data=data,
            endpoint=endpoint,
            retrieved_at=ctx.clock.now(),
            content_sha256=content_hash(data),
        )
    )


def credentials_status(ctx: RunContext, request_sha256: str) -> tuple[bool, str]:
    """(credentials present, basis): the environment in live modes, the recording in fixture mode."""
    resource = f"credentials:{request_sha256[:24]}"
    if ctx.settings.data_mode is DataMode.FIXTURE:
        rec = ctx.gateway.load_fixture(ORDERS_SOURCE, resource)
        present = bool(rec is not None and isinstance(rec.data, dict) and rec.data.get("present"))
        return present, "recorded at capture time" if rec is not None else "no recording (treated as absent)"
    present = credentials_present(ctx.settings)
    _record(ctx, resource, {"present": present}, None)
    return present, "environment"


def not_sent(reason: str) -> SubmitResult:
    return SubmitResult(False, 0, None, None, None, reason, None)


def send(
    ctx: RunContext,
    client: Callable[[], Ex1024TestnetClient],
    key: str,
    path: str,
    body: dict[str, Any],
    *,
    book_live: bool,
) -> tuple[SubmitResult, How, dict[str, Any] | None]:
    """Send (live), replay (fixture) or refuse. Returns (result, how, body actually sent)."""
    mode = ctx.settings.data_mode
    if mode is DataMode.FIXTURE:
        rec = ctx.gateway.load_fixture(ORDERS_SOURCE, key)
        if rec is None or not isinstance(rec.data, dict):
            reason = "fixture mode: no recorded testnet reply for this order; nothing was sent"
            return not_sent(reason), "not_sent", None
        sent = rec.data.get("sent_body")
        result = parse_submit(int(rec.data.get("http_status", 0)), rec.data.get("reply") or {})
        return result, "replayed", sent if isinstance(sent, dict) else None
    if mode is DataMode.CACHED or not book_live:
        return not_sent("testnet orders are sent only against a live order book; nothing was sent"), "not_sent", None
    status, reply = client().request("POST", path, body)
    if status:
        _record(ctx, key, {"http_status": status, "reply": reply, "sent_body": body}, BASE_URL + path)
    return parse_submit(status, reply), "sent", body
