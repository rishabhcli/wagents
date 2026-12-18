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
from snowbank_core.config import Settings, load_settings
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

    def request_from_text(self, text: str) -> Req:
        """Build a request from chat text. Default: JSON object (raw or fenced) only."""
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
        return self.parse_request(payload)

    # -- shared behaviour -----------------------------------------------------------------------
    def parse_request(self, payload: Any) -> Req:
        request: Req = parse_model(self.request_model, payload)  # type: ignore[assignment]
        issues = self.validate_semantics(request)
        if issues:
            raise RequestValidationError(issues)
        return request

    def new_context(self, request_id: str | None = None) -> RunContext:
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
        )

    def run(self, payload: Req | dict[str, Any] | str | bytes, *, request_id: str | None = None) -> Resp:
        request = payload if isinstance(payload, self.request_model) else self.parse_request(payload)
        ctx = self.new_context(request_id)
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
