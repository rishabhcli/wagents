"""Multi-agent consultation: one Snowbank agent asks a sibling over the typed protocol.

``PeerClient.consult`` sends a ``SnowbankRequest`` with ``ctx.send_and_receive`` and waits for the
``SnowbankResponse``. Addresses come from ``config/agents.toml`` (``[agents.<product>] address = …``,
written when the agents are published) and fall back to the local address book. A missing address,
a timeout or any error becomes ``ConsultResult(ok=False, …)``: the caller carries on alone.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
import tomllib
import uuid
from pathlib import Path
from typing import Any, cast

from snowbank_core.chat.render import product_title
from snowbank_core.chat.types import ConsultRequest, ConsultResult, ProductName
from snowbank_core.config import Settings, find_repo_root
from snowbank_core.logging import get_logger, log_event

_LOG = get_logger("chat.peers")

SCHEMA_VERSIONS: dict[str, str] = {
    "marketgrid": "marketgrid.v1",
    "thesislab": "thesislab.v1",
    "positionforge": "positionforge.v1",
}
HANDOFF_TIMEOUT_S = 300


def agents_config_path() -> Path | None:
    override = os.environ.get("SNOWBANK_AGENTS_CONFIG")
    if override:
        return Path(override).expanduser()
    root = find_repo_root()
    return root / "config" / "agents.toml" if root else None


def read_agents_config(path: Path | None) -> dict[str, str]:
    """product -> address from ``[agents.<product>] address = "agent1…"``; empty when absent or unreadable."""
    if path is None or not path.is_file():
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        log_event(_LOG, 30, "agents config unreadable", path=str(path), error=str(exc))
        return {}
    agents = data.get("agents")
    if not isinstance(agents, dict):
        return {}
    out: dict[str, str] = {}
    for name, entry in agents.items():
        address = entry.get("address") if isinstance(entry, dict) else None
        if isinstance(address, str) and address.startswith("agent1"):
            out[str(name)] = address
    return out


class PeerClient:
    """Consults sibling Snowbank agents. Never raises: failures come back as ``ok=False`` results."""

    def __init__(self, settings: Settings, self_name: str, *, agents_config: Path | None = None) -> None:
        self.settings = settings
        self.self_name = self_name
        self._config_path = agents_config

    # -- addresses -----------------------------------------------------------------------------
    def addresses(self) -> dict[str, str]:
        from snowbank_core.agent import read_address_book

        out: dict[str, str] = {}
        for name, entry in read_address_book(self.settings).items():
            if isinstance(entry, dict) and isinstance(entry.get("address"), str):
                out[name] = entry["address"]
        # Published addresses win over the local book.
        out.update(read_agents_config(self._config_path or agents_config_path()))
        return out

    def address_for(self, product: str) -> str | None:
        return self.addresses().get(product)

    def product_for_address(self, address: str) -> str | None:
        for name, addr in self.addresses().items():
            if addr == address and name in SCHEMA_VERSIONS:
                return name
        return None

    # -- calls ---------------------------------------------------------------------------------
    async def consult(self, ctx: Any, req: ConsultRequest) -> ConsultResult:
        result, _ = await self._exchange(ctx, req.id, req.target, req.payload, "json", req.timeout_seconds)
        return result

    async def handoff(
        self, ctx: Any, target: ProductName, payload: dict[str, Any], *, timeout: int = HANDOFF_TIMEOUT_S
    ) -> tuple[ConsultResult, str | None]:
        """Run ``payload`` on ``target`` and return its chat-shaped Markdown (``response_format="chat"``)."""
        return await self._exchange(ctx, f"handoff-{uuid.uuid4().hex[:8]}", target, payload, "chat", timeout)

    async def _exchange(
        self,
        ctx: Any,
        rid: str,
        target: ProductName,
        payload: dict[str, Any],
        response_format: str,
        timeout: int,
    ) -> tuple[ConsultResult, str | None]:
        from snowbank_core.agent import SnowbankRequest, SnowbankResponse

        started = time.monotonic()

        def fail(status: str, error: str) -> tuple[ConsultResult, str | None]:
            log_event(_LOG, 30, "consult failed", target=target, status=status, error=error[:300])
            return (
                ConsultResult(
                    id=rid,
                    target=target,
                    ok=False,
                    status=status,
                    error=error[:500],
                    elapsed_seconds=round(time.monotonic() - started, 2),
                ),
                None,
            )

        if target == self.self_name:
            return fail("skipped", "an agent does not consult itself")
        if target not in SCHEMA_VERSIONS:
            return fail("unknown_target", f"unknown product {target!r}")
        address = self.address_for(target)
        if address is None:
            return fail("no_address", f"{product_title(target)} has no known address (not started or not published)")
        if ctx is None or not hasattr(ctx, "send_and_receive"):
            return fail("no_transport", "no agent context to send from")
        msg = SnowbankRequest(
            schema_version=SCHEMA_VERSIONS[target],
            payload_json=json.dumps(payload),
            response_format=response_format,
        )
        log_event(_LOG, 20, "consulting", target=target, id=rid, format=response_format)
        try:
            reply, status = await asyncio.wait_for(
                ctx.send_and_receive(address, msg, response_type=SnowbankResponse, timeout=timeout),
                timeout=timeout + 5,
            )
        except TimeoutError:
            return fail("timeout", f"no answer within {timeout} s")
        except Exception as exc:  # transport problems must not break the conversation
            return fail("error", f"{type(exc).__name__}: {exc}")
        if reply is None:
            detail = str(getattr(status, "detail", "") or "no reply")
            return fail("timeout" if "timeout" in detail.lower() else "undelivered", detail)
        if not isinstance(reply, SnowbankResponse):
            return fail("error", f"unexpected reply type {type(reply).__name__}")
        try:
            body = json.loads(reply.payload_json)
        except (TypeError, json.JSONDecodeError):
            return fail("error", "reply payload is not JSON")
        ok = reply.status != "error"
        error = None
        if not ok and isinstance(body, dict):
            error = str(body.get("message") or "the sibling agent reported an error")[:500]
        result = ConsultResult(
            id=rid,
            target=target,
            ok=ok,
            status=str(reply.status),
            payload=cast("dict[str, Any]", body) if isinstance(body, dict) else None,
            error=error,
            elapsed_seconds=round(time.monotonic() - started, 2),
        )
        return result, reply.report_markdown
