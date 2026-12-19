"""ASI:One chat-completions provider (OpenAI-compatible API at api.asi1.ai).

Selected with ``SNOWBANK_INFERENCE_PROVIDER=asi1``; needs ``ASI1_API_KEY``. Same contract as the Bedrock
provider: one JSON object matching the task schema, errors raised as InferenceProviderError.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

import httpx

from snowbank_core.errors import ConfigError, InferenceProviderError
from snowbank_core.inference.base import ProviderResponse
from snowbank_core.schemas import InferenceLane

ASI1_URL = "https://api.asi1.ai/v1/chat/completions"
DEFAULT_MODEL = "asi1"


def asi1_selected() -> bool:
    return os.environ.get("SNOWBANK_INFERENCE_PROVIDER", "").strip().lower() == "asi1"


class Asi1Provider:
    def __init__(self, *, model_id: str | None = None, timeout: float = 120.0) -> None:
        key = os.environ.get("ASI1_API_KEY", "").strip()
        if not key:
            raise ConfigError("ASI1_API_KEY is not set (needed for SNOWBANK_INFERENCE_PROVIDER=asi1)")
        self._key = key
        self.model_id = os.environ.get("SNOWBANK_ASI1_MODEL", "").strip() or DEFAULT_MODEL
        self._timeout = timeout
        self._lane = InferenceLane(region="asi1", model_id=self.model_id, auth="api_key")

    def complete(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        json_schema: dict[str, Any] | None,
        max_tokens: int,
        thinking: bool,
    ) -> ProviderResponse:
        body: dict[str, Any] = {
            "model": self.model_id,
            "messages": [{"role": "system", "content": system}, *messages],
            "max_tokens": min(max_tokens, 16000),
            "temperature": 0,
        }
        if json_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "output", "strict": True, "schema": json_schema},
            }
        started = time.perf_counter()
        last: str = ""
        for attempt in range(1, 4):
            try:
                resp = httpx.post(
                    ASI1_URL,
                    json=body,
                    headers={"Authorization": f"Bearer {self._key}"},
                    timeout=self._timeout,
                )
            except httpx.HTTPError as exc:
                last = f"{type(exc).__name__}: {exc}"
                time.sleep(attempt)
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                last = f"HTTP {resp.status_code}: {resp.text[:200]}"
                time.sleep(attempt * 2)
                continue
            if resp.status_code >= 400:
                raise InferenceProviderError(
                    f"ASI:One HTTP {resp.status_code}: {resp.text[:300]}", kind="bad_request", lane=self._lane
                )
            data = resp.json()
            choice = (data.get("choices") or [{}])[0]
            text = (choice.get("message") or {}).get("content") or ""
            text = _strip_fences(text)
            finish = choice.get("finish_reason")
            if finish == "length":
                # ASI:One's JSON mode can pad a finished object with whitespace until the token limit.
                # Accept the output when it already parses as one complete JSON value.
                try:
                    json.loads(text)
                except ValueError:
                    raise InferenceProviderError(
                        f"output truncated at max_tokens={max_tokens} (tail {text[-60:]!r})",
                        kind="truncated",
                        retryable=True,
                        lane=self._lane,
                    ) from None
            usage = data.get("usage") or {}
            return ProviderResponse(
                text=text,
                model_id=self.model_id,
                response_model=data.get("model"),
                stop_reason=finish,
                input_tokens=usage.get("prompt_tokens"),
                output_tokens=usage.get("completion_tokens"),
                latency_ms=(time.perf_counter() - started) * 1000,
                attempts=attempt,
                request_id=data.get("id"),
                raw_usage={k: v for k, v in usage.items() if isinstance(v, int)},
                lane=self._lane,
            )
        raise InferenceProviderError(f"ASI:One failed after 3 attempts: {last}", kind="unavailable", lane=self._lane)


def _strip_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else t[3:]
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    return t.strip()
