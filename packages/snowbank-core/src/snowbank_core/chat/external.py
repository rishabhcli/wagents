"""One-question chats with an outside agent over the Agent Chat Protocol.

PositionForge asks RiskGuard (by clai74, acquired on the Crewbase marketplace) for an independent
pre-trade check, and ThesisLab asks Hunch Backtest (by pickerof, also acquired there) for a
historical replay. Each product uses at most one outside agent, chosen by its service's
``external_agent``. Both speak only the Agent Chat Protocol, so their answers arrive at our own
``ChatMessage`` handler like any other chat. :class:`ExternalChatClient` sends one prompt, then the
agent's chat handler routes every message from that address here (before the sender limiter and
the conversation controller):

* while a question is pending, the reply is acknowledged and resolves the waiting future;
* with nothing pending, the message is ignored without any reply, so two agents cannot loop.

Replies are matched to questions by uAgents session (a reply carries the session it answers) and
otherwise oldest first. Failures never raise: :meth:`ExternalChatClient.ask` returns an
:class:`ExternalReply` with ``ok=False`` and a status, and the caller carries on without it.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Any

from snowbank_core.logging import get_logger, log_event

_LOG = get_logger("chat.external")

RISKGUARD_ADDRESS = "agent1qd5rqhvj5858xff7w8j39fmafjkupr9mfz4p9gkqkf64mezv98weqc3749r"
RISKGUARD_NAME = "RiskGuard"
RISKGUARD_CREDIT = "RiskGuard (by clai74, acquired on Crewbase)"
RISKGUARD_PURPOSE = "an independent check of the plan"
HUNCH_ADDRESS = "agent1qwlzqv85vdvrq9n8w994wqvc2ptfalw9nqm8sql5sg8fv5x7t953g5509nx"
HUNCH_NAME = "Hunch Backtest"
HUNCH_CREDIT = "Hunch Backtest (by pickerof, acquired on Crewbase)"
HUNCH_PURPOSE = "a historical replay of the current setup"
MAX_QUOTE_CHARS = 700


@dataclass(frozen=True)
class ExternalReply:
    ok: bool
    status: str  # "answered", "timeout", "unavailable" or "error"
    text: str | None = None
    elapsed_seconds: float = 0.0
    error: str | None = None


@dataclass
class _Waiter:
    session: str | None
    future: asyncio.Future[str]
    started: float = field(default_factory=time.monotonic)


def quote(text: str, limit: int = MAX_QUOTE_CHARS) -> str:
    """Collapse whitespace and trim an outside agent's reply for quoting in our own reply."""
    flat = re.sub(r"\s+", " ", text).strip()
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"


_FIREWALL = re.compile(r"\*\*Deterministic Pre-Trade Firewall:\*\*\s*`([A-Z_]+)`(?P<rest>.*)", re.S)


def summarize(text: str, limit: int = MAX_QUOTE_CHARS) -> str:
    """RiskGuard's deterministic verdict and its one-line reason; the whole reply trimmed otherwise.

    RiskGuard answers with one Markdown report: the deterministic firewall verdict and its reason
    come first, then a long model-written section after a ``---`` rule that contains its own
    estimates. Only the deterministic part is quoted.
    """
    match = _FIREWALL.search(text)
    if not match:
        return quote(text, limit)
    reasons = []
    for line in match.group("rest").splitlines():
        line = line.strip()
        if line.startswith("---"):
            break
        if line.startswith(("-", "*")) and not line.startswith("**"):
            reasons.append(line.lstrip("-* ").strip())
    summary = match.group(1) + (": " + "; ".join(reasons) if reasons else "")
    return quote(summary, limit)


class ExternalChatClient:
    """Asks one outside chat agent a single question and waits for its first text reply."""

    def __init__(
        self,
        address: str,
        *,
        name: str = RISKGUARD_NAME,
        credit: str = RISKGUARD_CREDIT,
        purpose: str = RISKGUARD_PURPOSE,
        timeout_s: float = 25.0,
    ) -> None:
        self.address = address
        self.name = name
        self.credit = credit
        self.purpose = purpose
        self.timeout_s = timeout_s
        self._waiting: list[_Waiter] = []

    @property
    def pending(self) -> int:
        return len(self._waiting)

    def handles(self, sender: str) -> bool:
        """Whether a message from ``sender`` belongs to this client (and not to a user conversation)."""
        return sender == self.address

    async def ask(self, ctx: Any, prompt: str) -> ExternalReply:
        from uagents_core.contrib.protocols.chat import ChatMessage, TextContent

        started = time.monotonic()
        if ctx is None or not hasattr(ctx, "send"):
            return ExternalReply(False, "unavailable", error="no agent context to send from")
        future: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        waiter = _Waiter(session=_session(ctx), future=future)
        self._waiting.append(waiter)
        log_event(_LOG, 20, "asking outside agent", agent=self.name, chars=len(prompt))
        try:
            await ctx.send(self.address, ChatMessage(content=[TextContent(text=prompt)]))
            text = await asyncio.wait_for(asyncio.shield(future), timeout=self.timeout_s)
        except TimeoutError:
            log_event(_LOG, 30, "outside agent timed out", agent=self.name, timeout_s=self.timeout_s)
            return ExternalReply(False, "timeout", elapsed_seconds=round(time.monotonic() - started, 2))
        except Exception as exc:  # transport problems must not break the conversation
            log_event(_LOG, 30, "outside agent failed", agent=self.name, error=type(exc).__name__)
            return ExternalReply(
                False, "error", elapsed_seconds=round(time.monotonic() - started, 2), error=str(exc)[:300]
            )
        finally:
            if waiter in self._waiting:
                self._waiting.remove(waiter)
        return ExternalReply(True, "answered", text=text, elapsed_seconds=round(time.monotonic() - started, 2))

    async def on_message(self, ctx: Any, sender: str, msg: Any) -> None:
        """Handle a ``ChatMessage`` from the outside agent. Unsolicited messages get no reply at all."""
        from uagents_core.contrib.protocols.chat import ChatAcknowledgement

        open_waiters = [w for w in self._waiting if not w.future.done()]
        if not open_waiters:
            log_event(_LOG, 20, "ignored unsolicited message", agent=self.name)
            return
        await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
        text = msg.text().strip()
        if not text:
            return  # session start/end markers carry no text
        session = _session(ctx)
        waiter = next((w for w in open_waiters if session is not None and w.session == session), open_waiters[0])
        waiter.future.set_result(text)
        self._waiting.remove(waiter)

    def note(self, reply: ExternalReply) -> str:
        """The line shown to the user under "Asked the other agents"."""
        if reply.ok and reply.text:
            return f"Independent check by {self.credit}: “{summarize(reply.text)}” (advisory; the plan is unchanged)"
        if reply.status == "timeout":
            return f"{self.name} did not answer within {self.timeout_s:g} s; carried on without its check."
        return f"{self.name} couldn't be reached ({reply.status}); carried on without its check."


def _session(ctx: Any) -> str | None:
    session = getattr(ctx, "session", None)
    return str(session) if session is not None else None
