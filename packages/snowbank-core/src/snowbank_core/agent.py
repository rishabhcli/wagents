"""Local uAgents runtime for Snowbank products.

Each product runs as a uAgent that speaks two protocols:

* ``AgentChatProtocol`` 0.3.0 (``uagents_core.contrib.protocols.chat``): a conversation run by
  :class:`snowbank_core.chat.controller.ChatController` (progress messages, chat-shaped summaries,
  interactive cards, follow-ups, sibling consultations, watches). This is the protocol ASI:One uses.
* ``Snowbank<Product>`` (typed): ``SnowbankRequest`` in, ``SnowbankResponse`` out, carrying the
  product's versioned JSON request/response. Supports synchronous calls.

Everything stays local: registration is a no-op policy (no Almanac contract or API calls),
mailbox/proxy are off, telemetry is disabled, and address resolution uses a local address book
file (``<home>/agents/address_book.json``) instead of the Almanac. Publishing to Agentverse is a
separate, deliberate step that this module does not perform.

Agent seeds are private keys. They come from ``<PRODUCT>_AGENT_SEED`` or a generated file under
``<home>/agents/`` (mode 0600) and are never logged or printed.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from filelock import FileLock

from snowbank_core.compat import ensure_event_loop
from snowbank_core.config import Settings
from snowbank_core.errors import RequestValidationError, SnowbankError
from snowbank_core.logging import get_logger, log_event
from snowbank_core.schemas import ErrorBody
from snowbank_core.service import ProductService

_LOG = get_logger("agent")

# Agentverse requires a numeric protocol version. The JSON payload retains its own
# product schema identifier (e.g. marketgrid.v1) inside the typed envelope.
TYPED_PROTOCOL_VERSION = "1.0.0"


# --------------------------------------------------------------------------------------------
# seeds and local address book
# --------------------------------------------------------------------------------------------
def load_or_create_seed(settings: Settings, name: str) -> str:
    env_name = f"{name.upper().replace('-', '_')}_AGENT_SEED"
    secret = settings.secret(env_name)
    if secret is not None:
        return secret.get_secret_value()
    path = settings.agents_dir / f"{name}.seed"
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    path.parent.mkdir(parents=True, exist_ok=True)
    seed = secrets.token_hex(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(seed)
    return seed


def address_book_path(settings: Settings) -> Path:
    return settings.agents_dir / "address_book.json"


def read_address_book(settings: Settings) -> dict[str, dict[str, Any]]:
    path = address_book_path(settings)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def publish_local_address(settings: Settings, name: str, address: str, endpoint: str) -> None:
    """Record name -> (address, endpoint) in the local address book (no network)."""
    path = address_book_path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    # systemd can start all three agents concurrently. Serialize the whole update so
    # one agent cannot overwrite a sibling's freshly published entry.
    with FileLock(str(path.with_suffix(".lock")), timeout=10):
        book = read_address_book(settings)
        book[name] = {"address": address, "endpoint": endpoint, "updated_at": datetime.now(UTC).isoformat()}
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(book, indent=1), encoding="utf-8")
        tmp.replace(path)


def _local_resolver(settings: Settings) -> Any:
    from uagents.resolver import Resolver

    class LocalAddressBookResolver(Resolver):  # type: ignore[misc]
        """Resolves agent addresses from the local address book only (never the Almanac)."""

        async def resolve(self, destination: str) -> tuple[str | None, list[str]]:
            for entry in read_address_book(settings).values():
                if entry.get("address") == destination:
                    return destination, [entry["endpoint"]]
            return None, []

    return LocalAddressBookResolver()


def _local_only_policy() -> Any:
    from uagents_core.registration import AgentRegistrationPolicy

    class LocalOnlyRegistrationPolicy(AgentRegistrationPolicy):  # type: ignore[misc]
        """Registration is intentionally disabled: agents run locally and are not published."""

        async def register(self, *args: Any, **kwargs: Any) -> None:
            log_event(_LOG, 20, "registration skipped (local-only policy)")

    return LocalOnlyRegistrationPolicy()


# --------------------------------------------------------------------------------------------
# message models (uAgents uses pydantic v1 models for the wire format)
# --------------------------------------------------------------------------------------------
def _models() -> tuple[Any, Any, Any]:
    from uagents import Model

    class SnowbankRequest(Model):  # type: ignore[misc]
        schema_version: str
        payload_json: str
        response_format: str = "json"  # json | json+markdown

    class SnowbankResponse(Model):  # type: ignore[misc]
        status: str
        request_id: str | None = None
        payload_json: str
        report_markdown: str | None = None

    class HealthResponse(Model):  # type: ignore[misc]
        status: str
        product: str
        version: str
        schema_version: str
        address: str
        data_mode: str
        inference_mode: str
        bedrock_model_id: str | None = None

    return SnowbankRequest, SnowbankResponse, HealthResponse


SnowbankRequest, SnowbankResponse, HealthResponse = _models()


def _error_payload(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, RequestValidationError):
        body = ErrorBody(code=exc.code, message=exc.message, issues=exc.issues)
    elif isinstance(exc, SnowbankError):
        body = ErrorBody(code=exc.code, message=exc.message)
    else:
        body = ErrorBody(code="internal_error", message=f"{type(exc).__name__}: {exc}")
    return "error", body.model_dump_json()


def outside_client(service: ProductService[Any, Any], settings: Settings) -> Any:
    """The outside chat agent ``service`` asks after chat runs (``service.external_agent``), or None.

    PositionForge asks RiskGuard and ThesisLab asks Hunch Backtest. Each is on by default only in
    mailbox mode and disabled by setting its address to ``off``.
    """
    from snowbank_core.chat import external as ext

    if type(service).external_check_prompt is ProductService.external_check_prompt:
        return None
    if service.external_agent == "riskguard" and settings.riskguard_address:
        return ext.ExternalChatClient(settings.riskguard_address, timeout_s=settings.riskguard_timeout_s)
    if service.external_agent == "hunch" and settings.hunch_address:
        return ext.ExternalChatClient(
            settings.hunch_address,
            name=ext.HUNCH_NAME,
            credit=ext.HUNCH_CREDIT,
            purpose=ext.HUNCH_PURPOSE,
            timeout_s=settings.hunch_timeout_s,
        )
    return None


def build_agent(
    service: ProductService[Any, Any],
    *,
    port: int,
    host: str = "127.0.0.1",
    name: str | None = None,
) -> Any:
    """Create (but do not run) the product's local uAgent."""
    from uagents import Agent, Context, Protocol
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        chat_protocol_spec,
    )

    loop = ensure_event_loop()
    settings = service.settings
    agent_name = name or service.product
    endpoint = f"http://{host}:{port}/submit"
    from snowbank_core.publish import agent_options  # local | mailbox (SNOWBANK_AGENT_MODE)

    agent = Agent(loop=loop, **agent_options(settings, service, name=agent_name, host=host, port=port))
    publish_local_address(settings, agent_name, agent.address, endpoint)

    # -- shared chat controller (conversation state, cards, consultations, watches) ----------
    from uagents.storage import KeyValueStore

    from snowbank_core.chat.controller import ChatController
    from snowbank_core.chat.peers import PeerClient
    from snowbank_core.chat.session import KVSessionStore

    # A KeyValueStore like ctx.storage, but kept under <home>/chat instead of the process cwd.
    chat_store_dir = settings.chat_dir / service.product
    chat_store_dir.mkdir(parents=True, exist_ok=True)
    controller = ChatController(
        service,
        KVSessionStore(KeyValueStore(f"{agent_name}-sessions", cwd=str(chat_store_dir))),
        peers=PeerClient(settings, service.product),
    )

    # -- per-sender admission (shared by the chat and typed protocols) ------------------------
    from snowbank_core.chat.limits import SenderLimiter, limit_notice

    def _is_sibling(sender: str) -> bool:
        return controller.peers is not None and controller.peers.product_for_address(sender) is not None

    limiter = SenderLimiter(settings.sender_limits, blocked=settings.blocked_senders, exempt=_is_sibling)

    # -- outside advisory check (RiskGuard or Hunch Backtest), only for products that ask one ---------
    controller.external = outside_client(service, settings)

    def _log_rejection(sender: str, kind: str, admission: Any) -> None:
        log_event(
            _LOG,
            30,
            "sender limited",
            product=service.product,
            sender=sender,
            protocol=kind,
            reason=admission.reason,
            retry_after_s=admission.retry_after_s,
            notified=admission.notify,
        )

    # -- typed product protocol -------------------------------------------------------------
    proto = Protocol(name=f"Snowbank{service.product.capitalize()}", version=TYPED_PROTOCOL_VERSION)

    @proto.on_message(SnowbankRequest, replies={SnowbankResponse})
    async def on_request(ctx: Context, sender: str, msg: Any) -> None:
        admission = limiter.admit(sender)
        if not admission.allowed:
            _log_rejection(sender, "typed", admission)
            if admission.notify:
                body = ErrorBody(code="rate_limited", message=limit_notice(controller.title, admission.retry_after_s))
                await ctx.send(sender, SnowbankResponse(status="error", payload_json=body.model_dump_json()))
            return
        log_event(_LOG, 20, "typed request", product=service.product, sender=sender, format=msg.response_format)
        if msg.response_format == "chat":
            # Handoffs: chat-shaped Markdown (from chat_summary) for the asking agent to relay.
            status, request_id, payload, markdown = await controller.typed_chat(
                msg.payload_json, ctx=ctx, sender=sender
            )
            await ctx.send(
                sender,
                SnowbankResponse(status=status, request_id=request_id, payload_json=payload, report_markdown=markdown),
            )
            return
        try:
            # A request JSON, or {"text": "..."} for the product's natural-language entry.
            request, _ = await asyncio.to_thread(controller.typed_request, msg.payload_json)
            # Siblings consume structured facts only. Keep full narratives for external typed clients.
            sibling = controller.peers is not None and controller.peers.product_for_address(sender) is not None
            response = await asyncio.to_thread(service.run, request, chat=sibling and msg.response_format == "json")
            dumped = response.model_dump(mode="json")
            report = (
                await asyncio.to_thread(service.render_markdown, response)
                if msg.response_format == "json+markdown"
                else None
            )
            reply = SnowbankResponse(
                status=str(dumped.get("status", "complete")),
                request_id=dumped.get("metadata", {}).get("request_id"),
                payload_json=json.dumps(dumped),
                report_markdown=report,
            )
        except Exception as exc:
            status, payload = _error_payload(exc)
            reply = SnowbankResponse(status=status, payload_json=payload)
        await ctx.send(sender, reply)

    # -- chat protocol ------------------------------------------------------------------------
    chat = Protocol(spec=chat_protocol_spec)

    @chat.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: Any) -> None:
        external = controller.external
        if external is not None and external.handles(sender):
            # The outside check agent's answers are not a user conversation and are never rate limited.
            await external.on_message(ctx, sender, msg)
            return
        admission = limiter.admit(sender)
        if not admission.allowed:
            # One short notice per rejection streak, then silence: never answer a looping sender.
            _log_rejection(sender, "chat", admission)
            if admission.notify:
                await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
                await ctx.send(
                    sender, controller.notice(sender, limit_notice(controller.title, admission.retry_after_s))
                )
            return
        await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
        async for out in controller.handle(sender, msg, ctx=ctx):
            await ctx.send(sender, out)

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: Any) -> None:
        return None

    @agent.on_rest_get("/health", HealthResponse)
    async def health(ctx: Context) -> Any:
        h = service.health()
        return HealthResponse(
            status=h["status"],
            product=h["product"],
            version=h["version"],
            schema_version=h["schema_version"],
            address=agent.address,
            data_mode=h["data_mode"],
            inference_mode=h["inference_mode"],
            bedrock_model_id=h.get("bedrock_model_id"),
        )

    @agent.on_interval(period=60)
    async def check_watches(ctx: Context) -> None:
        try:
            alerts = await controller.watches.check_due()
        except Exception:  # a broken re-check must never stop the agent
            _LOG.exception("watch check failed")
            return
        for target, message in alerts:
            await ctx.send(target, message)

    agent.include(proto, publish_manifest=settings.published)
    agent.include(chat, publish_manifest=settings.published)

    # -- Agent Payment Protocol (seller), testnet FET only, opt-in via SNOWBANK_PAYMENTS=testnet --------
    if settings.payments == "testnet":
        from snowbank_core.payments import PaymentGate, build_payment_protocol

        gate = PaymentGate(settings, agent_name=agent_name, recipient=str(agent.wallet.address()))
        controller.payments = gate
        agent.include(build_payment_protocol(gate, controller.on_paid), publish_manifest=settings.published)
    return agent


# --------------------------------------------------------------------------------------------
# clients
# --------------------------------------------------------------------------------------------
async def call_agent(
    settings: Settings,
    *,
    target: str,
    payload_json: str,
    schema_version: str,
    with_markdown: bool = False,
    timeout: int = 600,
) -> dict[str, Any]:
    """Send a typed request to a local agent (by name or address) and wait for the response."""
    from uagents.communication import send_sync_message
    from uagents.resolver import RulesBasedResolver

    book = read_address_book(settings)
    entry = book.get(target) or next((e for e in book.values() if e.get("address") == target), None)
    if entry is None:
        raise SnowbankError(
            f"unknown local agent '{target}'; start it first (address book: {address_book_path(settings)})"
        )
    resolver = RulesBasedResolver({entry["address"]: entry["endpoint"]})
    msg = SnowbankRequest(
        schema_version=schema_version,
        payload_json=payload_json,
        response_format="json+markdown" if with_markdown else "json",
    )
    reply = await send_sync_message(
        entry["address"], msg, response_type=SnowbankResponse, resolver=resolver, timeout=timeout
    )
    if not isinstance(reply, SnowbankResponse):
        raise SnowbankError(f"agent did not return a SnowbankResponse: {reply!r}"[:500])
    return {
        "status": reply.status,
        "request_id": reply.request_id,
        "payload": json.loads(reply.payload_json),
        "report_markdown": reply.report_markdown,
    }


def render_chat_message(msg: Any) -> str:
    """Readable text for one ChatMessage: its text, plus any card as a title, rows and numbered buttons."""
    from uagents_core.contrib.protocols.chat import MetadataContent, TextContent

    from snowbank_core.chat.cards import describe_card

    parts: list[str] = []
    for block in msg.content:
        if isinstance(block, TextContent) and block.text.strip():
            parts.append(block.text)
        elif isinstance(block, MetadataContent):
            described = describe_card(block)
            if described:
                parts.append(described)
    return "\n".join(parts)


def chat_with_agent(
    settings: Settings,
    *,
    target: str,
    text: str,
    port: int = 8009,
    timeout: float = 600,
    select: Sequence[int] = (),
    on_message: Callable[[str], None] | None = None,
) -> str:
    """Send one ChatMessage over AgentChatProtocol and collect every reply until one ends the session.

    Progress messages arrive first, then the final reply (``EndSessionContent``). Each reply is passed
    to ``on_message`` as it arrives (rendered with :func:`render_chat_message`) and all of them are
    returned joined. ``select`` lists 1-based button numbers to press in turn: after each final reply,
    the next number's button on the latest card is sent back as a card response and the client keeps
    listening.

    The short-lived client agent runs in a daemon thread with its own event loop (uAgents'
    shutdown cancels every task on its loop, so it must not share the caller's loop). It is
    registered only in the local address book.
    """
    import queue
    import threading
    import time

    from uagents import Agent, Context, Protocol
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        EndSessionContent,
        MetadataContent,
        TextContent,
        chat_protocol_spec,
    )
    from uagents_core.contrib.protocols.chat.cards import create_card_response_content, extract_card

    from snowbank_core.chat.cards import card_ctas

    book = read_address_book(settings)
    entry = book.get(target) or next((e for e in book.values() if e.get("address") == target), None)
    if entry is None:
        raise SnowbankError(f"unknown local agent '{target}'; start it first")
    events: queue.Queue[tuple[str, str]] = queue.Queue()
    errors: queue.Queue[BaseException] = queue.Queue()
    pending = list(select)

    def runner() -> None:
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            endpoint = f"http://127.0.0.1:{port}/submit"
            client = Agent(
                name="snowbank-chat-client",
                log_level="WARNING",  # the CLI prints only the replies
                seed=secrets.token_hex(32),  # ephemeral identity, never stored
                port=port,
                endpoint=[endpoint],
                registration_policy=_local_only_policy(),
                resolve=_local_resolver(settings),
                network="testnet",
                loop=loop,
                enable_agent_inspector=False,
                publish_agent_details=False,
                report_events=False,
                mark_inactive_on_shutdown=False,
            )
            publish_local_address(settings, "snowbank-chat-client", client.address, endpoint)
            proto = Protocol(spec=chat_protocol_spec)
            last_card: list[Any] = []

            @client.on_event("startup")
            async def start(ctx: Context) -> None:
                await ctx.send(entry["address"], ChatMessage(content=[TextContent(text=text)]))

            @proto.on_message(ChatAcknowledgement)
            async def ack(ctx: Context, sender: str, msg: Any) -> None:
                return None

            @proto.on_message(ChatMessage)
            async def reply(ctx: Context, sender: str, msg: Any) -> None:
                await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
                for block in msg.content:
                    if isinstance(block, MetadataContent) and extract_card(block) is not None:
                        last_card[:] = [block]
                events.put(("msg", render_chat_message(msg)))
                if not any(isinstance(c, EndSessionContent) for c in msg.content):
                    return  # a progress message; the final reply is still coming
                if pending:
                    number = pending.pop(0)
                    ctas = card_ctas(last_card[0]) if last_card else []
                    if 1 <= number <= len(ctas):
                        label, selection = ctas[number - 1]
                        card = extract_card(last_card[0])
                        events.put(("msg", f"> pressed {number}) {label}"))
                        await ctx.send(
                            sender,
                            ChatMessage(
                                content=[
                                    create_card_response_content(
                                        card_id=card.card_id if card else None, selection=selection
                                    )
                                ]
                            ),
                        )
                        return
                    events.put(("msg", f"> there is no button {number} to press"))
                events.put(("done", ""))

            client.include(proto, publish_manifest=False)
            client.run()
        except BaseException as exc:  # surfaced to the caller below
            errors.put(exc)

    threading.Thread(target=runner, name="snowbank-chat-client", daemon=True).start()
    collected: list[str] = []
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise SnowbankError(f"no final chat reply from '{target}' within {timeout:.0f}s")
        try:
            kind, value = events.get(timeout=min(remaining, 0.5))
        except queue.Empty:
            if not errors.empty():
                raise SnowbankError(f"chat client failed: {errors.get()!r}") from None
            continue
        if kind == "done":
            return "\n\n".join(collected)
        collected.append(value)
        if on_message is not None:
            on_message(value)
