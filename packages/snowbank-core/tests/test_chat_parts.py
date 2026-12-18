"""Chat layer building blocks: cards, rendering, revise edits, the peer client, sessions and agent wiring."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Coroutine
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar, TypeVar
from uuid import uuid4

import pytest
from snowbank_core.agent import (
    SnowbankRequest,
    SnowbankResponse,
    build_agent,
    publish_local_address,
    render_chat_message,
)
from snowbank_core.chat import cards
from snowbank_core.chat.peers import PeerClient, read_agents_config
from snowbank_core.chat.render import render_summary, split_markdown
from snowbank_core.chat.revise import RequestEdit, apply_edits, parse_path, remove_path, set_path
from snowbank_core.chat.session import KVSessionStore, MemorySessionStore, SessionManager
from snowbank_core.chat.types import ChatSummary, ConsultRequest, FormFieldSpec, NextStep, SummaryRow
from snowbank_core.chat.watches import condition_met
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ResultStatus, RunMetadata, StrictModel
from snowbank_core.service import ProductService
from snowbank_core.testing import fixed_clock, make_settings
from uagents_core.contrib.protocols.chat import ChatMessage, EndSessionContent, TextContent
from uagents_core.contrib.protocols.chat.cards import (
    create_card_response_content,
    extract_card,
    validate_card_payload,
)

pytestmark = pytest.mark.unit

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


STEPS = [
    NextStep(label="Size it with PositionForge", action="handoff", target="positionforge", payload={"text": "x"}),
    NextStep(label="Watch triggers", action="watch"),
    NextStep(label="Full report", action="full_report"),
    NextStep(label="Same for ETH", action="revise", payload={"text": "same for ETH"}),
    NextStep(label="Fifth", action="full_report"),
]
ROWS = [SummaryRow(label="Range", value="0.31–0.38"), SummaryRow(label="Market | after fees", value="0.42")]
SPECS = [
    FormFieldSpec(name="capital", path="capital", label="Capital", kind="number"),
    FormFieldSpec(name="venue", path="venue", label="Venue", kind="select", options=[("kalshi", "Kalshi")]),
    FormFieldSpec(name="hedge", path="hedge", label="Hedge", kind="checkbox", required=False),
    FormFieldSpec(name="note", path="note", label="Note", kind="select"),  # no options: falls back to text
]


# --------------------------------------------------------------------------------------------
# cards
# --------------------------------------------------------------------------------------------
def _validated(content: Any) -> tuple[str, dict[str, Any]]:
    meta = content.metadata
    payload = json.loads(meta["card_payload"])
    validate_card_payload(meta["card_kind"], payload)
    assert extract_card(content) is not None
    return meta["card_kind"], payload


def test_every_card_payload_validates() -> None:
    cid = uuid4()
    kind, form = _validated(cards.form_card(title="PositionForge needs a few details", fields=SPECS, card_id=cid))
    assert kind == "form" and [f["kind"] for f in form["fields"]] == ["number", "select", "checkbox", "text"]
    assert form["submit_cta"]["selection"] == {"snowbank_action": "form_submit", "card_id": str(cid)}

    kind, review = _validated(cards.review_card(title="Review", rows=ROWS, step=STEPS[0], step_index=0, card_id=cid))
    assert kind == "review" and review["approve_cta"]["selection"]["decision"] == "approve"
    kind, review_empty = _validated(cards.review_card(title="R", rows=[], step=STEPS[0], step_index=0, card_id=cid))
    assert review_empty["summary_rows"] == [{"label": "Action", "value": "Size it with PositionForge"}]

    kind, detail = _validated(cards.detail_card(title="**Headline**\nmore", rows=ROWS, next_steps=STEPS, card_id=cid))
    assert kind == "detail" and detail["title"] == "Headline" and len(detail["ctas"]) == 4
    assert all(set(c["selection"]) == {"snowbank_action", "step", "card_id"} for c in detail["ctas"])
    _, bare = _validated(cards.detail_card(title="x", rows=[], next_steps=[], card_id=cid))
    assert [c["label"] for c in bare["ctas"]] == ["Full report"] and "summary_rows" not in bare

    kind, carousel = _validated(cards.prompt_carousel(["Check BTC venues", "Normalize a contract"], cid))
    assert kind == "carousel" and carousel["items"][1]["primary_cta"]["selection"]["index"] == 1
    long_title = "x" * 200
    _, detail_long = _validated(cards.detail_card(title=long_title, rows=[], next_steps=[], card_id=cid))
    assert len(detail_long["title"]) <= 80


def test_card_selections_survive_the_response_wire_format() -> None:
    cid = uuid4()
    for content in (
        cards.detail_card(title="t", rows=ROWS, next_steps=STEPS, card_id=cid),
        cards.review_card(title="t", rows=ROWS, step=STEPS[0], step_index=0, card_id=cid),
        cards.prompt_carousel(["a"], cid),
    ):
        for _label, selection in cards.card_ctas(content):
            response = create_card_response_content(card_id=cid, selection=selection)
            reply = cards.parse_card_reply(ChatMessage(content=[response]))
            assert reply is not None and reply.selection == selection and reply.referenced_card == str(cid)


def test_parse_card_reply_legacy_and_plain_messages() -> None:
    legacy = ChatMessage(content=[TextContent(text='{"snowbank_action": "next_step", "step": 1, "card_id": "c"}')])
    reply = cards.parse_card_reply(legacy)
    assert reply is not None and reply.legacy and reply.action == "next_step"
    assert cards.parse_card_reply(ChatMessage(content=[TextContent(text='{"asset": "BTC"}')])) is None
    assert cards.parse_card_reply(ChatMessage(content=[TextContent(text="hello")])) is None
    form = cards.CardReply(selection={"snowbank_action": "form_submit", "capital": 5}, text='{"venue": "kalshi"}')
    assert form.values() == {"capital": 5, "venue": "kalshi"}


def test_describe_card_and_render_chat_message() -> None:
    cid = uuid4()
    msg = ChatMessage(
        content=[
            TextContent(text="**Done**"),
            cards.detail_card(title="Result", rows=ROWS, next_steps=STEPS[:2], card_id=cid),
            EndSessionContent(),
        ]
    )
    text = render_chat_message(msg)
    assert text.startswith("**Done**\n[card] Result")
    assert "Range: 0.31–0.38" in text and "buttons: 1) Size it with PositionForge  2) Watch triggers" in text
    form = cards.describe_card(cards.form_card(title="Need", fields=SPECS[:2], card_id=cid)) or ""
    assert "[form] Need" in form and "capital: Capital [number, required]" in form and "(kalshi)" in form


# --------------------------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------------------------
def test_render_summary_is_compact_markdown() -> None:
    summary = ChatSummary(
        headline="Range 0.31–0.38 vs market 0.42\nPaper call: NO",
        rows=ROWS,
        verification="14 numbers checked against computed results",
        caveats=["Thin order book"],
        credits=["Glasser news evidence"],
        next_steps=STEPS[:2],
        status="partial",
    )
    text = render_summary(summary, notes=["MarketGrid: venues agree"])
    assert text.startswith("**Range 0.31–0.38 vs market 0.42**\nPaper call: NO")
    assert "| Market \\| after fees | 0.42 |" in text
    assert "**Asked the other agents**\n- MarketGrid: venues agree" in text
    assert "Verified: 14 numbers checked" in text and "Status: partial" in text
    assert text.rstrip().endswith("2. Watch triggers")
    assert "Next steps" not in render_summary(summary, include_next_steps=False)


def test_split_markdown_respects_the_limit() -> None:
    text = "\n".join(f"row {i} " + "x" * 50 for i in range(2_000)) + "\n" + "y" * 50_000
    chunks = split_markdown(text, 20_000)
    assert all(len(c) <= 20_000 for c in chunks) and "".join(chunks) == text
    assert split_markdown("short") == ["short"]


# --------------------------------------------------------------------------------------------
# revise edits
# --------------------------------------------------------------------------------------------
def test_paths_set_and_remove() -> None:
    assert parse_path("instruments[0].symbol") == ["instruments", 0, "symbol"]
    with pytest.raises(ValueError):
        parse_path("bad path!")
    doc: dict[str, Any] = {"instruments": [{"symbol": "BTC"}], "limits": {"max_drawdown": 0.05}}
    set_path(doc, "instruments[0].symbol", "ETH")
    set_path(doc, "instruments[1]", {"symbol": "SOL"})
    set_path(doc, "views[0].probability", 0.4)
    set_path(doc, "limits.max_position", 0.2)
    assert doc["instruments"] == [{"symbol": "ETH"}, {"symbol": "SOL"}]
    assert doc["views"] == [{"probability": 0.4}] and doc["limits"]["max_position"] == 0.2
    with pytest.raises(ValueError):
        set_path(doc, "instruments[5]", {})
    remove_path(doc, "limits.max_drawdown")
    remove_path(doc, "instruments[0]")
    remove_path(doc, "missing.deep.path")
    assert doc["limits"] == {"max_position": 0.2} and doc["instruments"] == [{"symbol": "SOL"}]


def test_apply_edits_grounds_numbers_in_the_message() -> None:
    previous = {"asset": "BTC", "capital": 5000, "limits": {"max_drawdown": 0.05}}
    edits = [
        RequestEdit(op="set", path="limits.max_drawdown", value_json="0.03"),  # "3%" in the message
        RequestEdit(op="set", path="capital", value_json="10000"),  # "$10k" in the message
        RequestEdit(op="set", path="leverage", value_json="7.5"),  # invented
        RequestEdit(op="set", path="asset", value_json="ETH"),  # bare string, not JSON
        RequestEdit(op="set", path="venue", value_json="5000"),  # already in the previous request
        RequestEdit(op="remove", path="limits.unknown", value_json=None),
        RequestEdit(op="set", path="bad path", value_json="1"),
    ]
    payload, applied, rejected = apply_edits(previous, edits, message="ETH instead, $10k and 3% drawdown")
    assert payload["limits"]["max_drawdown"] == 0.03 and payload["capital"] == 10000 and payload["asset"] == "ETH"
    assert payload["venue"] == 5000 and "leverage" not in payload
    assert applied == ["limits.max_drawdown", "capital", "asset", "venue", "limits.unknown"]
    assert rejected[0] == "leverage: number not stated in the message" and rejected[1].startswith("bad path")
    assert previous["capital"] == 5000  # the original is untouched


# --------------------------------------------------------------------------------------------
# peers
# --------------------------------------------------------------------------------------------
class FakeCtx:
    def __init__(self, reply: Any = None, detail: str = "", error: Exception | None = None) -> None:
        self.reply = reply
        self.detail = detail
        self.error = error
        self.sent: list[tuple[str, Any, int]] = []

    async def send_and_receive(
        self, destination: str, message: Any, response_type: Any, sync: bool = False, timeout: int = 30
    ) -> tuple[Any, Any]:
        self.sent.append((destination, message, timeout))
        if self.error is not None:
            raise self.error
        return self.reply, SimpleNamespace(detail=self.detail or "delivered")


def _peer(tmp_path: Path, toml: str | None = None) -> PeerClient:
    settings = make_settings(tmp_path)
    publish_local_address(settings, "thesislab", "agent1qlocalthesislab", "http://127.0.0.1:8102/submit")
    config = tmp_path / "agents.toml"
    if toml is not None:
        config.write_text(toml)
    return PeerClient(settings, "positionforge", agents_config=config)


REQ = ConsultRequest(id="prob", target="thesislab", purpose="probability", payload={"text": "BTC?"}, timeout_seconds=9)


def test_peer_consult_success_and_message_shape(tmp_path: Path) -> None:
    reply = SnowbankResponse(
        status="complete", request_id="thl-1", payload_json=json.dumps({"probability": 0.33}), report_markdown="md"
    )
    ctx = FakeCtx(reply=reply)
    result = run(_peer(tmp_path).consult(ctx, REQ))
    assert result.ok and result.payload == {"probability": 0.33} and result.status == "complete"
    address, message, timeout = ctx.sent[0]
    assert address == "agent1qlocalthesislab" and timeout == 9
    assert isinstance(message, SnowbankRequest) and message.schema_version == "thesislab.v1"
    assert json.loads(message.payload_json) == {"text": "BTC?"} and message.response_format == "json"
    handoff, markdown = run(_peer(tmp_path).handoff(FakeCtx(reply=reply), "thesislab", {"text": "BTC?"}))
    assert handoff.ok and markdown == "md"


def test_peer_failures_never_raise(tmp_path: Path) -> None:
    peer = _peer(tmp_path)
    timeout = run(peer.consult(FakeCtx(detail="Timeout waiting for response"), REQ))
    assert not timeout.ok and timeout.status == "timeout"
    broken = run(peer.consult(FakeCtx(error=ConnectionError("refused")), REQ))
    assert not broken.ok and broken.status == "error" and "refused" in (broken.error or "")
    missing = run(peer.consult(FakeCtx(), REQ.model_copy(update={"target": "marketgrid"})))
    assert missing.status == "no_address"
    itself = run(peer.consult(FakeCtx(), REQ.model_copy(update={"target": "positionforge"})))
    assert itself.status == "skipped"
    assert run(peer.consult(None, REQ)).status == "no_transport"
    error_reply = SnowbankResponse(status="error", payload_json=json.dumps({"code": "x", "message": "bad request"}))
    failed = run(peer.consult(FakeCtx(reply=error_reply), REQ))
    assert not failed.ok and failed.error == "bad request"


def test_published_addresses_win_over_the_local_book(tmp_path: Path) -> None:
    toml = '[agents.thesislab]\naddress = "agent1qpublishedthesislab"\n[agents.marketgrid]\naddress = "nope"\n'
    peer = _peer(tmp_path, toml)
    assert peer.address_for("thesislab") == "agent1qpublishedthesislab"
    assert peer.address_for("marketgrid") is None  # not an agent address
    assert peer.product_for_address("agent1qpublishedthesislab") == "thesislab"
    assert read_agents_config(tmp_path / "absent.toml") == {}
    (tmp_path / "broken.toml").write_text("[agents\n")
    assert read_agents_config(tmp_path / "broken.toml") == {}


# --------------------------------------------------------------------------------------------
# sessions and watches
# --------------------------------------------------------------------------------------------
def test_kv_adapter_persists_through_a_uagents_key_value_store(tmp_path: Path) -> None:
    from uagents.storage import KeyValueStore

    settings = make_settings(tmp_path)
    store = KVSessionStore(KeyValueStore("chat-test", cwd=str(tmp_path)))
    sessions = SessionManager(store, settings, "thesislab", clock=fixed_clock("2026-12-18T17:00:00Z"))
    sessions.update("agent1qabc", lambda s: s.add_turn("user", "hello", sessions.now()))
    sessions.set_watching("agent1qabc", True)
    reopened = SessionManager(
        KVSessionStore(KeyValueStore("chat-test", cwd=str(tmp_path))), settings, "thesislab", clock=sessions.clock
    )
    assert reopened.load("agent1qabc").turns[0].text == "hello"
    assert reopened.watch_senders() == ["agent1qabc"]
    path = sessions.write_response("agent1qabc", {"a": 1})
    assert sessions.read_response(path) == {"a": 1} and "/thesislab/" in path
    assert MemorySessionStore().get("nothing") is None


def test_condition_comparators() -> None:
    assert condition_met(85.0, "<", 90.0) and not condition_met(95.0, "<", 90.0)
    assert condition_met(90.0, "<=", 90.0) and condition_met(0.1 + 0.2, "==", 0.3)
    assert not condition_met(None, ">", 1.0) and not condition_met(float("nan"), ">", 1.0)


# --------------------------------------------------------------------------------------------
# agent wiring
# --------------------------------------------------------------------------------------------
class PingRequest(StrictModel):
    value: float = 1.0


class PingResponse(StrictModel):
    status: ResultStatus
    metadata: RunMetadata


class PingService(ProductService[PingRequest, PingResponse]):
    product: ClassVar[str] = "marketgrid"
    version: ClassVar[str] = "0.0.1"
    schema_version: ClassVar[str] = "marketgrid.v1"
    request_model = PingRequest
    response_model = PingResponse
    package_root: ClassVar[Path] = Path(__file__).parent

    def execute(self, request: PingRequest, ctx: RunContext) -> PingResponse:
        return PingResponse(
            status=ResultStatus.COMPLETE, metadata=ctx.metadata(as_of=ctx.clock.now(), input_sha256="0")
        )

    def render_markdown(self, response: PingResponse) -> str:
        return "# ping"


def test_build_agent_wires_chat_typed_protocol_and_watch_interval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    settings = make_settings(tmp_path)
    agent = build_agent(PingService(settings, audit=False), port=8199)
    names = {p.name for p in agent.protocols.values()}
    assert {"AgentChatProtocol", "SnowbankMarketgrid"} <= names
    assert any(period == 60 for _, period in agent._protocol.intervals)
    assert (settings.chat_dir / "marketgrid").is_dir()
    assert not list(tmp_path.glob("agent1*_data.json"))  # chat state is not written to the cwd


def test_default_report_headlines_render_cleanly() -> None:
    quoted = ChatSummary(headline="> **Question:** BTC venues?\nAs of 10:34", rows=[])
    text = render_summary(quoted)
    assert text.startswith("**Question:** BTC venues?\nAs of 10:34") and "**>" not in text
    _, detail = _validated(cards.detail_card(title="> **Question:** BTC", rows=[], next_steps=[], card_id=uuid4()))
    assert detail["title"] == "Question: BTC"
