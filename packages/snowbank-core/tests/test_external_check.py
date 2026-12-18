"""The outside advisory check (RiskGuard): client, chat-layer step, agent routing and settings. No network."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, ClassVar

import pytest
from pydantic import BaseModel
from snowbank_core.chat.controller import ChatController
from snowbank_core.chat.external import (
    RISKGUARD_ADDRESS,
    RISKGUARD_CREDIT,
    ExternalChatClient,
    ExternalReply,
    quote,
)
from snowbank_core.chat.session import MemorySessionStore
from snowbank_core.config import load_settings
from snowbank_core.errors import ConfigError
from snowbank_core.runtime import RunContext
from snowbank_core.service import ProductService
from snowbank_core.testing import make_settings
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, EndSessionContent, TextContent

pytestmark = pytest.mark.unit

USER = "agent1quser0000000000000000000000000000000000000000000000000000000000"
VERDICT = "REJECTED: 12x exceeds the 5x ceiling.\n\nAdd a stop loss before entry."


class Ctx:
    """Records sends. With ``riskguard`` set, a message to RiskGuard schedules its reply."""

    def __init__(
        self, riskguard: ExternalChatClient | None = None, *, reply: str | None = VERDICT, session: str = "s1"
    ):
        self.sent: list[tuple[str, Any]] = []
        self.riskguard = riskguard
        self.reply = reply
        self.session = session

    async def send(self, to: str, msg: Any) -> None:
        self.sent.append((to, msg))
        if self.riskguard is not None and to == RISKGUARD_ADDRESS and self.reply is not None:
            client = self.riskguard
            text = self.reply
            back = Ctx(session=self.session)

            async def answer() -> None:
                await asyncio.sleep(0)
                await client.on_message(back, RISKGUARD_ADDRESS, ChatMessage(content=[TextContent(text=text)]))
                self.sent.extend(back.sent)

            asyncio.get_running_loop().create_task(answer())


def run(coro: Any) -> Any:
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# --------------------------------------------------------------------------------------------
# client
# --------------------------------------------------------------------------------------------
def test_ask_sends_one_prompt_and_resolves_with_the_reply() -> None:
    client = ExternalChatClient(RISKGUARD_ADDRESS, timeout_s=2)
    ctx = Ctx(client)
    reply = run(client.ask(ctx, "Audit this trade: Long SOL 12x leverage on RiverBit at $185 with no stop loss."))
    assert reply.ok and reply.status == "answered" and reply.text == VERDICT
    prompts = [m for to, m in ctx.sent if to == RISKGUARD_ADDRESS and isinstance(m, ChatMessage)]
    assert len(prompts) == 1 and prompts[0].text().startswith("Audit this trade")
    acks = [m for to, m in ctx.sent if isinstance(m, ChatAcknowledgement)]
    assert len(acks) == 1  # the reply was acknowledged
    assert client.pending == 0


def test_ask_times_out_with_a_note_and_clears_the_wait() -> None:
    client = ExternalChatClient(RISKGUARD_ADDRESS, timeout_s=0.05)
    reply = run(client.ask(Ctx(client, reply=None), "Audit this trade"))
    assert not reply.ok and reply.status == "timeout"
    assert client.note(reply) == "RiskGuard did not answer within 0.05 s; carried on without its check."
    assert client.pending == 0


def test_unsolicited_messages_get_no_reply_at_all() -> None:
    client = ExternalChatClient(RISKGUARD_ADDRESS)
    ctx = Ctx()
    run(client.on_message(ctx, RISKGUARD_ADDRESS, ChatMessage(content=[TextContent(text="Hello! I am RiskGuard.")])))
    assert ctx.sent == []  # not even an acknowledgement, so two agents cannot loop


def test_replies_match_the_session_they_answer() -> None:
    client = ExternalChatClient(RISKGUARD_ADDRESS, timeout_s=2)

    async def scenario() -> tuple[ExternalReply, ExternalReply]:
        first = asyncio.create_task(client.ask(Ctx(session="a"), "first"))
        second = asyncio.create_task(client.ask(Ctx(session="b"), "second"))
        await asyncio.sleep(0.01)
        # the answer to the second question arrives first
        await client.on_message(Ctx(session="b"), RISKGUARD_ADDRESS, ChatMessage(content=[TextContent(text="B ok")]))
        marker = ChatMessage(content=[EndSessionContent()])
        await client.on_message(Ctx(session="a"), RISKGUARD_ADDRESS, marker)  # no text: ignored
        await client.on_message(Ctx(session="a"), RISKGUARD_ADDRESS, ChatMessage(content=[TextContent(text="A ok")]))
        return await first, await second

    a, b = run(scenario())
    assert (a.text, b.text) == ("A ok", "B ok")


def test_ask_without_a_transport_is_unavailable() -> None:
    client = ExternalChatClient(RISKGUARD_ADDRESS)
    reply = run(client.ask(None, "Audit"))
    assert reply.status == "unavailable"
    assert "couldn't be reached (unavailable)" in client.note(reply)


def test_quote_and_note_credit_the_creator() -> None:
    assert quote("a\n\n b   c") == "a b c"
    assert quote("x" * 900).endswith("…") and len(quote("x" * 900)) == 700
    note = ExternalChatClient(RISKGUARD_ADDRESS).note(ExternalReply(True, "answered", text=VERDICT))
    assert note.startswith(f"Independent check by {RISKGUARD_CREDIT}: “REJECTED: 12x exceeds the 5x ceiling.")
    assert "advisory; the plan is unchanged" in note


# --------------------------------------------------------------------------------------------
# chat layer
# --------------------------------------------------------------------------------------------
class _Req(BaseModel):
    schema_version: str = "toy.v1"
    value: int


class _Resp(BaseModel):
    status: str = "complete"
    value: int


class CheckedService(ProductService[_Req, _Resp]):
    product: ClassVar[str] = "positionforge"
    version: ClassVar[str] = "0.0.1"
    schema_version: ClassVar[str] = "toy.v1"
    request_model = _Req
    response_model = _Resp
    package_root: ClassVar[Path] = Path(__file__).parent
    external_agent: ClassVar[str | None] = "riskguard"

    def execute(self, request: _Req, ctx: RunContext) -> _Resp:
        return _Resp(value=request.value)

    def render_markdown(self, response: _Resp) -> str:
        return f"# Toy\n\nvalue {response.value}"

    def external_check_prompt(self, request: _Req, response: _Resp) -> str | None:
        return f"Audit this trade: value {response.value}" if response.value > 0 else None


def _chat(controller: ChatController, ctx: Ctx, text: str) -> list[ChatMessage]:
    async def collect() -> list[ChatMessage]:
        return [m async for m in controller.handle(USER, ChatMessage(content=[TextContent(text=text)]), ctx)]

    return run(collect())


def test_plan_reply_quotes_the_independent_check(tmp_path: Path) -> None:
    controller = ChatController(CheckedService(make_settings(tmp_path), audit=False), MemorySessionStore())
    client = ExternalChatClient(RISKGUARD_ADDRESS, timeout_s=2)
    controller.external = client
    ctx = Ctx(client)
    out = _chat(controller, ctx, json.dumps({"value": 3}))
    texts = [m.text() for m in out]
    assert any(t.startswith("Asking **RiskGuard (by clai74, acquired on Crewbase)**") for t in texts)
    final = texts[-1]
    assert f"Independent check by {RISKGUARD_CREDIT}: “REJECTED: 12x exceeds the 5x ceiling." in final
    assert "Asked the other agents" in final
    assert [m.text() for to, m in ctx.sent if to == RISKGUARD_ADDRESS and isinstance(m, ChatMessage)] == [
        "Audit this trade: value 3"
    ]


def test_plan_reply_notes_a_timeout_and_still_delivers(tmp_path: Path) -> None:
    controller = ChatController(CheckedService(make_settings(tmp_path), audit=False), MemorySessionStore())
    client = ExternalChatClient(RISKGUARD_ADDRESS, timeout_s=0.05)
    controller.external = client
    final = _chat(controller, Ctx(client, reply=None), json.dumps({"value": 3}))[-1].text()
    assert "RiskGuard did not answer within 0.05 s; carried on without its check." in final
    assert "value 3" in final  # the run's own reply is still delivered


def test_no_prompt_means_no_outside_call(tmp_path: Path) -> None:
    controller = ChatController(CheckedService(make_settings(tmp_path), audit=False), MemorySessionStore())
    client = ExternalChatClient(RISKGUARD_ADDRESS, timeout_s=0.05)
    controller.external = client
    ctx = Ctx(client)
    _chat(controller, ctx, json.dumps({"value": 0}))
    assert not [to for to, _ in ctx.sent if to == RISKGUARD_ADDRESS]


# --------------------------------------------------------------------------------------------
# agent wiring
# --------------------------------------------------------------------------------------------
def _chat_handler(agent: Any) -> Any:
    from uagents import Model

    digest = Model.build_schema_digest(ChatMessage)
    return next(
        p.signed_message_handlers[digest] for p in agent.protocols.values() if digest in p.signed_message_handlers
    )


def _stub_network(monkeypatch: pytest.MonkeyPatch) -> None:
    import uagents.agent as uagent_module

    async def record_manifest(self: Any, manifest: dict[str, Any]) -> None:
        return None

    monkeypatch.setattr(uagent_module, "get_almanac_contract", lambda network: None)
    monkeypatch.setattr(uagent_module.Agent, "publish_manifest", record_manifest)


class AgentCtx:
    def __init__(self, agent: Any) -> None:
        self.agent = agent
        self.session = "s1"
        self.sent: list[tuple[str, Any]] = []

    async def send(self, to: str, msg: Any) -> None:
        self.sent.append((to, msg))


def test_agent_routes_riskguard_messages_away_from_the_conversation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from snowbank_core.agent import build_agent

    _stub_network(monkeypatch)
    settings = make_settings(tmp_path, riskguard_address=RISKGUARD_ADDRESS, sender_limits=((1, 60),))
    agent = build_agent(CheckedService(settings, audit=False), port=8190)
    handler = _chat_handler(agent)
    for _ in range(3):  # unsolicited: no reply, and never counted against the sender limit
        ctx = AgentCtx(agent)
        agent._loop.run_until_complete(handler(ctx, RISKGUARD_ADDRESS, ChatMessage(content=[TextContent(text="help")])))
        assert ctx.sent == []
    ctx = AgentCtx(agent)
    agent._loop.run_until_complete(handler(ctx, USER, ChatMessage(content=[TextContent(text="help")])))
    assert len(ctx.sent) >= 2  # a user still gets the normal answer


def test_outside_check_is_off_in_local_mode_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from snowbank_core.agent import build_agent

    _stub_network(monkeypatch)
    agent = build_agent(CheckedService(make_settings(tmp_path), audit=False), port=8191)
    ctx = AgentCtx(agent)
    agent._loop.run_until_complete(
        _chat_handler(agent)(ctx, RISKGUARD_ADDRESS, ChatMessage(content=[TextContent(text="help")]))
    )
    assert len(ctx.sent) >= 2  # without the check, RiskGuard is just another chat sender


# --------------------------------------------------------------------------------------------
# settings
# --------------------------------------------------------------------------------------------
@pytest.fixture
def clean_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    monkeypatch.setenv("SNOWBANK_HOME", str(tmp_path))
    for name in (
        "SNOWBANK_AGENT_MODE",
        "SNOWBANK_RISKGUARD_ADDRESS",
        "SNOWBANK_RISKGUARD_TIMEOUT_S",
        "SNOWBANK_HUNCH_ADDRESS",
        "SNOWBANK_HUNCH_TIMEOUT_S",
        "SNOWBANK_ENV_FILE",
    ):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_riskguard_defaults_follow_the_agent_mode(clean_env: pytest.MonkeyPatch) -> None:
    assert load_settings().riskguard_address is None
    clean_env.setenv("SNOWBANK_AGENT_MODE", "mailbox")
    settings = load_settings()
    assert settings.riskguard_address == RISKGUARD_ADDRESS and settings.riskguard_timeout_s == 25.0


@pytest.mark.parametrize("value", ["", "off", "OFF", "none"])
def test_riskguard_can_be_switched_off(clean_env: pytest.MonkeyPatch, value: str) -> None:
    clean_env.setenv("SNOWBANK_AGENT_MODE", "mailbox")
    clean_env.setenv("SNOWBANK_RISKGUARD_ADDRESS", value)
    assert load_settings().riskguard_address is None


def test_riskguard_address_and_timeout_overrides(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("SNOWBANK_RISKGUARD_ADDRESS", "agent1qother")
    clean_env.setenv("SNOWBANK_RISKGUARD_TIMEOUT_S", "12")
    settings = load_settings()
    assert settings.riskguard_address == "agent1qother" and settings.riskguard_timeout_s == 12.0
    clean_env.setenv("SNOWBANK_RISKGUARD_ADDRESS", "not-an-address")
    with pytest.raises(ConfigError):
        load_settings()


def test_summarize_quotes_only_riskguards_deterministic_verdict() -> None:
    from snowbank_core.chat.external import summarize

    report = (
        "**RiskGuard Audit Report**\n\n**Deterministic Pre-Trade Firewall:** `REJECT`\n"
        "- Leverage 12x exceeds hard 10x kill-switch (liquidation buffer <10%).\n\n---\n\n"
        "**Mode:** TRADE RISK MODE\n- ~8.3% triggers liquidation\n" + "prose " * 500
    )
    assert summarize(report) == "REJECT: Leverage 12x exceeds hard 10x kill-switch (liquidation buffer <10%)."
    ok = "**Deterministic Pre-Trade Firewall:** `APPROVE`\n- Leverage 2x is within 5x policy.\n---\nmore"
    assert summarize(ok) == "APPROVE: Leverage 2x is within 5x policy."
    assert summarize("plain answer   with  spaces") == "plain answer with spaces"


# --------------------------------------------------------------------------------------------
# several outside agents: each product names its own (RiskGuard, Hunch Backtest)
# --------------------------------------------------------------------------------------------
def test_hunch_defaults_follow_the_agent_mode_and_can_be_switched_off(clean_env: pytest.MonkeyPatch) -> None:
    from snowbank_core.chat.external import HUNCH_ADDRESS

    assert load_settings().hunch_address is None
    clean_env.setenv("SNOWBANK_AGENT_MODE", "mailbox")
    settings = load_settings()
    assert settings.hunch_address == HUNCH_ADDRESS and settings.hunch_timeout_s == 25.0
    clean_env.setenv("SNOWBANK_HUNCH_ADDRESS", "off")
    clean_env.setenv("SNOWBANK_HUNCH_TIMEOUT_S", "15")
    settings = load_settings()
    assert settings.hunch_address is None and settings.hunch_timeout_s == 15.0
    assert settings.riskguard_address == RISKGUARD_ADDRESS  # switching one off leaves the other alone
    clean_env.setenv("SNOWBANK_HUNCH_ADDRESS", "nope")
    with pytest.raises(ConfigError):
        load_settings()


class ReplayService(CheckedService):
    product: ClassVar[str] = "thesislab"
    external_agent: ClassVar[str | None] = "hunch"

    def external_check_note(
        self, request: _Req, response: _Resp, status: str, text: str | None, timeout_s: float
    ) -> str | None:
        return f"replay note: {status}: {text}" if status == "answered" else None


def test_outside_client_follows_each_products_external_agent(tmp_path: Path) -> None:
    from snowbank_core.agent import outside_client
    from snowbank_core.chat.external import HUNCH_ADDRESS, HUNCH_CREDIT, HUNCH_PURPOSE

    settings = make_settings(tmp_path, riskguard_address=RISKGUARD_ADDRESS, hunch_address=HUNCH_ADDRESS)
    riskguard = outside_client(CheckedService(settings, audit=False), settings)
    assert riskguard is not None and riskguard.address == RISKGUARD_ADDRESS and riskguard.credit == RISKGUARD_CREDIT
    hunch = outside_client(ReplayService(settings, audit=False), settings)
    assert hunch is not None and hunch.address == HUNCH_ADDRESS
    assert (hunch.credit, hunch.purpose, hunch.name) == (HUNCH_CREDIT, HUNCH_PURPOSE, "Hunch Backtest")
    off = make_settings(tmp_path, riskguard_address=RISKGUARD_ADDRESS, hunch_address=None)
    assert outside_client(ReplayService(off, audit=False), off) is None


def test_product_note_and_purpose_replace_the_generic_ones(tmp_path: Path) -> None:
    from snowbank_core.chat.external import HUNCH_ADDRESS, HUNCH_CREDIT, HUNCH_PURPOSE

    controller = ChatController(ReplayService(make_settings(tmp_path), audit=False), MemorySessionStore())
    client = ExternalChatClient(
        HUNCH_ADDRESS, name="Hunch Backtest", credit=HUNCH_CREDIT, purpose=HUNCH_PURPOSE, timeout_s=2
    )
    controller.external = client

    class HunchCtx(Ctx):
        async def send(self, to: str, msg: Any) -> None:
            self.sent.append((to, msg))
            if to == HUNCH_ADDRESS and isinstance(msg, ChatMessage):
                back = Ctx(session=self.session)

                async def answer() -> None:
                    await asyncio.sleep(0)
                    await client.on_message(back, HUNCH_ADDRESS, ChatMessage(content=[TextContent(text="RULE ok")]))

                asyncio.get_running_loop().create_task(answer())

    out = _chat(controller, HunchCtx(), json.dumps({"value": 3}))
    texts = [m.text() for m in out]
    assert any(f"Asking **{HUNCH_CREDIT}** for {HUNCH_PURPOSE}" in t for t in texts)
    assert "replay note: answered: RULE ok" in texts[-1]
