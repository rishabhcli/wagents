"""The conversational brain shared by every Snowbank agent (Agent Chat Protocol).

``ChatController.handle(sender, msg)`` yields the ``ChatMessage`` objects to send back; the uAgents
glue sends the acknowledgement itself and then every yielded message, so this module is testable
without a running agent. Routing order:

1. card responses (form submit, review approve/reject, next-step buttons; standard ``MetadataContent``
   or the legacy JSON-in-text selection),
2. a JSON request,
3. help / greetings, alerts, stop watching, text approve/reject of a pending review, cancel/reset,
   "watch this", "full report", a numbered choice,
4. an answer to a pending form, a follow-up revision of the last request (``snowbank.revise_request``),
5. otherwise a new request (``draft_from_text`` → ``parse_request`` → ``chat_defaults``).

Before running, sibling agents are consulted (``plan_consultations``/``apply_consultations``), then a
progress message with an ETA goes out at once, the product runs in a thread, and the final reply is
rendered from ``chat_summary`` with a Detail card (or a Review card when a step executes something)
and ``EndSessionContent``. Raw JSON never goes into chat, and errors are short and human.
"""

from __future__ import annotations

import asyncio
import copy
import json
import math
import re
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import BaseModel
from uagents_core.contrib.protocols.chat import ChatMessage, EndSessionContent, MetadataContent, TextContent

from snowbank_core.chat import cards
from snowbank_core.chat.render import product_title, render_capabilities, render_issues, render_summary, split_markdown
from snowbank_core.chat.revise import Revision, apply_edits, revise_task, set_path
from snowbank_core.chat.session import CardRef, SessionManager, SessionState, SessionStore
from snowbank_core.chat.types import (
    ConsultRequest,
    ConsultResult,
    FormFieldSpec,
    NextStep,
    ProductName,
    SummaryRow,
)
from snowbank_core.chat.watches import WatchManager
from snowbank_core.errors import (
    ConfigError,
    InferenceError,
    RequestValidationError,
    SnowbankError,
    SourceFetchError,
)
from snowbank_core.logging import get_logger, log_event
from snowbank_core.redaction import redact_text
from snowbank_core.schemas import ErrorBody, ValidationIssue
from snowbank_core.service import ProductService, extract_json_object
from snowbank_core.timeutil import Clock

_LOG = get_logger("chat")

SLOW_NOTE_AFTER_S = 1.5

_HELP = re.compile(
    r"^\s*/?(help|start|menu|commands|options|what can you do|what do you do|who are you|what are you|"
    r"how does (this|it) work|how do i use (this|you))\s*[?.!]*\s*$",
    re.I,
)
# Discovery clients often ask for a short introduction and example in one turn.
_INTRO = re.compile(
    r"\b(?:what (?:can you do|do you do|are your (?:capabilities|skills|services))|"
    r"introduce yourself|(?:describe|explain|summarize|list) (?:briefly )?"
    r"(?:yourself|your (?:purpose|capabilities|services|skills)|what you (?:can )?do))\b",
    re.I,
)
_GREETING = re.compile(
    r"^\s*(hi|hello|hey|hiya|yo|gm|good (morning|afternoon|evening)|greetings)(\s+[\w.-]+)?\s*[!.,?]*\s*$", re.I
)
_ALERTS = re.compile(
    r"^\s*((any|show( me)?|list|my|what|check)\s+)?(new\s+|my\s+)?(alerts?|notifications?)(\s+(so far|yet|fired))?\s*\??\s*$",
    re.I,
)
_STOP_WATCH = re.compile(
    r"^\s*((stop|cancel|clear|remove|delete)\s+(all\s+)?(my\s+|the\s+)?(watch(es|ing)?|alerts?|monitoring)|unwatch)\b",
    re.I,
)
_WATCH = re.compile(r"^\s*(please\s+)?(watch|monitor|track|alert me|notify me|ping me|keep (an )?eye)\b", re.I)
_FULL = re.compile(
    r"^\s*(((show|send|give)( me)?\s+)?(the\s+)?(full|whole|complete|detailed|entire)\s+(report|analysis|details|"
    r"breakdown)|details|more details)\s*[.!?]*\s*$",
    re.I,
)
_CANCEL = re.compile(r"^\s*(cancel|never ?mind|forget it)\s*[.!]*\s*$", re.I)
_RESET = re.compile(r"^\s*(reset|start over|clear( (chat|conversation|history))?|new chat)\s*[.!]*\s*$", re.I)
_APPROVE = re.compile(
    r"^\s*(approve|approved|confirm|confirmed|yes|yes,? (please|go|go ahead|do it|execute)|go ahead|execute|do it)"
    r"\s*[.!]*\s*$",
    re.I,
)
_REJECT = re.compile(r"^\s*(reject|no|nope|don'?t|do not|cancel|stop)\s*[.!]*\s*$", re.I)
_STATUS_CHECK = re.compile(
    r"^\s*(?:status(?:\s+check)?|check\s+status|update|any\s+update|progress|eta|"
    r"how(?:'s|\s+is)\s+it\s+going|are\s+you\s+(?:done|still\s+working|there)|still\s+working)\s*[?.!]*\s*$",
    re.I,
)
_DIGIT = re.compile(r"^\s*#?(\d{1,2})\s*[.)]?\s*$")
_NUMBER_TOKEN = re.compile(r"[-+]?\$?\d[\d,]*(?:\.\d+)?\s*(?:%|k\b|m\b|bn\b)?", re.I)


@dataclass
class _ActiveRun:
    stage: str
    started_at: float
    estimated_seconds: int | None = None


class Peers(Protocol):
    """What the controller needs from the multi-agent layer (``PeerClient`` or a test double)."""

    async def consult(self, ctx: Any, req: ConsultRequest) -> ConsultResult: ...

    async def handoff(
        self, ctx: Any, target: ProductName, payload: dict[str, Any], *, timeout: int = ...
    ) -> tuple[ConsultResult, str | None]: ...

    def address_for(self, product: str) -> str | None: ...

    def product_for_address(self, address: str) -> str | None: ...


# --------------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------------
def _progress(text: str) -> ChatMessage:
    return ChatMessage(content=[TextContent(text=text)])


async def _finished_within(task: asyncio.Future[Any], seconds: float) -> bool:
    done, _ = await asyncio.wait({task}, timeout=seconds)
    return bool(done)


def _field_matches(issue_field: str, prefix: str) -> bool:
    return issue_field == prefix or issue_field.startswith((prefix + ".", prefix + "["))


def deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def coerce_value(raw: Any, spec: FormFieldSpec) -> tuple[Any, str | None]:
    """Convert one submitted form value to what the request expects. Returns (value, problem)."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None, "this is required" if spec.required else None
    if spec.kind == "number":
        if isinstance(raw, bool):
            return None, "expected a number"
        if isinstance(raw, int | float):
            number = float(raw)
        else:
            text = str(raw).strip().lower().replace(",", "").replace("$", "").replace("%", "")
            text = text.replace("usdc", "").replace("usdt", "").replace("usd", "").strip()
            mult = 1.0
            for suffix, factor in (("bn", 1e9), ("k", 1e3), ("m", 1e6)):
                if text.endswith(suffix):
                    mult, text = factor, text[: -len(suffix)].strip()
                    break
            try:
                number = float(text) * mult
            except ValueError:
                return None, "expected a number"
        if not math.isfinite(number):
            return None, "expected a finite number"
        if spec.scale is not None:
            return round(number * spec.scale, 12), None
        return (int(number) if number.is_integer() else number), None
    if spec.kind == "checkbox":
        if isinstance(raw, bool):
            return raw, None
        return str(raw).strip().lower() in {"true", "yes", "y", "on", "1", "checked"}, None
    if spec.kind == "select" and spec.options:
        text = str(raw).strip()
        for value, label in spec.options:
            if text.lower() in {value.lower(), label.lower()}:
                return value, None
        return None, "choose one of " + ", ".join(label for _, label in spec.options)
    return str(raw).strip(), None


def _label_core(label: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", label).strip()


def parse_form_text(text: str, specs: Sequence[FormFieldSpec]) -> dict[str, Any]:
    """Pull ``name: value`` answers for pending form fields out of a plain chat reply."""
    out: dict[str, Any] = {}
    for spec in specs:
        names = {spec.name, spec.name.replace("_", " "), _label_core(spec.label)}
        for name in sorted((n for n in names if n), key=len, reverse=True):
            match = re.search(rf"(?<!\w){re.escape(name)}\s*(?:[:=]|\bis\b|\bof\b|\bto\b)?\s*([^,;\n]+)", text, re.I)
            if not match:
                continue
            value = match.group(1).strip()
            if spec.kind == "number":
                number = _NUMBER_TOKEN.search(value)
                if number is None:
                    continue
                value = number.group(0)
            out[spec.name] = value
            break
    if not out and len(specs) == 1:
        bare = text.strip()
        if spec_kind_accepts(specs[0], bare):
            out[specs[0].name] = bare
    return out


def spec_kind_accepts(spec: FormFieldSpec, text: str) -> bool:
    if spec.kind == "number":
        return _NUMBER_TOKEN.fullmatch(text.strip()) is not None
    return 0 < len(text) <= 80


def friendly_error(exc: BaseException, title: str) -> str:
    """A short message for the user. Never a traceback; details go to the redacted log."""
    if isinstance(exc, RequestValidationError):
        return render_issues(title, exc.issues)
    if isinstance(exc, SourceFetchError):
        return (
            f"{title} couldn't reach a data source ({exc.source}). Nothing was executed. Try again in a minute, "
            "or ask about a different market or venue."
        )
    if isinstance(exc, InferenceError):
        return f"{title}'s language model is unavailable right now. Try again shortly, or send the request as JSON."
    if isinstance(exc, ConfigError):
        return f'{title} isn\'t configured for that on this server. Try a different request, or say "help".'
    if isinstance(exc, TimeoutError):
        return f"{title} took too long on that one. Try again, or narrow the request (fewer markets, shorter horizon)."
    if isinstance(exc, SnowbankError):
        return f'{title} couldn\'t finish: {redact_text(exc.message)[:240]}. Try rephrasing, or say "help".'
    return (
        f"Something went wrong inside {title} ({type(exc).__name__}). Nothing was executed. Try again, or say "
        '"help" for examples.'
    )


def error_body_json(exc: BaseException) -> str:
    if isinstance(exc, RequestValidationError):
        return ErrorBody(code=exc.code, message=exc.message, issues=exc.issues).model_dump_json()
    if isinstance(exc, SnowbankError):
        return ErrorBody(code=exc.code, message=exc.message).model_dump_json()
    return ErrorBody(code="internal_error", message=f"{type(exc).__name__}: {exc}").model_dump_json()


# --------------------------------------------------------------------------------------------
# controller
# --------------------------------------------------------------------------------------------
# Paid "full report" per product (the chat summary stays free). PositionForge prices testnet execution instead.
_FULL_REPORT_ACTIONS = {"marketgrid": "full_snapshot", "thesislab": "full_dossier"}


def without_recipient_mention(msg: ChatMessage, address: str) -> ChatMessage:
    """Remove ASI:One's leading @recipient, leaving the user's agent references intact."""
    if not address:
        return msg
    for index, block in enumerate(msg.content):
        if not isinstance(block, TextContent) or not block.text.strip():
            continue
        parts = block.text.split(maxsplit=1)
        if parts[0] != f"@{address}":
            return msg
        # Keep the envelope, card metadata and other text blocks. Do not mutate the received message.
        content = list(msg.content)
        content[index] = TextContent(text=parts[1] if len(parts) > 1 else "")
        return msg.copy(update={"content": content})
    return msg


class ChatController:
    def __init__(
        self,
        service: ProductService[Any, Any],
        store: SessionStore,
        peers: Peers | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.service = service
        self.peers = peers
        self.title = product_title(service.product)
        self.sessions = SessionManager(store, service.settings, service.product, clock=clock or service.clock)
        self.watches = WatchManager(service, self.sessions)
        # snowbank_core.payments.PaymentGate when SNOWBANK_PAYMENTS=testnet (set by build_agent), else None.
        self.payments: Any = None
        # snowbank_core.chat.external.ExternalChatClient for an outside advisory check (set by build_agent).
        self.external: Any = None
        self._active_lock = threading.Lock()
        self._active: dict[str, _ActiveRun] = {}

    def _begin_active(self, sender: str, stage: str, *, estimated_seconds: int | None = None) -> _ActiveRun:
        run_state = _ActiveRun(stage=stage, started_at=time.monotonic(), estimated_seconds=estimated_seconds)
        with self._active_lock:
            self._active[sender] = run_state
        return run_state

    def _update_active(
        self, sender: str, token: _ActiveRun, stage: str, *, estimated_seconds: int | None = None
    ) -> None:
        with self._active_lock:
            if self._active.get(sender) is token:
                token.stage = stage
                if estimated_seconds is not None:
                    token.estimated_seconds = estimated_seconds

    def _end_active(self, sender: str, token: _ActiveRun) -> None:
        with self._active_lock:
            if self._active.get(sender) is token:
                self._active.pop(sender, None)

    def _status_reply(self, sender: str, state: SessionState) -> str:
        with self._active_lock:
            active = self._active.get(sender)
        if active is not None:
            elapsed = max(0, round(time.monotonic() - active.started_at))
            if active.estimated_seconds is not None and active.estimated_seconds > elapsed:
                timing = f"{elapsed} s elapsed, ~{active.estimated_seconds - elapsed} s remaining"
            else:
                timing = f"{elapsed} s elapsed, finishing up"
            return f"Still working on your request ({active.stage}; {timing}). Your result will arrive here as soon as it finishes."
        now = self.sessions.now()
        watches = [w for w in state.watches if not w.done(now)]
        watch_note = f" Active watches: {len(watches)}." if watches else ""
        if state.last_summary and state.last_summary.get("headline"):
            first_line = str(state.last_summary["headline"]).splitlines()[0].strip()
            status = state.last_summary.get("status") or "complete"
            return f"No request is running right now. Last {self.title} result ({status}): {first_line}.{watch_note}"
        return f'No request is running right now.{watch_note} Send a question to run {self.title}, or say "help" for examples.'

    # -- entry point ------------------------------------------------------------------------------
    async def handle(self, sender: str, msg: ChatMessage, ctx: Any = None) -> AsyncIterator[ChatMessage]:
        """Yield every message to send in reply to ``msg`` (the acknowledgement is not included)."""
        try:
            recipient = getattr(getattr(ctx, "agent", None), "address", "")
            msg = without_recipient_mention(msg, recipient)
            reply = cards.parse_card_reply(msg)
            if reply is not None:
                self._turn(sender, "user", f"[button] {reply.action or 'form'}")
                async for out in self._on_card(sender, reply, ctx):
                    yield out
                return
            text = msg.text().strip()
            if not text:
                return  # session start/end markers carry no text
            self._turn(sender, "user", text)
            async for out in self._on_text(sender, text, ctx):
                yield out
        except Exception as exc:
            log_event(_LOG, 40, "chat turn failed", product=self.service.product, error=type(exc).__name__)
            _LOG.exception("chat turn failed")
            yield self._final(sender, friendly_error(exc, self.title))

    # -- text routing -------------------------------------------------------------------------------
    async def _on_text(self, sender: str, text: str, ctx: Any) -> AsyncIterator[ChatMessage]:
        payload = extract_json_object(text)
        if payload is not None:
            async for out in self._resolve_and_run(sender, payload, ctx, chat_defaults=False):
                yield out
            return
        state = self.sessions.load(sender)
        words = len(text.split())
        if _HELP.match(text) or _GREETING.match(text):
            yield self._help(sender)
            return
        if words <= 80 and _INTRO.search(text):
            prompts = self.service.starter_prompts
            example = f"\n\nTry “{prompts[0]}”" if prompts else ""
            if self.service.discovery_example:
                example = f"\n\n{self.service.discovery_example}"
            yield self._final(sender, f"{self.service.description}{example}")
            return
        if _ALERTS.match(text):
            yield self._final(sender, self.watches.alerts_text(sender))
            return
        if _STATUS_CHECK.match(text):
            yield self._final(sender, self._status_reply(sender, state))
            return
        if _STOP_WATCH.match(text):
            yield self._final(sender, self.watches.stop(sender))
            return
        if state.card is not None and state.card.kind == "review" and state.card.step is not None:
            if _APPROVE.match(text):
                async for out in self._execute(sender, state, state.card.step, ctx):
                    yield out
                return
            if _REJECT.match(text):
                self.sessions.update(sender, lambda s: setattr(s, "card", None))
                yield self._final(sender, "Cancelled. Nothing was executed.")
                return
        if _CANCEL.match(text):
            had = state.card is not None and state.card.kind in {"form", "review"}
            self.sessions.update(sender, lambda s: setattr(s, "card", None))
            yield self._final(sender, "OK, cancelled. Nothing was run." if had else "Nothing is pending.")
            return
        if _RESET.match(text):
            self.sessions.update(sender, _reset)
            yield self._final(sender, "Starting fresh. What would you like to look at?")
            return
        if _WATCH.match(text) and words <= 10 and state.last_response_path:
            yield self._final(sender, self.watches.start(sender))
            return
        if _FULL.match(text):
            for out in await self._full_report(sender, state, ctx):
                yield out
            return
        digit = _DIGIT.match(text)
        if digit:
            index = int(digit.group(1)) - 1
            if state.card is not None and state.card.kind == "carousel" and 0 <= index < len(state.card.prompts):
                async for out in self._new_request(sender, state.card.prompts[index], ctx):
                    yield out
                return
            if state.next_steps and 0 <= index < len(state.next_steps):
                async for out in self._next_step(sender, state, index, ctx):
                    yield out
                return
        if state.card is not None and state.card.kind == "form":
            async for out in self._form_text(sender, state.card, text, ctx):
                yield out
            return
        if state.last_request is not None:
            async for out in self._follow_up(sender, state.last_request, text, ctx):
                yield out
            return
        async for out in self._new_request(sender, text, ctx):
            yield out

    # -- card routing -------------------------------------------------------------------------------
    async def _on_card(self, sender: str, reply: cards.CardReply, ctx: Any) -> AsyncIterator[ChatMessage]:
        state = self.sessions.load(sender)
        card = state.card
        ref = reply.referenced_card
        action = reply.action
        if reply.cancelled:
            self.sessions.update(sender, lambda s: setattr(s, "card", None))
            yield self._final(sender, "OK, cancelled. Nothing was run.")
            return
        if action in (None, "form_submit"):
            if card is None or card.kind != "form" or (ref is not None and ref != card.card_id):
                yield self._final(
                    sender, "That form has expired. Send your request again and I'll ask for what's missing."
                )
                return
            async for out in self._form_values(sender, card, reply.values(), ctx):
                yield out
            return
        if action == "review":
            index = _as_int(reply.selection.get("step"))
            if reply.selection.get("decision") != "approve":
                self.sessions.update(sender, lambda s: setattr(s, "card", None))
                yield self._final(sender, "Cancelled. Nothing was executed.")
                return
            if ref is None or ref != state.steps_card_id or index is None:
                yield self._final(
                    sender,
                    "That confirmation has expired, so nothing was executed. Run the request again for a fresh one.",
                )
                return
            async for out in self._execute(sender, state, index, ctx):
                yield out
            return
        if action == "next_step":
            index = _as_int(reply.selection.get("step"))
            if ref is None or ref != state.steps_card_id or index is None:
                yield self._final(sender, "Those buttons belong to an older result. Use the latest one, or ask again.")
                return
            async for out in self._next_step(sender, state, index, ctx):
                yield out
            return
        if action == "full_report":
            for out in await self._full_report(sender, state, ctx):
                yield out
            return
        if action == "watch":
            yield self._final(sender, self.watches.start(sender))
            return
        if action == "prompt":
            index = _as_int(reply.selection.get("index"))
            prompts = list(self.service.starter_prompts)
            if index is not None and 0 <= index < len(prompts):
                async for out in self._new_request(sender, prompts[index], ctx):
                    yield out
                return
        if action == "revise" and isinstance(reply.selection.get("text"), str) and state.last_request:
            async for out in self._follow_up(sender, state.last_request, str(reply.selection["text"]), ctx):
                yield out
            return
        yield self._final(sender, 'I didn\'t recognise that button. Say "help" to see what I can do.')

    # -- next steps ---------------------------------------------------------------------------------
    async def _next_step(self, sender: str, state: SessionState, index: int, ctx: Any) -> AsyncIterator[ChatMessage]:
        if not 0 <= index < len(state.next_steps):
            yield self._final(sender, "That option isn't available any more. Ask again for fresh options.")
            return
        step = state.next_steps[index]
        if step.action == "handoff":
            async for out in self._handoff(sender, step, ctx):
                yield out
        elif step.action == "watch":
            yield self._final(sender, self.watches.start(sender))
        elif step.action == "full_report":
            for out in await self._full_report(sender, state, ctx):
                yield out
        elif step.action == "revise":
            text = str(step.payload.get("text") or step.label)
            if state.last_request is None:
                async for out in self._new_request(sender, text, ctx):
                    yield out
            else:
                async for out in self._follow_up(sender, state.last_request, text, ctx):
                    yield out
        else:  # execute: always behind a review card
            yield self._review_prompt(sender, state, index)

    def _review_prompt(self, sender: str, state: SessionState, index: int) -> ChatMessage:
        step = state.next_steps[index]
        card_id = uuid.uuid4()
        rows: list[SummaryRow] = []
        if state.last_summary and state.last_summary.get("headline"):
            rows = [SummaryRow(label="Result", value=str(state.last_summary["headline"]).splitlines()[0][:200])]
        content = cards.review_card(
            title=f"Review: {step.label}", rows=rows, step=step, step_index=index, card_id=card_id
        )
        ref = CardRef(card_id=str(card_id), kind="review", step=index, created_at=self.sessions.now())

        def save(s: SessionState) -> None:
            s.card = ref
            s.steps_card_id = str(card_id)

        self.sessions.update(sender, save)
        return self._final(
            sender,
            f'Please confirm "{step.label}": tap the approve button or reply "approve". Paper/testnet only.',
            content,
        )

    async def _execute(self, sender: str, state: SessionState, index: int, ctx: Any) -> AsyncIterator[ChatMessage]:
        if not 0 <= index < len(state.next_steps) or state.next_steps[index].action != "execute":
            yield self._final(sender, "That confirmation doesn't match an action I can run. Nothing was executed.")
            return
        if state.last_request is None:
            yield self._final(sender, "Your last request has expired, so nothing was executed. Please run it again.")
            return
        step = state.next_steps[index]
        payload = deep_merge(state.last_request, step.payload)
        self.sessions.update(sender, lambda s: setattr(s, "card", None))
        try:
            request = self.service.parse_request(payload)
        except RequestValidationError as exc:
            yield self._final(sender, render_issues(self.title, exc.issues))
            return
        action = self._paid_action("execute", payload)
        if action is not None:
            yield await self._request_payment(
                sender, ctx, action, {"kind": "execute", "payload": payload, "label": step.label}
            )
            return
        async for out in self._run(sender, request, ctx, consult=False, intro=f"Approved: {step.label}."):
            yield out

    # -- Payment Protocol (testnet FET; only when SNOWBANK_PAYMENTS=testnet) ---------------------------
    def _paid_action(self, kind: str, payload: dict[str, Any] | None = None) -> str | None:
        """The priced action for this step, or None when it is free (or payments are off)."""
        if self.payments is None:
            return None
        product = self.service.product
        action: str | None = None
        if kind == "full_report":
            action = _FULL_REPORT_ACTIONS.get(product)
        elif kind == "execute":
            mode = ((payload or {}).get("execution") or {}).get("mode")
            action = "testnet_execution" if mode == "testnet" else None
        return action if action is not None and self.payments.price(product, action) is not None else None

    async def _request_payment(self, sender: str, ctx: Any, action: str, context: dict[str, Any]) -> ChatMessage:
        req = self.payments.quote(sender=sender, product=self.service.product, action=action, context=context)
        if ctx is not None:
            await ctx.send(sender, req)
        funds = req.accepted_funds[0]
        return self._final(
            sender,
            f"This is a paid action: **{funds.amount} testnet {funds.currency}** on the Fetch testnet (dorado-1). "
            f"{req.description}.\n\nI've sent a payment request (Agent Payment Protocol). Pay `{req.recipient}` "
            f"with memo `{req.reference}` and commit the transaction hash. Nothing has run yet, and nothing "
            "runs until the payment is verified on chain.",
        )

    async def on_paid(self, ctx: Any, sender: str, pending: Any) -> None:
        """Run the work a verified payment unlocked and send the results to ``sender``."""
        context = dict(getattr(pending, "context", {}) or {})
        outs: list[ChatMessage] = []
        try:
            if context.get("kind") == "full_report":
                state = self.sessions.load(sender)
                outs = await self._full_report(sender, state, ctx, paid_path=str(context.get("path") or ""))
            elif context.get("kind") == "execute":
                request = self.service.parse_request(context.get("payload") or {})
                intro = f"Payment verified on Fetch testnet. Approved: {context.get('label') or 'execute'}."
                outs = [m async for m in self._run(sender, request, ctx, consult=False, intro=intro)]
        except Exception as exc:
            _LOG.exception("paid work failed")
            outs = [self._final(sender, friendly_error(exc, self.title))]
        for out in outs:
            await ctx.send(sender, out)

    async def _handoff(self, sender: str, step: NextStep, ctx: Any) -> AsyncIterator[ChatMessage]:
        if step.target is None:
            yield self._final(sender, "That button doesn't name an agent to hand off to.")
            return
        name = product_title(step.target)
        yield _progress(
            f"Handing this to **{name}** ({step.label}). Its answer will appear here; this can take a minute or two."
        )
        payload = step.payload or {"text": step.label}
        markdown: str | None = None
        if self.peers is None:
            result = ConsultResult(id="handoff", target=step.target, ok=False, status="unavailable", error="no peers")
        else:
            try:
                result, markdown = await self.peers.handoff(ctx, step.target, payload)
            except Exception as exc:  # the peer layer should not raise, but a handoff must never crash the chat
                result = ConsultResult(id="handoff", target=step.target, ok=False, status="error", error=str(exc))
        if markdown and result.ok:
            text = f"**From {name}:**\n\n{markdown}\n\nFor follow-ups on this, chat with {name} directly."
        elif markdown:
            text = f"**{name} needs more to go on:**\n\n{markdown}"
        else:
            address = self.peers.address_for(step.target) if self.peers is not None else None
            where = f" You can also message {name} directly at `{address}`." if address else ""
            reason = "timed out" if result.status == "timeout" else "isn't reachable right now"
            text = f"{name} {reason}, so I couldn't hand this over.{where}"
        chunks = split_markdown(text)
        for chunk in chunks[:-1]:
            yield _progress(chunk)
        yield self._final(sender, chunks[-1])

    # -- full report -----------------------------------------------------------------------------------
    async def _full_report(
        self, sender: str, state: SessionState, ctx: Any = None, *, paid_path: str | None = None
    ) -> list[ChatMessage]:
        path = paid_path or state.last_response_path
        action = None if paid_path else self._paid_action("full_report")
        if action is not None and path:
            return [await self._request_payment(sender, ctx, action, {"kind": "full_report", "path": path})]
        dumped = self.sessions.read_response(path)
        if dumped is None:
            return [self._final(sender, "I don't have a result in this conversation yet (they are kept for 24 h).")]
        response = self.service.response_model.model_validate(dumped)
        markdown = await asyncio.to_thread(self.service.render_markdown, response)
        chunks = split_markdown(markdown)
        return [_progress(c) for c in chunks[:-1]] + [self._final(sender, chunks[-1])]

    # -- help -----------------------------------------------------------------------------------------
    def _help(self, sender: str) -> ChatMessage:
        prompts = list(self.service.starter_prompts)
        text = render_capabilities(self.title, self.service.description, prompts)
        if not prompts:
            return self._final(sender, text)
        card_id = uuid.uuid4()
        content = cards.prompt_carousel(prompts, card_id)
        ref = CardRef(card_id=str(card_id), kind="carousel", prompts=prompts, created_at=self.sessions.now())
        self.sessions.update(sender, lambda s: setattr(s, "card", ref))
        return self._final(sender, text, content)

    # -- forms -----------------------------------------------------------------------------------------
    def _form_specs(self, issues: Sequence[ValidationIssue], missing: Sequence[str]) -> list[FormFieldSpec]:
        specs = self.service.form_fields()
        if not specs or not (issues or missing):
            return []
        chosen: set[str] = set()
        for issue in issues:
            matches = [s for s in specs if any(_field_matches(issue.field, f) for f in s.issue_fields)]
            if not matches:
                return []  # the form cannot fix this problem
            chosen.update(s.name for s in matches)
        for phrase in missing:
            low = phrase.lower()
            chosen.update(s.name for s in specs if any(k.lower() in low for k in s.missing_keys))
        return [s for s in specs if s.name in chosen]

    def _ask_or_explain(
        self,
        sender: str,
        draft: dict[str, Any],
        issues: Sequence[ValidationIssue],
        missing: Sequence[str],
        note: str | None = None,
    ) -> ChatMessage:
        specs = self._form_specs(issues, missing)
        prefix = f"{note}\n\n" if note else ""
        if not specs:
            example = self.service.starter_prompts[0] if self.service.starter_prompts else None
            return self._final(sender, prefix + render_issues(self.title, issues, example))
        invalid_reasons = [
            f"{i.field}: {i.problem}" if i.field not in {"<root>", ""} else i.problem
            for i in issues
            if i.code != "missing"
        ]
        if invalid_reasons and not note:
            prefix = "; ".join(invalid_reasons[:2]) + "\n\n"
        card_id = uuid.uuid4()
        open_missing = [p for p in missing if not any(k.lower() in p.lower() for s in specs for k in s.missing_keys)]
        ref = CardRef(
            card_id=str(card_id),
            kind="form",
            fields=[s.name for s in specs],
            draft=draft,
            missing=list(missing),
            created_at=self.sessions.now(),
        )
        self.sessions.update(sender, lambda s: setattr(s, "card", ref))
        lines = [
            prefix + f"To run {self.title} I need a bit more: " + ", ".join(s.label for s in specs) + ".",
            f"Fill in the form, or reply like `{specs[0].name}: …`" + (" (one per field)." if len(specs) > 1 else "."),
        ]
        if open_missing:
            lines.append("Also unclear: " + "; ".join(open_missing[:4]))
        title = f"{self.title} needs a few details"
        return self._final(sender, "\n".join(lines), cards.form_card(title=title, fields=specs, card_id=card_id))

    async def _form_values(
        self, sender: str, card: CardRef, values: dict[str, Any], ctx: Any
    ) -> AsyncIterator[ChatMessage]:
        specs = {s.name: s for s in self.service.form_fields()}
        draft = copy.deepcopy(card.draft or {})
        problems: list[str] = []
        filled: list[FormFieldSpec] = []
        for name in card.fields:
            spec = specs.get(name)
            if spec is None or name not in values:
                continue
            value, problem = coerce_value(values[name], spec)
            if problem:
                problems.append(f"{spec.label}: {problem}")
                continue
            if value is None:
                continue
            try:
                set_path(draft, spec.path, value)
            except ValueError as exc:
                problems.append(f"{spec.label}: {exc}")
                continue
            filled.append(spec)
        if isinstance(draft.get("missing_information"), list):
            draft["missing_information"] = [
                p
                for p in draft["missing_information"]
                if not any(k.lower() in str(p).lower() for s in filled for k in s.missing_keys)
            ]
        note = ("Some answers need fixing: " + "; ".join(problems)) if problems else None
        if not filled:
            note = note or "I didn't receive any values from the form."
        self.sessions.update(sender, lambda s: setattr(s, "card", None))
        async for out in self._resolve_and_run(sender, draft, ctx, chat_defaults=True, note=note):
            yield out

    async def _form_text(self, sender: str, card: CardRef, text: str, ctx: Any) -> AsyncIterator[ChatMessage]:
        specs = [s for s in self.service.form_fields() if s.name in card.fields]
        values = parse_form_text(text, specs)
        if values:
            async for out in self._form_values(sender, card, values, ctx):
                yield out
            return
        async for out in self._follow_up(sender, card.draft or {}, text, ctx, pending_form=card):
            yield out

    # -- follow-ups ----------------------------------------------------------------------------------------
    def _revise(self, base: dict[str, Any], text: str) -> Revision | None:
        try:
            rctx = self.service.new_context()
        except Exception:
            return None
        try:
            now = rctx.clock.now()
            result = rctx.engine.run(
                revise_task(
                    product=self.service.product,
                    request_schema=self.service.request_model.model_json_schema(),
                    previous=base,
                    message=text,
                    as_of_iso=now.isoformat(),
                )
            )
        except Exception as exc:  # inference problems mean "treat as a new request"
            log_event(_LOG, 30, "revise failed", product=self.service.product, error=type(exc).__name__)
            return None
        finally:
            rctx.close()
        return result.output

    async def _follow_up(
        self,
        sender: str,
        base: dict[str, Any],
        text: str,
        ctx: Any,
        *,
        pending_form: CardRef | None = None,
    ) -> AsyncIterator[ChatMessage]:
        active = self._begin_active(sender, "interpreting follow-up")
        try:
            task = asyncio.ensure_future(asyncio.to_thread(self._revise, base, text))
            if not await _finished_within(task, SLOW_NOTE_AFTER_S):
                yield _progress("Reading your message…")
            revision = await task
            if revision is None or not revision.is_follow_up or not revision.edits:
                if pending_form is not None:
                    self.sessions.update(sender, lambda s: setattr(s, "card", None))
                self._end_active(sender, active)
                async for out in self._new_request(sender, text, ctx, announce=False):
                    yield out
                return
            payload, applied, rejected = apply_edits(base, revision.edits, message=text)
            if not applied:
                reasons = "; ".join(rejected[:4]) or "no applicable change"
                yield self._final(
                    sender,
                    f"I read that as a change to your last request but couldn't apply it ({reasons}). "
                    "Could you restate it with the exact values?",
                )
                return
            intro = "Updated your previous request (" + ", ".join(applied[:6]) + ")."
            if rejected:
                intro += " Skipped: " + "; ".join(rejected[:3]) + "."
            self._end_active(sender, active)
            async for out in self._resolve_and_run(sender, payload, ctx, chat_defaults=False, intro=intro):
                yield out
        finally:
            self._end_active(sender, active)

    # -- new requests ----------------------------------------------------------------------------------------
    async def _new_request(
        self, sender: str, text: str, ctx: Any, *, announce: bool = True
    ) -> AsyncIterator[ChatMessage]:
        active = self._begin_active(sender, "parsing request")
        try:
            task = asyncio.ensure_future(asyncio.to_thread(self.service.draft_from_text, text))
            if announce and not await _finished_within(task, SLOW_NOTE_AFTER_S):
                yield _progress("Reading your request…")
            try:
                draft = await task
            except RequestValidationError as exc:
                example = self.service.starter_prompts[0] if self.service.starter_prompts else None
                yield self._final(sender, render_issues(self.title, exc.issues, example))
                return
            self._end_active(sender, active)
            async for out in self._resolve_and_run(sender, draft, ctx, chat_defaults=True):
                yield out
        finally:
            self._end_active(sender, active)

    async def _resolve_and_run(
        self,
        sender: str,
        draft: dict[str, Any],
        ctx: Any,
        *,
        chat_defaults: bool,
        note: str | None = None,
        intro: str | None = None,
    ) -> AsyncIterator[ChatMessage]:
        clean, missing = self.service.split_draft(draft)
        try:
            request = self.service.parse_request(clean)
        except RequestValidationError as exc:
            yield self._ask_or_explain(sender, draft, exc.issues, missing, note=note or intro)
            return
        if chat_defaults:
            request = self.service.chat_defaults(request)
        async for out in self._run(sender, request, ctx, consult=True, intro=intro):
            yield out

    # -- running ----------------------------------------------------------------------------------------------
    def _plans(self, request: BaseModel) -> list[ConsultRequest]:
        try:
            return list(self.service.plan_consultations(request))
        except Exception as exc:
            log_event(_LOG, 30, "plan_consultations failed", product=self.service.product, error=type(exc).__name__)
            return []

    async def _consult_one(self, ctx: Any, plan: ConsultRequest) -> ConsultResult:
        if self.peers is None:
            return ConsultResult(
                id=plan.id, target=plan.target, ok=False, status="unavailable", error="sibling agents not connected"
            )
        try:
            return await self.peers.consult(ctx, plan)
        except Exception as exc:
            return ConsultResult(id=plan.id, target=plan.target, ok=False, status="error", error=str(exc)[:300])

    async def consult_all(self, ctx: Any, plans: Sequence[ConsultRequest]) -> list[ConsultResult]:
        """Consult concurrently across siblings, one at a time per sibling (a reply is matched per peer)."""
        groups: dict[str, list[int]] = defaultdict(list)
        for i, plan in enumerate(plans):
            groups[plan.target].append(i)
        results: list[ConsultResult | None] = [None] * len(plans)

        async def run_group(indexes: list[int]) -> None:
            for i in indexes:
                results[i] = await self._consult_one(ctx, plans[i])

        await asyncio.gather(*(run_group(ix) for ix in groups.values()))
        return [r for r in results if r is not None]

    def _apply_consultations(self, request: Any, results: list[ConsultResult]) -> tuple[Any, list[str]]:
        try:
            request, lines = self.service.apply_consultations(request, results)
            lines = list(lines)
        except Exception as exc:
            log_event(_LOG, 30, "apply_consultations failed", product=self.service.product, error=type(exc).__name__)
            lines = ["Couldn't use the other agents' answers this time; carried on alone."]
        for r in results:
            if r.ok:
                continue
            name = product_title(r.target)
            if any(name.lower() in line.lower() for line in lines):
                continue
            why = {"timeout": "timed out", "no_address": "isn't reachable", "unavailable": "isn't connected here"}.get(
                r.status, "couldn't answer"
            )
            lines.append(f"{name} {why}; carried on without it.")
        return request, lines

    async def _run(
        self, sender: str, request: Any, ctx: Any, *, consult: bool, intro: str | None = None
    ) -> AsyncIterator[ChatMessage]:
        notes: list[str] = []
        lead = f"{intro}\n\n" if intro else ""
        active = self._begin_active(sender, f"preparing {self.title}")
        try:
            if consult:
                plans = self._plans(request)
                if plans:
                    asks = "; ".join(f"**{product_title(p.target)}** ({p.purpose})" for p in plans)
                    self._update_active(
                        sender,
                        active,
                        "consulting " + ", ".join(product_title(p.target) for p in plans),
                    )
                    yield _progress(f"{lead}Checking with {asks}…")
                    lead = ""
                    results = await self.consult_all(ctx, plans)
                    request, notes = self._apply_consultations(request, results)
            seconds = max(1, int(self.service.estimate_chat_seconds(request)))
            self._update_active(sender, active, f"running {self.title}", estimated_seconds=seconds)
            yield _progress(
                f"{lead}Running {self.title} now: fetching the data and checking every number. "
                f"This usually takes about {seconds} s."
            )
            response = await asyncio.to_thread(self.service.run, request, chat=True)
            prompt = self._external_prompt(request, response)
            if prompt is not None and self.external is not None:
                self._update_active(sender, active, f"asking {self.external.name}")
                yield _progress(f"Asking **{self.external.credit}** for {self.external.purpose}…")
                reply = await self.external.ask(ctx, prompt)
                notes.append(self._external_note(request, response, reply))
            yield self._deliver(sender, request, response, notes)
        finally:
            self._end_active(sender, active)

    def _external_prompt(self, request: Any, response: Any) -> str | None:
        if self.external is None:
            return None
        try:
            prompt = self.service.external_check_prompt(request, response)
        except Exception as exc:
            log_event(_LOG, 30, "external_check_prompt failed", product=self.service.product, error=type(exc).__name__)
            return None
        return prompt.strip() if isinstance(prompt, str) and prompt.strip() else None

    def _external_note(self, request: Any, response: Any, reply: Any) -> str:
        """The product's own line for the outside answer, else the client's generic one."""
        try:
            note = self.service.external_check_note(
                request, response, reply.status, reply.text, self.external.timeout_s
            )
        except Exception as exc:
            log_event(_LOG, 30, "external_check_note failed", product=self.service.product, error=type(exc).__name__)
            note = None
        return note if isinstance(note, str) and note.strip() else str(self.external.note(reply))

    def _deliver(self, sender: str, request: Any, response: Any, notes: list[str]) -> ChatMessage:
        summary = self.service.chat_summary(response)
        dumped = response.model_dump(mode="json")
        path = self.sessions.write_response(sender, dumped)
        steps = list(summary.next_steps)
        card_id = uuid.uuid4()
        exec_index = next((i for i, s in enumerate(steps) if s.action == "execute"), None)
        now = self.sessions.now()
        content: MetadataContent
        if exec_index is not None:
            step = steps[exec_index]
            content = cards.review_card(
                title=f"Review: {step.label}", rows=summary.rows, step=step, step_index=exec_index, card_id=card_id
            )
            ref = CardRef(card_id=str(card_id), kind="review", step=exec_index, created_at=now)
        else:
            content = cards.detail_card(title=summary.headline, rows=summary.rows, next_steps=steps, card_id=card_id)
            ref = CardRef(card_id=str(card_id), kind="detail", created_at=now)
        request_json = request.model_dump(mode="json")
        metadata = dumped.get("metadata") if isinstance(dumped.get("metadata"), dict) else {}

        def save(s: SessionState) -> None:
            s.last_request = request_json
            s.last_response_path = path
            s.last_summary = {
                "headline": summary.headline,
                "status": summary.status,
                "request_id": metadata.get("request_id"),
            }
            s.next_steps = steps
            s.card = ref
            s.steps_card_id = str(card_id)

        self.sessions.update(sender, save)
        return self._final(sender, render_summary(summary, notes=notes), content)

    # -- typed protocol (sibling consultations and handoffs) ---------------------------------------------
    def typed_request(self, payload_json: str) -> tuple[Any, bool]:
        """Parse a typed-protocol payload: a request JSON, or ``{"text": "..."}`` for natural language."""
        try:
            data = json.loads(payload_json)
        except (TypeError, json.JSONDecodeError):
            data = None
        if isinstance(data, dict) and set(data) == {"text"} and isinstance(data["text"], str):
            return self.service.request_from_text(data["text"]), True
        return self.service.parse_request(data if data is not None else payload_json), False

    async def typed_chat(
        self, payload_json: str, *, ctx: Any = None, sender: str | None = None
    ) -> tuple[str, str | None, str, str]:
        """Run a typed request and return (status, request_id, response JSON, chat Markdown).

        Used for ``response_format="chat"`` (handoffs): the Markdown is what the asking agent relays.
        Sibling consultations run too, except back to the agent that asked (no loops, no deadlock).
        """
        try:
            request, from_text = await asyncio.to_thread(self.typed_request, payload_json)
            if from_text:
                request = self.service.chat_defaults(request)
            exclude = self.peers.product_for_address(sender) if (self.peers is not None and sender) else None
            plans = [p for p in self._plans(request) if p.target != exclude]
            notes: list[str] = []
            if plans:
                request, notes = self._apply_consultations(request, await self.consult_all(ctx, plans))
            response = await asyncio.to_thread(self.service.run, request, chat=True)
            summary = self.service.chat_summary(response)
            dumped = response.model_dump(mode="json")
            metadata = dumped.get("metadata") if isinstance(dumped.get("metadata"), dict) else {}
            markdown = render_summary(summary, notes=notes, include_next_steps=False)
            return str(dumped.get("status", "complete")), metadata.get("request_id"), json.dumps(dumped), markdown
        except Exception as exc:
            if not isinstance(exc, RequestValidationError):
                _LOG.exception("typed chat request failed")
            return "error", None, error_body_json(exc), friendly_error(exc, self.title)

    # -- session helpers ---------------------------------------------------------------------------------
    def _turn(self, sender: str, role: str, text: str) -> None:
        now = self.sessions.now()
        self.sessions.update(sender, lambda s: s.add_turn("user" if role == "user" else "agent", text, now))

    def notice(self, sender: str, text: str) -> ChatMessage:
        """A final reply that is not recorded in the sender's conversation (admission notices)."""
        return ChatMessage(content=[TextContent(text=text), EndSessionContent()])

    def _final(self, sender: str, text: str, card: MetadataContent | None = None) -> ChatMessage:
        self._turn(sender, "agent", text)
        content: list[Any] = [TextContent(text=text)]
        if card is not None:
            content.append(card)
        content.append(EndSessionContent())
        return ChatMessage(content=content)


def _reset(state: SessionState) -> None:
    state.last_request = None
    state.last_response_path = None
    state.last_summary = None
    state.next_steps = []
    state.card = None
    state.steps_card_id = None
