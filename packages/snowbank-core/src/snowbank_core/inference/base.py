"""Inference task/result types and the provider protocol."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Generic, Protocol, TypeVar

from pydantic import BaseModel

from snowbank_core.hashing import content_hash
from snowbank_core.schemas import InferenceCallRecord, InferenceLane, InferenceSource

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class InferenceTask(Generic[T]):
    """One language task with a strict output schema.

    The hash of (name, prompt_version, system, instructions, input, output schema) keys both the
    local cache and recorded fixtures, so editing a prompt can never replay a stale output.
    """

    name: str
    prompt_version: str
    system: str
    instructions: str
    input: Mapping[str, Any]
    output_model: type[T]
    max_tokens: int = 4096
    snapshot_id: str | None = None
    thinking: bool = False

    def output_schema(self) -> dict[str, Any]:
        return self.output_model.model_json_schema()

    def input_sha256(self) -> str:
        return content_hash(
            {
                "name": self.name,
                "prompt_version": self.prompt_version,
                "system": self.system,
                "instructions": self.instructions,
                "input": self.input,
                "schema": self.output_schema(),
            }
        )

    def user_message(self) -> str:
        payload = json.dumps(self.input, indent=1, sort_keys=True, ensure_ascii=False, default=str)
        return (
            f"<instructions>\n{self.instructions.strip()}\n</instructions>\n\n"
            f"<input>\n{payload}\n</input>\n\n"
            "Respond with a single JSON object that matches the required schema. "
            "Use only information present in <input>. When the input does not support a field, "
            "use null or an empty list and say so in the designated notes field instead of guessing."
        )


@dataclass
class InferenceResult(Generic[T]):
    output: T | None
    record: InferenceCallRecord

    @property
    def source(self) -> InferenceSource:
        return self.record.source

    @property
    def ok(self) -> bool:
        return self.output is not None


@dataclass(frozen=True)
class ProviderResponse:
    text: str
    model_id: str
    response_model: str | None
    stop_reason: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float
    attempts: int
    request_id: str | None = None
    raw_usage: dict[str, Any] = field(default_factory=dict)
    lane: InferenceLane | None = None


class LLMProvider(Protocol):
    """A model backend. Implementations raise InferenceProviderError on failure."""

    model_id: str

    def complete(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        json_schema: dict[str, Any] | None,
        max_tokens: int,
        thinking: bool,
    ) -> ProviderResponse: ...
