"""Shared chat layer: ChatController routing, cards, follow-ups, consultations, handoffs and watches.

A small in-test product (``ToyService``) stands in for MarketGrid/ThesisLab/PositionForge so every
conversational path runs offline, without uAgents running.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Coroutine
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar, TypeVar
from uuid import UUID

import pytest
from pydantic import Field
from snowbank_core.chat.controller import ChatController, without_recipient_mention
from snowbank_core.chat.session import MemorySessionStore
from snowbank_core.chat.types import (
    ChatSummary,
    ConsultRequest,
    ConsultResult,
    FormFieldSpec,
    NextStep,
    ProductName,
    SummaryRow,
    WatchCondition,
    WatchSpec,
)
from snowbank_core.config import InferenceMode
from snowbank_core.errors import RequestValidationError
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ResultStatus, RunMetadata, StrictModel, ValidationIssue
from snowbank_core.service import ProductService
from snowbank_core.testing import ScriptedProvider, fixed_clock, make_settings
from snowbank_core.timeutil import FixedClock
from uagents_core.contrib.protocols.chat import ChatMessage, EndSessionContent, MetadataContent, TextContent
from uagents_core.contrib.protocols.chat.cards import (
    Card,
    create_card_response_content,
    extract_card,
)

pytestmark = pytest.mark.integration

T = TypeVar("T")
SENDER = "agent1qtestuser000000000000000000000000000000000000000000000000000000"


# --------------------------------------------------------------------------------------------
# toy product
# --------------------------------------------------------------------------------------------
class ToyLimits(StrictModel):
    max_drawdown: float = Field(gt=0, le=1)


class ToyRequest(StrictModel):
    schema_version: str = "toy.v1"
    asset: str
    capital: float = Field(gt=0)
    limits: ToyLimits
    execute: bool = False
    probability: float | None = None


class ToyResponse(StrictModel):
    status: ResultStatus
    asset: str
    capital: float
    price: float
    executed: bool
    probability: float | None
    metadata: RunMetadata


class ToyService(ProductService[ToyRequest, ToyResponse]):
    product: ClassVar[str] = "positionforge"
    version: ClassVar[str] = "0.0.1"
    schema_version: ClassVar[str] = "toy.v1"
    request_model = ToyRequest
    response_model = ToyResponse
    package_root: ClassVar[Path] = Path(__file__).parent
    description: ClassVar[str] = "Toy sizing agent used by the chat tests."
    starter_prompts: ClassVar[tuple[str, ...]] = (
        "Size BTC with $5,000 and 5% drawdown",
        "Size ETH with $2,000 and 3% drawdown",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.prices = {"BTC": 100_000.0, "ETH": 3_000.0, "SOL": 150.0}
        self.offer_execute = False
        self.consult = False
        self.report_size = 0
        self.runs: list[ToyRequest] = []
        self.run_modes: list[str] = []
        self.fail_with: Exception | None = None

    def execute(self, request: ToyRequest, ctx: RunContext) -> ToyResponse:
        if self.fail_with is not None:
            raise self.fail_with
        self.runs.append(request)
        self.run_modes.append(ctx.settings.inference_mode.value)
        return ToyResponse(
            status=ResultStatus.COMPLETE,
            asset=request.asset,
            capital=request.capital,
            price=self.prices[request.asset],
            executed=request.execute,
            probability=request.probability,
            metadata=ctx.metadata(as_of=ctx.clock.now(), input_sha256=self.request_hash(request)),
        )

    def render_markdown(self, response: ToyResponse) -> str:
        body = "\n".join(f"line {i}: {response.asset} padding text" for i in range(self.report_size))
        return f"# Toy report\n\n{response.asset} price {response.price}\n\n{body}"

    def draft_from_text(self, text: str) -> dict[str, Any]:
        asset = re.search(r"\b(BTC|ETH|SOL)\b", text)
        if asset is None:
            return super().draft_from_text(text)  # JSON only; raises unsupported_text
        draft: dict[str, Any] = {"asset": asset.group(1)}
        missing: list[str] = []
        capital = re.search(r"\$([\d,]+)", text)
        if capital:
            draft["capital"] = float(capital.group(1).replace(",", ""))
        else:
            missing.append("capital is not stated")
        drawdown = re.search(r"(\d+(?:\.\d+)?)%\s*drawdown", text)
        if drawdown:
            draft["limits"] = {"max_drawdown": float(drawdown.group(1)) / 100}
        else:
            missing.append("max drawdown is not stated")
        draft["missing_information"] = missing
        return draft

    def form_fields(self) -> list[FormFieldSpec]:
        return [
            FormFieldSpec(
                name="capital",
                path="capital",
                label="Capital (USD)",
                kind="number",
                issue_fields=["capital"],
                missing_keys=["capital"],
            ),
            FormFieldSpec(
                name="max_drawdown",
                path="limits.max_drawdown",
                label="Max drawdown (%)",
                kind="number",
                scale=0.01,
                issue_fields=["limits"],
                missing_keys=["drawdown"],
            ),
        ]

    def estimate_seconds(self, request: ToyRequest) -> int:
        return 7

    def chat_summary(self, response: ToyResponse) -> ChatSummary:
        steps = [
            NextStep(
                label="Research with ThesisLab",
                action="handoff",
                target="thesislab",
                payload={"text": f"Will {response.asset} rise?"},
            ),
            NextStep(label="Watch the price", action="watch"),
            NextStep(label="Full report", action="full_report"),
        ]
        if self.offer_execute and not response.executed:
            steps.insert(0, NextStep(label="Paper-execute", action="execute", payload={"execute": True}, primary=True))
        return ChatSummary(
            headline=f"{response.asset} sized at {response.capital:,.0f} USD\nPrice {response.price:,.0f}",
            rows=[
                SummaryRow(label="Price", value=f"{response.price:,.0f} USD"),
                SummaryRow(label="Executed", value="yes (paper)" if response.executed else "no"),
            ],
            verification="2 numbers checked against computed results",
            credits=["Toy data feed"],
            next_steps=steps,
        )

    def watch_spec(self, response: ToyResponse) -> WatchSpec | None:
        return WatchSpec(
            conditions=[
                WatchCondition(
                    id="price_drop",
                    description=f"{response.asset} price",
                    metric="price",
                    comparator="<",
                    threshold=90_000.0,
                    current=response.price,
                    unit="USD",
                )
            ],
            recheck_request={"asset": response.asset, "capital": response.capital, "limits": {"max_drawdown": 0.05}},
            period_seconds=60,
            label=f"{response.asset} price drop",
        )

    def plan_consultations(self, request: ToyRequest) -> list[ConsultRequest]:
        if not self.consult or request.probability is not None:
            return []
        return [
            ConsultRequest(
                id="prob",
                target="thesislab",
                purpose=f"probability for {request.asset}",
                payload={"text": f"Will {request.asset} rise?"},
                timeout_seconds=5,
            )
        ]

    def apply_consultations(self, request: ToyRequest, results: list[ConsultResult]) -> tuple[ToyRequest, list[str]]:
        for r in results:
            if r.ok and r.payload and isinstance(r.payload.get("probability"), float):
                prob = r.payload["probability"]
                return request.model_copy(update={"probability": prob}), [f"ThesisLab forecast: probability {prob}"]
        return request, []


class FakePeers:
    def __init__(self, *, timeout: bool = False, handoff_markdown: str | None = "**BTC up by Friday?** 31–38%") -> None:
        self.timeout = timeout
        self.handoff_markdown = handoff_markdown
        self.consults: list[ConsultRequest] = []
        self.handoffs: list[tuple[str, dict[str, Any]]] = []

    async def consult(self, ctx: Any, req: ConsultRequest) -> ConsultResult:
        self.consults.append(req)
        if self.timeout:
            return ConsultResult(id=req.id, target=req.target, ok=False, status="timeout", error="no answer in 5 s")
        return ConsultResult(id=req.id, target=req.target, ok=True, status="complete", payload={"probability": 0.35})

    async def handoff(
        self, ctx: Any, target: ProductName, payload: dict[str, Any], *, timeout: int = 300
    ) -> tuple[ConsultResult, str | None]:
        self.handoffs.append((target, payload))
        ok = self.handoff_markdown is not None
        return ConsultResult(
            id="h", target=target, ok=ok, status="complete" if ok else "timeout"
        ), self.handoff_markdown

    def address_for(self, product: str) -> str | None:
        return "agent1qsiblingaddress"

    def product_for_address(self, address: str) -> str | None:
        return None


# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------
def run(coro: Coroutine[Any, Any, T]) -> T:
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def make(
    tmp_path: Path, *, peers: Any = None, clock: FixedClock | None = None, **settings: Any
) -> tuple[ToyService, ChatController]:
    clock = clock or fixed_clock("2026-12-18T17:00:00Z")
    service = ToyService(make_settings(tmp_path, **settings), clock=clock, audit=False)
    return service, ChatController(service, MemorySessionStore(), peers=peers, clock=clock)


def say(controller: ChatController, text: str, sender: str = SENDER) -> list[ChatMessage]:
    return send(controller, ChatMessage(content=[TextContent(text=text)]), sender)


def send(controller: ChatController, msg: ChatMessage, sender: str = SENDER) -> list[ChatMessage]:
    async def collect() -> list[ChatMessage]:
        return [m async for m in controller.handle(sender, msg)]

    return run(collect())


def press(controller: ChatController, selection: dict[str, Any], card_id: str | None = None) -> list[ChatMessage]:
    content = create_card_response_content(card_id=UUID(card_id) if card_id else None, selection=selection)
    return send(controller, ChatMessage(content=[content]))


def ends(msg: ChatMessage) -> bool:
    return any(isinstance(c, EndSessionContent) for c in msg.content)


def card_of(msg: ChatMessage) -> tuple[str, Card] | None:
    for block in msg.content:
        if isinstance(block, MetadataContent):
            card = extract_card(block)
            if card is not None:
                return block.metadata["card_kind"], card
    return None


def assert_no_json(text: str) -> None:
    assert "```json" not in text
    assert not re.search(r"\{\s*\"", text), text


def selection_for(msg: ChatMessage, label: str) -> dict[str, Any]:
    found = card_of(msg)
    assert found is not None
    _, card = found
    p = card.payload
    ctas = list(getattr(p, "ctas", []) or [])
    for name in ("approve_cta", "reject_cta", "submit_cta"):
        if getattr(p, name, None) is not None:
            ctas.append(getattr(p, name))
    for cta in ctas:
        if cta.label == label:
            return dict(cta.selection)
    raise AssertionError(f"no CTA {label!r} in {[c.label for c in ctas]}")


NEW = "Size BTC with $5,000 and 5% drawdown"


# --------------------------------------------------------------------------------------------
# tests
# --------------------------------------------------------------------------------------------
def test_new_request_sends_progress_then_final_with_detail_card(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    out = say(controller, NEW)
    assert len(out) == 2
    progress, final = out
    assert not ends(progress) and "about 7 s" in progress.text()
    assert ends(final)
    text = final.text()
    assert "**BTC sized at 5,000 USD**" in text and "| Price | 100,000 USD |" in text
    assert "Verified: 2 numbers checked" in text and "Credits: Toy data feed" in text
    assert "1. Research with ThesisLab" in text
    assert_no_json(text)
    kind, card = card_of(final) or ("", None)
    assert kind == "detail"
    assert [c.label for c in card.payload.ctas] == ["Research with ThesisLab", "Watch the price", "Full report"]
    assert [r.value for r in card.payload.summary_rows] == ["100,000 USD", "no"]
    state = controller.sessions.load(SENDER)
    assert state.last_request is not None and state.last_request["capital"] == 5000
    assert state.last_response_path is not None
    path = Path(state.last_response_path)
    assert path.is_file() and path.parent.parent == service.settings.chat_dir / "positionforge"
    stored = json.dumps(controller.sessions.store.get(controller.sessions.key(SENDER)))
    assert "input_sha256" not in stored  # the full response lives in the file, not the KV store


def test_form_card_for_missing_fields_then_card_response_resumes(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    (final,) = say(controller, "Size BTC")
    assert ends(final) and not service.runs
    kind, card = card_of(final) or ("", None)
    assert kind == "form"
    assert [f.name for f in card.payload.fields] == ["capital", "max_drawdown"]
    assert "Capital (USD)" in final.text()
    submit = selection_for(final, "Run")
    out = press(controller, {**submit, "capital": "5,000", "max_drawdown": "5"}, card_id=str(card.card_id))
    assert ends(out[-1]) and len(service.runs) == 1
    assert service.runs[0].capital == 5000 and service.runs[0].limits.max_drawdown == pytest.approx(0.05)
    assert card_of(out[-1])[0] == "detail"


def test_form_answered_in_plain_text(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    say(controller, "Size ETH")
    out = say(controller, "capital: 2000, max drawdown: 3%")
    assert len(service.runs) == 1 and service.runs[0].asset == "ETH"
    assert service.runs[0].limits.max_drawdown == pytest.approx(0.03)
    assert ends(out[-1])


def test_form_partial_answer_asks_again_for_the_rest(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    (first,) = say(controller, "Size BTC")
    _, card = card_of(first) or ("", None)
    out = press(controller, {"snowbank_action": "form_submit", "capital": "abc"}, card_id=str(card.card_id))
    assert not service.runs
    kind, _again = card_of(out[-1]) or ("", None)
    assert kind == "form" and "Capital (USD): expected a number" in out[-1].text()


def test_review_card_approve_executes_and_reject_cancels(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    service.offer_execute = True
    final = say(controller, NEW)[-1]
    kind, card = card_of(final) or ("", None)
    assert kind == "review" and card.payload.approve_cta.label == "Paper-execute"
    out = press(controller, selection_for(final, "Paper-execute"), card_id=str(card.card_id))
    assert "Approved: Paper-execute." in out[0].text() and not ends(out[0])
    assert len(service.runs) == 2 and service.runs[-1].execute is True
    assert "yes (paper)" in out[-1].text()

    final = say(controller, NEW)[-1]
    runs = len(service.runs)
    out = press(controller, selection_for(final, "Cancel"))
    assert out[-1].text() == "Cancelled. Nothing was executed." and len(service.runs) == runs


def test_review_approve_by_text_and_stale_confirmation(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    service.offer_execute = True
    old = say(controller, NEW)[-1]
    say(controller, NEW)  # a newer result replaces the old review card
    runs = len(service.runs)
    out = press(controller, selection_for(old, "Paper-execute"))
    assert "expired" in out[-1].text() and len(service.runs) == runs
    say(controller, "approve")
    assert service.runs[-1].execute is True


def test_legacy_text_selection_is_recognised(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    service.report_size = 3
    final = say(controller, NEW)[-1]
    selection = selection_for(final, "Full report")
    out = say(controller, json.dumps(selection))  # older clients echo the CTA selection as text
    assert out[-1].text().startswith("# Toy report") and len(service.runs) == 1


def test_numbered_reply_selects_a_next_step(tmp_path: Path) -> None:
    _service, controller = make(tmp_path)
    say(controller, NEW)
    out = say(controller, "3")
    assert out[-1].text().startswith("# Toy report")


def test_stale_next_step_button_is_refused(tmp_path: Path) -> None:
    _, controller = make(tmp_path)
    old = say(controller, NEW)[-1]
    say(controller, NEW)
    out = press(controller, selection_for(old, "Full report"))
    assert "older result" in out[-1].text()


def test_asi_recipient_is_removed_before_command_routing(tmp_path: Path) -> None:
    _, controller = make(tmp_path)
    ctx = SimpleNamespace(agent=SimpleNamespace(address="agent1self"))
    message = ChatMessage(content=[TextContent(text="@agent1self help")])

    async def collect() -> list[ChatMessage]:
        return [reply async for reply in controller.handle(SENDER, message, ctx)]

    (reply,) = run(collect())
    assert "Toy sizing agent" in reply.text()
    assert message.text() == "@agent1self help"


def test_asi_recipient_keeps_addresses_in_the_actual_question() -> None:
    question = "Check @agent1other and agent1self"
    for parts in (["@agent1self", question], ["  @agent1self  " + question]):
        msg = ChatMessage(content=[TextContent(text=p) for p in parts])
        assert without_recipient_mention(msg, "agent1self").text().strip() == question
    for text in ("@agent1selfish help", "@agent1other help", "agent1self", "check @agent1self"):
        msg = ChatMessage(content=[TextContent(text=text)])
        assert without_recipient_mention(msg, "agent1self") is msg


def test_help_lists_capabilities_and_starter_prompt_carousel(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    (msg,) = say(controller, "hi")
    assert ends(msg) and "Toy sizing agent" in msg.text() and NEW in msg.text()
    kind, card = card_of(msg) or ("", None)
    assert kind == "carousel" and [i.title for i in card.payload.items] == list(ToyService.starter_prompts)
    out = say(controller, "2")
    assert service.runs and service.runs[-1].asset == "ETH" and ends(out[-1])
    out = press(controller, dict(card.payload.items[0].primary_cta.selection))
    assert service.runs[-1].asset == "BTC"
    (again,) = say(controller, "what can you do?")
    assert "Toy sizing agent" in again.text()


def test_discovery_question_replies_without_running_a_job(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    for question in ("Briefly describe what you do and give an example.", "Hi! What can you do? Show a sample."):
        (msg,) = say(controller, question)
        assert ends(msg) and service.description in msg.text() and service.starter_prompts[0] in msg.text()
    assert not service.runs


def test_intro_includes_worked_output_when_available(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service, controller = make(tmp_path)
    monkeypatch.setattr(ToyService, "discovery_example", "A 10% cap on $100 limits the size to $10.")
    (msg,) = say(controller, "What can you do? Show a short example.")
    assert service.discovery_example in msg.text() and not service.runs


def test_full_report_is_split_into_chunks(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    service.report_size = 2_000  # ~70 kB report
    say(controller, NEW)
    out = say(controller, "full report")
    assert len(out) >= 3 and ends(out[-1]) and not any(ends(m) for m in out[:-1])
    assert all(len(m.text()) <= 20_000 for m in out)
    assert "".join(m.text() for m in out).startswith("# Toy report")


def test_follow_up_revision_with_model_edits(tmp_path: Path) -> None:
    provider = ScriptedProvider(
        {
            "Revision": {
                "is_follow_up": True,
                "edits": [
                    {"op": "set", "path": "asset", "value_json": '"ETH"'},
                    {"op": "set", "path": "limits.max_drawdown", "value_json": "0.03"},
                    {"op": "set", "path": "capital", "value_json": "9999"},
                ],
                "reason": "same for ETH with a tighter drawdown",
            }
        }
    )
    service, controller = make(tmp_path, inference_mode=InferenceMode.LIVE)
    service.provider_factory = lambda model_id: provider
    say(controller, '{"asset": "BTC", "capital": 5000, "limits": {"max_drawdown": 0.05}}')
    out = say(controller, "same for ETH, drawdown 3%")
    assert provider.calls and provider.calls[0]["title"] == "Revision"
    last = service.runs[-1]
    assert last.asset == "ETH" and last.limits.max_drawdown == pytest.approx(0.03)
    assert last.capital == 5000  # 9999 is not in the message: the edit is dropped
    assert "Updated your previous request (asset, limits.max_drawdown)" in out[0].text()
    assert "number not stated" in out[0].text()
    assert_no_json(out[-1].text())


def test_not_a_follow_up_is_a_new_request(tmp_path: Path) -> None:
    provider = ScriptedProvider({"Revision": {"is_follow_up": False, "edits": [], "reason": "new topic"}})
    service, controller = make(tmp_path, inference_mode=InferenceMode.LIVE)
    service.provider_factory = lambda model_id: provider
    say(controller, NEW)
    say(controller, "Size SOL with $1,000 and 2% drawdown")
    assert service.runs[-1].asset == "SOL" and service.runs[-1].capital == 1000


def test_follow_up_without_inference_is_treated_as_new(tmp_path: Path) -> None:
    service, controller = make(tmp_path, inference_mode=InferenceMode.OFF)
    say(controller, NEW)
    say(controller, "Size ETH with $2,000 and 3% drawdown")
    assert service.runs[-1].asset == "ETH"
    out = say(controller, "same but smaller")
    assert "can't run" in out[-1].text() and len(service.runs) == 2


def test_peer_timeout_carries_on_alone_with_notice(tmp_path: Path) -> None:
    peers = FakePeers(timeout=True)
    service, controller = make(tmp_path, peers=peers)
    service.consult = True
    out = say(controller, NEW)
    assert "Checking with **ThesisLab** (probability for BTC)" in out[0].text() and not ends(out[0])
    assert "about 7 s" in out[1].text()
    assert "ThesisLab timed out; carried on without it." in out[-1].text()
    assert service.runs[-1].probability is None and len(peers.consults) == 1


def test_peer_answer_is_applied_and_shown(tmp_path: Path) -> None:
    service, controller = make(tmp_path, peers=FakePeers())
    service.consult = True
    out = say(controller, NEW)
    assert service.runs[-1].probability == 0.35
    assert "**Asked the other agents**\n- ThesisLab forecast: probability 0.35" in out[-1].text()


def test_no_peer_client_still_runs(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    service.consult = True
    out = say(controller, NEW)
    assert "ThesisLab isn't connected here; carried on without it." in out[-1].text()


def test_handoff_relays_the_sibling_answer(tmp_path: Path) -> None:
    peers = FakePeers()
    _, controller = make(tmp_path, peers=peers)
    final = say(controller, NEW)[-1]
    out = press(controller, selection_for(final, "Research with ThesisLab"))
    assert "Handing this to **ThesisLab**" in out[0].text() and not ends(out[0])
    assert out[-1].text().startswith("**From ThesisLab:**\n\n**BTC up by Friday?** 31–38%")
    assert peers.handoffs == [("thesislab", {"text": "Will BTC rise?"})]


def test_handoff_failure_points_to_the_sibling(tmp_path: Path) -> None:
    _, controller = make(tmp_path, peers=FakePeers(handoff_markdown=None))
    final = say(controller, NEW)[-1]
    out = press(controller, selection_for(final, "Research with ThesisLab"))
    assert "ThesisLab timed out" in out[-1].text() and "agent1qsiblingaddress" in out[-1].text()


def test_watch_fires_exactly_once_when_the_condition_flips(tmp_path: Path) -> None:
    clock = fixed_clock("2026-12-18T17:00:00Z")
    service, controller = make(tmp_path, clock=clock)
    say(controller, NEW)
    (started,) = say(controller, "watch this")
    assert "Watching: BTC price drop" in started.text() and "alert when < 90,000 USD" in started.text()
    watches = controller.watches

    assert run(watches.check_due()) == []  # not due yet
    clock.advance(61)
    service.prices["BTC"] = 95_000.0
    assert run(watches.check_due()) == []
    clock.advance(61)
    service.prices["BTC"] = 85_000.0
    fired = run(watches.check_due())
    assert len(fired) == 1
    sender, alert = fired[0]
    assert sender == SENDER and ends(alert)
    assert "BTC price is now 85,000 USD (your alert: < 90,000 USD)" in alert.text()
    clock.advance(61)
    service.prices["BTC"] = 80_000.0
    assert run(watches.check_due()) == []  # never re-fires

    assert service.run_modes[1:] == ["off", "off"]  # re-checks run with inference off; done watches stop
    assert service.settings.inference_mode is InferenceMode.FIXTURE
    (alerts,) = say(controller, "any alerts?")
    assert "BTC price drop: BTC price is now 85,000 USD" in alerts.text()


def test_watch_limit_and_stop(tmp_path: Path) -> None:
    _, controller = make(tmp_path)
    say(controller, NEW)
    for _ in range(3):
        assert "Watching" in say(controller, "watch this")[0].text()
    assert "limit" in say(controller, "watch this")[0].text()
    assert say(controller, "stop watching")[0].text() == "Stopped 3 watches."
    assert controller.sessions.watch_senders() == []


def test_watch_from_next_step_button(tmp_path: Path) -> None:
    _, controller = make(tmp_path)
    final = say(controller, NEW)[-1]
    out = press(controller, selection_for(final, "Watch the price"))
    assert "Watching: BTC price drop" in out[-1].text()


def test_errors_become_short_human_messages(tmp_path: Path) -> None:
    service, controller = make(tmp_path)
    service.fail_with = RuntimeError("boom\nTraceback (most recent call last): secret internals")
    out = say(controller, NEW)
    text = out[-1].text()
    assert ends(out[-1]) and "Something went wrong inside PositionForge (RuntimeError)" in text
    assert "Traceback" not in text and "internals" not in text


def test_unsupported_text_lists_the_problem_with_an_example(tmp_path: Path) -> None:
    _, controller = make(tmp_path)
    (msg,) = say(controller, "what is the meaning of life")
    assert "I can't run PositionForge on that yet" in msg.text() and f'"{NEW}"' in msg.text()


def test_invalid_json_request_falls_back_to_form(tmp_path: Path) -> None:
    _service, controller = make(tmp_path)
    (msg,) = say(controller, '{"asset": "BTC", "limits": {"max_drawdown": 0.05}}')
    kind, card = card_of(msg) or ("", None)
    assert kind == "form" and [f.name for f in card.payload.fields] == ["capital"]


def test_session_expires_after_a_day(tmp_path: Path) -> None:
    clock = fixed_clock("2026-12-18T17:00:00Z")
    _, controller = make(tmp_path, clock=clock)
    say(controller, NEW)
    clock.advance(25 * 3600)
    state = controller.sessions.load(SENDER)
    assert state.last_request is None and state.turns == []


def test_empty_session_markers_get_no_reply(tmp_path: Path) -> None:
    from uagents_core.contrib.protocols.chat import StartSessionContent

    _, controller = make(tmp_path)
    assert send(controller, ChatMessage(content=[StartSessionContent()])) == []


def test_typed_chat_returns_markdown_and_errors(tmp_path: Path) -> None:
    _service, controller = make(tmp_path)
    status, request_id, payload, markdown = run(controller.typed_chat(json.dumps({"text": NEW})))
    assert status == "complete" and request_id and json.loads(payload)["asset"] == "BTC"
    assert markdown.startswith("**BTC sized at 5,000 USD**") and "Next steps" not in markdown
    status, _, payload, markdown = run(controller.typed_chat(json.dumps({"text": "Size BTC"})))
    assert status == "error" and json.loads(payload)["code"] == "request_invalid"
    assert "capital" in markdown
    request, from_text = controller.typed_request('{"asset": "ETH", "capital": 1, "limits": {"max_drawdown": 0.1}}')
    assert request.asset == "ETH" and from_text is False


def test_run_inference_override_applies_to_one_run_only(tmp_path: Path) -> None:
    service = ToyService(make_settings(tmp_path), audit=False)
    payload = {"asset": "BTC", "capital": 1000, "limits": {"max_drawdown": 0.05}}
    off = service.run(payload, inference_mode=InferenceMode.OFF)
    assert off.metadata.inference.configured_mode == "off"
    default = service.run(payload)
    assert default.metadata.inference.configured_mode == "fixture"
    assert service.settings.inference_mode is InferenceMode.FIXTURE
    ctx = service.new_context(inference_mode="live")
    assert ctx.settings.inference_mode is InferenceMode.LIVE
    ctx.close()
    assert off.metadata.config_fingerprint != default.metadata.config_fingerprint


def test_form_specs_require_full_issue_coverage(tmp_path: Path) -> None:
    _, controller = make(tmp_path)
    issues = [ValidationIssue(field="capital", problem="required"), ValidationIssue(field="asset", problem="bad")]
    assert controller._form_specs(issues, []) == []
    covered = controller._form_specs([ValidationIssue(field="limits.max_drawdown", problem="required")], [])
    assert [s.name for s in covered] == ["max_drawdown"]
    with pytest.raises(RequestValidationError):
        controller.service.parse_request({"asset": "BTC"})


# --------------------------------------------------------------------------------------------
# Payment Protocol gating (testnet FET; summaries stay free)
# --------------------------------------------------------------------------------------------
class ToyThesis(ToyService):
    product: ClassVar[str] = "thesislab"


class _RecordingCtx:
    def __init__(self) -> None:
        self.sent: list[tuple[str, Any]] = []

    async def send(self, target: str, message: Any) -> None:
        self.sent.append((target, message))


def test_full_report_is_paid_when_payments_are_on_and_runs_after_verification(tmp_path: Path) -> None:
    from snowbank_core.payments import PaymentGate

    clock = fixed_clock("2026-12-18T17:00:00Z")
    service = ToyThesis(make_settings(tmp_path, payments="testnet"), clock=clock, audit=False)
    controller = ChatController(service, MemorySessionStore(), clock=clock)
    controller.payments = PaymentGate(
        service.settings, agent_name="thesislab", recipient="fetch1seller000000000000000000000000000000"
    )
    service.report_size = 3
    say(controller, NEW)
    ctx = _RecordingCtx()

    async def ask() -> list[ChatMessage]:
        return [m async for m in controller.handle(SENDER, ChatMessage(content=[TextContent(text="full report")]), ctx)]

    (reply,) = run(ask())
    assert "0.75 testnet FET" in reply.text() and "Nothing has run yet" in reply.text()
    assert not reply.text().startswith("# Toy report")
    ((target, request_payment),) = ctx.sent
    assert target == SENDER and request_payment.accepted_funds[0].currency == "FET"
    pending = controller.payments.ledger.get(request_payment.reference)
    assert pending is not None and pending.context["kind"] == "full_report"

    ctx2 = _RecordingCtx()
    run(controller.on_paid(ctx2, SENDER, pending))
    texts = "".join(m.text() for _, m in ctx2.sent)
    assert texts.startswith("# Toy report") and ends(ctx2.sent[-1][1])


def test_summary_and_full_report_stay_free_when_payments_are_off(tmp_path: Path) -> None:
    service, _ = make(tmp_path)
    service2 = ToyThesis(service.settings, clock=service.clock, audit=False)
    service2.report_size = 3
    controller2 = ChatController(service2, MemorySessionStore(), clock=service.clock)
    say(controller2, NEW)
    out = say(controller2, "full report")
    assert out[-1].text().startswith("# Toy report") and controller2.payments is None


def test_status_check_reports_in_flight_progress_and_idle_summary(tmp_path: Path) -> None:
    import threading

    entered = threading.Event()
    release = threading.Event()

    class BlockingToyService(ToyService):
        def execute(self, request: Any, ctx: RunContext) -> Any:
            entered.set()
            release.wait(timeout=5)
            return super().execute(request, ctx)

        def estimate_chat_seconds(self, request: Any) -> int:
            return 19

    clock = fixed_clock("2026-12-18T17:00:00Z")
    service = BlockingToyService(make_settings(tmp_path), clock=clock, audit=False)
    controller = ChatController(service, MemorySessionStore(), clock=clock)

    async def scenario() -> tuple[list[ChatMessage], list[ChatMessage], list[ChatMessage]]:
        async def collect(text: str) -> list[ChatMessage]:
            return [m async for m in controller.handle(SENDER, ChatMessage(content=[TextContent(text=text)]))]

        main_task = asyncio.create_task(collect(NEW))
        while not entered.is_set():
            await asyncio.sleep(0.01)
        mid_status = await collect("status check")
        release.set()
        final = await main_task
        idle_status = await collect("status")
        return mid_status, final, idle_status

    mid, final, idle = run(scenario())
    assert "about 19 s" in final[0].text()
    assert ends(mid[0]) and "Still working on your request (running PositionForge" in mid[0].text()
    assert "remaining" in mid[0].text() or "elapsed" in mid[0].text()
    assert final[-1].text().startswith("**BTC sized at 5,000 USD**")
    assert "No request is running right now." in idle[0].text()
    assert "BTC sized at 5,000 USD" in idle[0].text()
