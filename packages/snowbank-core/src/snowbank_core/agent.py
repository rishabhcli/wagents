"""Local uAgents runtime for Snowbank products.

Each product runs as a uAgent that speaks two protocols:

* ``AgentChatProtocol`` 0.3.0 (``uagents_core.contrib.protocols.chat``): free text or a JSON
  request in, Markdown report plus compact JSON out. This is the protocol ASI:One uses.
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
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from snowbank_core.compat import ensure_event_loop
from snowbank_core.config import Settings
from snowbank_core.errors import RequestValidationError, SnowbankError
from snowbank_core.logging import get_logger, log_event
from snowbank_core.schemas import ErrorBody
from snowbank_core.service import ProductService

_LOG = get_logger("agent")
CHAT_JSON_LIMIT = 48_000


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
    book = read_address_book(settings)
    book[name] = {"address": address, "endpoint": endpoint, "updated_at": datetime.now(UTC).isoformat()}
    path = address_book_path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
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
        EndSessionContent,
        TextContent,
        chat_protocol_spec,
    )

    loop = ensure_event_loop()
    settings = service.settings
    agent_name = name or service.product
    endpoint = f"http://{host}:{port}/submit"
    agent = Agent(
        name=agent_name,
        seed=load_or_create_seed(settings, agent_name),
        port=port,
        host=host,
        endpoint=[endpoint],
        mailbox=False,
        proxy=False,
        registration_policy=_local_only_policy(),
        resolve=_local_resolver(settings),
        network="testnet",
        loop=loop,
        enable_agent_inspector=False,
        publish_agent_details=False,
        report_events=False,
        mark_inactive_on_shutdown=False,
        description=service.description or service.product,
    )
    publish_local_address(settings, agent_name, agent.address, endpoint)

    # -- typed product protocol -------------------------------------------------------------
    proto = Protocol(name=f"Snowbank{service.product.capitalize()}", version=service.schema_version)

    @proto.on_message(SnowbankRequest, replies={SnowbankResponse})
    async def on_request(ctx: Context, sender: str, msg: Any) -> None:
        log_event(_LOG, 20, "typed request", product=service.product, sender=sender)
        try:
            response = await asyncio.to_thread(service.run, msg.payload_json)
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
        await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
        text = msg.text().strip()
        if not text:
            return  # session start/end markers carry no text
        try:
            request = await asyncio.to_thread(service.request_from_text, text)
            response = await asyncio.to_thread(service.run, request)
            report = await asyncio.to_thread(service.render_markdown, response)
            payload = response.model_dump_json()
            parts = [TextContent(text=report)]
            if len(payload) <= CHAT_JSON_LIMIT:
                parts.append(TextContent(text=f"\n\n```json\n{payload}\n```"))
            else:
                parts.append(
                    TextContent(
                        text=(
                            f"\n\nFull JSON is {len(payload):,} bytes; request it with the typed "
                            f"Snowbank{service.product.capitalize()} protocol or the local HTTP API."
                        )
                    )
                )
        except RequestValidationError as exc:
            lines = "\n".join(f"- `{i.field}`: {i.problem}" for i in exc.issues)
            parts = [TextContent(text=f"I could not run {service.product}: the request is invalid.\n{lines}")]
        except Exception as exc:
            _, payload = _error_payload(exc)
            parts = [TextContent(text=f"{service.product} failed: {payload}")]
        await ctx.send(sender, ChatMessage(content=[*parts, EndSessionContent()]))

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

    agent.include(proto, publish_manifest=False)
    agent.include(chat, publish_manifest=False)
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


def chat_with_agent(settings: Settings, *, target: str, text: str, port: int = 8009, timeout: float = 600) -> str:
    """Send one ChatMessage over AgentChatProtocol and return the reply text.

    The short-lived client agent runs in a daemon thread with its own event loop (uAgents'
    shutdown cancels every task on its loop, so it must not share the caller's loop). It is
    registered only in the local address book.
    """
    import queue
    import threading

    from uagents import Agent, Context, Protocol
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        TextContent,
        chat_protocol_spec,
    )

    book = read_address_book(settings)
    entry = book.get(target) or next((e for e in book.values() if e.get("address") == target), None)
    if entry is None:
        raise SnowbankError(f"unknown local agent '{target}'; start it first")
    replies: queue.Queue[str] = queue.Queue()
    errors: queue.Queue[BaseException] = queue.Queue()

    def runner() -> None:
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            endpoint = f"http://127.0.0.1:{port}/submit"
            client = Agent(
                name="snowbank-chat-client",
                log_level="WARNING",  # the CLI prints only the reply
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

            @client.on_event("startup")
            async def start(ctx: Context) -> None:
                await ctx.send(entry["address"], ChatMessage(content=[TextContent(text=text)]))

            @proto.on_message(ChatAcknowledgement)
            async def ack(ctx: Context, sender: str, msg: Any) -> None:
                return None

            @proto.on_message(ChatMessage)
            async def reply(ctx: Context, sender: str, msg: Any) -> None:
                await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
                replies.put(msg.text())

            client.include(proto, publish_manifest=False)
            client.run()
        except BaseException as exc:  # surfaced to the caller below
            errors.put(exc)

    threading.Thread(target=runner, name="snowbank-chat-client", daemon=True).start()
    try:
        return replies.get(timeout=timeout)
    except queue.Empty:
        if not errors.empty():
            raise SnowbankError(f"chat client failed: {errors.get()!r}") from None
        raise SnowbankError(f"no chat reply from '{target}' within {timeout:.0f}s") from None
