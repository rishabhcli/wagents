"""Base class every Snowbank product implements.

A product supplies typed request/response models, ``execute`` (the pipeline) and
``render_markdown``. The base class provides validation with field-level errors, run context
creation, auditing, health reporting and natural-language entry for chat transports.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any, ClassVar, Generic, TypeVar

import httpx
from pydantic import BaseModel

from snowbank_core.audit import AuditLog
from snowbank_core.chat.types import ChatSummary, ConsultRequest, ConsultResult, FormFieldSpec, WatchSpec
from snowbank_core.config import InferenceMode, Settings, load_settings
from snowbank_core.errors import RequestValidationError
from snowbank_core.hashing import content_hash
from snowbank_core.inference.base import LLMProvider
from snowbank_core.logging import configure_logging
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ValidationIssue
from snowbank_core.timeutil import Clock
from snowbank_core.validation import parse_model

Req = TypeVar("Req", bound=BaseModel)
Resp = TypeVar("Resp", bound=BaseModel)

_JSON_BLOCK = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.S)


class ProductService(ABC, Generic[Req, Resp]):
    product: ClassVar[str]
    version: ClassVar[str]
    schema_version: ClassVar[str]
    request_model: ClassVar[type[BaseModel]]
    response_model: ClassVar[type[BaseModel]]
    package_root: ClassVar[Path]
    description: ClassVar[str] = ""
    # Outside chat agent asked about finished chat runs: "riskguard", "hunch" or None (see chat.external).
    external_agent: ClassVar[str | None] = None

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        clock: Clock | None = None,
        transport: httpx.BaseTransport | None = None,
        provider_factory: Callable[[str | None], LLMProvider] | None = None,
        audit: bool = True,
    ) -> None:
        self.settings = settings or load_settings()
        configure_logging(self.settings.home, self.settings.log_level, stderr=False)
        self.clock = clock
        self.transport = transport
        self.provider_factory = provider_factory
        self.audit = AuditLog(self.settings, self.product) if audit else None

    # -- product hooks --------------------------------------------------------------------------
    @abstractmethod
    def execute(self, request: Req, ctx: RunContext) -> Resp:
        """Run the pipeline. Must never raise for missing data; report it in the response."""

    @abstractmethod
    def render_markdown(self, response: Resp) -> str:
        """Human-readable report."""

    def validate_semantics(self, request: Req) -> list[ValidationIssue]:
        """Cross-field checks beyond the schema. Return issues; empty when valid."""
        return []

    def draft_from_text(self, text: str) -> dict[str, Any]:
        """Turn chat text into an *unvalidated* request payload.

        Products override this (not ``request_from_text``) so the chat layer can keep an incomplete
        draft, ask for the missing fields with a form card and resume. Default: a JSON object (raw or
        fenced) only.
        """
        payload = extract_json_object(text)
        if payload is None:
            raise RequestValidationError(
                [
                    ValidationIssue(
                        field="<root>",
                        problem=(
                            f"{self.product} needs a JSON request (see GET /v1/schema/request) "
                            "or a natural-language question supported by this product"
                        ),
                        code="unsupported_text",
                    )
                ]
            )
        return payload

    def request_from_text(self, text: str) -> Req:
        """Build a validated request from chat text (``draft_from_text`` + ``parse_request``)."""
        payload, _ = self.split_draft(self.draft_from_text(text))
        return self.parse_request(payload)

    def split_draft(self, draft: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
        """Separate a draft's ``missing_information`` phrases (used by form cards) from the request payload.

        The key is removed from the payload unless the request model declares it, so a draft that lists
        what is missing still validates once the gaps are filled.
        """
        raw = draft.get("missing_information")
        missing = [str(p) for p in raw if str(p).strip()] if isinstance(raw, list) else []
        if "missing_information" in draft and "missing_information" not in self.request_model.model_fields:
            draft = {k: v for k, v in draft.items() if k != "missing_information"}
        return draft, missing

    # -- chat hooks (used by snowbank_core.chat; defaults keep every product chat-capable) ------
    discovery_example: ClassVar[str] = ""
    starter_prompts: ClassVar[tuple[str, ...]] = ()

    def chat_summary(self, response: Resp) -> ChatSummary:
        """What to say in chat about a response. Default: the first prose lines of the report."""
        dumped = response.model_dump(mode="json")
        lines = [
            ln.strip()
            for ln in self.render_markdown(response).splitlines()
            if ln.strip() and not ln.lstrip().startswith(("#", "|", "```", "---"))
        ]
        return ChatSummary(
            headline="\n".join(lines[:3])[:600] or f"{self.product} finished.",
            status=str(dumped.get("status", "complete")),
        )

    def form_fields(self) -> list[FormFieldSpec]:
        """Fields the chat layer may ask for with a form card when a draft is incomplete."""
        return []

    def estimate_seconds(self, request: Req) -> int:
        """Rough wall-clock estimate for a live run, shown in the progress message."""
        return 30

    def estimate_chat_seconds(self, request: Req) -> int:
        """Wall-clock estimate for a chat run (subclasses may omit full-narrative work)."""
        return self.estimate_seconds(request)

    def chat_defaults(self, request: Req) -> Req:
        """Adjust a chat-originated request for a conversational setting (e.g. lighter detail)."""
        return request

    def watch_spec(self, response: Resp) -> WatchSpec | None:
        """Conditions worth re-checking after this response, or None when nothing is watchable."""
        return None

    def plan_consultations(self, request: Req) -> list[ConsultRequest]:
        """Sibling agents worth consulting before running ``request`` (executed by the chat layer)."""
        return []

    def apply_consultations(self, request: Req, results: list[ConsultResult]) -> tuple[Req, list[str]]:
        """Fold sibling answers into the request. Returns the new request and lines to show the user."""
        return request, []

    def external_check_prompt(self, request: Req, response: Resp) -> str | None:
        """Plain-text question for the outside check agent (RiskGuard) about a finished run, or None.

        Products that return a prompt get one advisory answer quoted in the chat reply. The answer never
        changes the response. Default: no outside check.
        """
        return None

    def external_check_note(
        self, request: Req, response: Resp, status: str, text: str | None, timeout_s: float
    ) -> str | None:
        """The line shown for the outside agent's answer, or None to use the client's generic note.

        ``status`` is "answered", "timeout", "unavailable" or "error"; ``text`` is the reply when answered.
        """
        return None

    # -- shared behaviour -----------------------------------------------------------------------
    def parse_request(self, payload: Any) -> Req:
        request: Req = parse_model(self.request_model, payload)  # type: ignore[assignment]
        issues = self.validate_semantics(request)
        if issues:
            raise RequestValidationError(issues)
        return request

    def new_context(
        self, request_id: str | None = None, *, inference_mode: InferenceMode | str | None = None
    ) -> RunContext:
        """Context for one run. ``inference_mode`` overrides the configured mode for this run only."""
        return RunContext.create(
            self.settings,
            product=self.product,
            product_version=self.version,
            schema_version=self.schema_version,
            package_root=self.package_root,
            request_id=request_id,
            clock=self.clock,
            transport=self.transport,
            provider_factory=self.provider_factory,
            inference_mode=inference_mode,
        )

    def run(
        self,
        payload: Req | dict[str, Any] | str | bytes,
        *,
        request_id: str | None = None,
        chat: bool = False,
        inference_mode: InferenceMode | str | None = None,
    ) -> Resp:
        """Validate and execute. ``inference_mode`` (e.g. ``off`` for cheap watch re-checks) applies to this
        run only; ``self.settings`` is never mutated."""
        request = payload if isinstance(payload, self.request_model) else self.parse_request(payload)
        ctx = self.new_context(request_id, inference_mode=inference_mode)
        ctx.chat = chat
        try:
            response = self.execute(request, ctx)  # type: ignore[arg-type]
        finally:
            ctx.close()
        if self.audit is not None:
            dumped = response.model_dump(mode="json")
            self.audit.record(
                request_id=ctx.request_id,
                request=request.model_dump(mode="json"),
                response=dumped,
                status=str(dumped.get("status", "unknown")),
                extra={"source_reports": [r.model_dump(mode="json") for r in ctx.gateway.reports]},
            )
        return response

    def request_hash(self, request: Req) -> str:
        return content_hash(request.model_dump(mode="json"))

    def health(self) -> dict[str, Any]:
        s = self.settings
        return {
            "status": "ok",
            "product": self.product,
            "version": self.version,
            "schema_version": self.schema_version,
            "data_mode": s.data_mode.value,
            "inference_mode": s.inference_mode.value,
            "bedrock_model_id": s.bedrock_model_id,
            "aws_region": s.aws_region,
            "execution": "paper/testnet only; real-money execution is not implemented",
            "fixtures_present": (self.package_root / "fixtures").is_dir(),
        }


def extract_json_object(text: str) -> dict[str, Any] | None:
    """Return a JSON object embedded in ``text`` (whole text or a fenced block), else None."""
    stripped = text.strip()
    candidates = [stripped]
    match = _JSON_BLOCK.search(text)
    if match:
        candidates.insert(0, match.group(1))
    for candidate in candidates:
        if candidate.startswith("{") and candidate.endswith("}"):
            try:
                value = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
    return None
