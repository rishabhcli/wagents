"""Test utilities. Import only from tests.

``ScriptedProvider`` is the only mock model in the codebase. It exists so unit tests can
exercise the inference engine's validation, repair and failure paths in isolation. Product
code never constructs it; product demos and end-to-end tests use recorded real model outputs
(inference fixtures) instead.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from snowbank_core.config import DataMode, InferenceMode, Settings
from snowbank_core.errors import InferenceProviderError
from snowbank_core.inference.base import ProviderResponse
from snowbank_core.timeutil import FixedClock


def make_settings(tmp_path: Path, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "home": tmp_path / ".snowbank",
        "data_mode": DataMode.FIXTURE,
        "inference_mode": InferenceMode.FIXTURE,
        "bedrock_model_id": "us.anthropic.claude-opus-4-6-v1",
        "aws_region": "us-east-2",
        "http_max_retries": 0,
    }
    values.update(overrides)
    return Settings(**values)


def fixed_clock(iso: str) -> FixedClock:
    return FixedClock(datetime.fromisoformat(iso.replace("Z", "+00:00")))


class ScriptedProvider:
    """TEST-ONLY provider returning scripted JSON keyed by output schema title."""

    def __init__(
        self,
        responses: dict[str, Any] | Callable[[str, list[dict[str, Any]], dict[str, Any] | None], str],
        *,
        model_id: str = "scripted-test-model",
    ) -> None:
        self.model_id = model_id
        self._responses = responses
        self.calls: list[dict[str, Any]] = []

    def complete(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        json_schema: dict[str, Any] | None,
        max_tokens: int,
        thinking: bool,
    ) -> ProviderResponse:
        title = (json_schema or {}).get("title", "")
        self.calls.append({"title": title, "messages": messages, "system": system})
        if callable(self._responses):
            text = self._responses(title, messages, json_schema)
        else:
            value = self._responses[title]
            if isinstance(value, list):
                value = value[min(len(self.calls) - 1, len(value) - 1)] if value else {}
            text = value if isinstance(value, str) else json.dumps(value)
        return ProviderResponse(
            text=text,
            model_id=self.model_id,
            response_model=self.model_id,
            stop_reason="end_turn",
            input_tokens=10,
            output_tokens=10,
            latency_ms=1.0,
            attempts=1,
        )


class FailingProvider:
    """TEST-ONLY provider that always raises a given provider error kind."""

    def __init__(self, kind: str = "rate_limited", *, model_id: str = "failing-test-model") -> None:
        self.model_id = model_id
        self.kind = kind
        self.calls = 0

    def complete(self, **_: Any) -> ProviderResponse:
        self.calls += 1
        raise InferenceProviderError(f"simulated {self.kind}", kind=self.kind)


def mock_transport(routes: dict[str, Any]) -> httpx.MockTransport:
    """TEST-ONLY httpx transport: maps URL substrings to JSON bodies, status codes or exceptions."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        for fragment, outcome in routes.items():
            if fragment in url:
                if isinstance(outcome, Exception):
                    raise outcome
                if isinstance(outcome, tuple):
                    status, body = outcome
                    return (
                        httpx.Response(status, json=body)
                        if not isinstance(body, str)
                        else httpx.Response(status, text=body)
                    )
                if isinstance(outcome, str):
                    return httpx.Response(200, text=outcome)
                return httpx.Response(200, json=outcome)
        return httpx.Response(404, json={"error": f"no mock route for {url}"})

    return httpx.MockTransport(handler)


def iter_fixture_files(package_root: Path) -> Iterator[Path]:
    yield from sorted((package_root / "fixtures").rglob("*.json"))
