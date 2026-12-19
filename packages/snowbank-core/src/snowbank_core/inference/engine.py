"""Inference engine: mode routing, caching, recorded fixtures, schema validation and repair.

Routing by ``SNOWBANK_INFERENCE_MODE``:

=========  ===========================================================================
live       call the model; on failure the result is ``unavailable``
auto       local cache -> live model -> recorded fixture -> ``unavailable``
cached     local cache only
fixture    recorded fixtures only (deterministic; what tests and offline demos use)
off        always ``unavailable`` (products fall back to deterministic output)
=========  ===========================================================================

Fixtures are *recordings of real model outputs* (``SNOWBANK_RECORD_FIXTURES=1`` during a live
run). They are labelled ``fixture`` with the original model id and capture time, never ``live``.
The engine never fabricates an output: when no path works it returns ``output=None``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from snowbank_core.cache import DiskCache
from snowbank_core.config import InferenceMode, Settings
from snowbank_core.errors import ConfigError, InferenceOutputInvalid, InferenceProviderError
from snowbank_core.hashing import sha256_hex
from snowbank_core.inference.base import InferenceResult, InferenceTask, LLMProvider, ProviderResponse
from snowbank_core.logging import JsonLinesWriter, content_view, get_logger, log_event
from snowbank_core.schemas import InferenceCallRecord, InferenceLane, InferenceSource, InferenceSummary
from snowbank_core.sources import atomic_write_text
from snowbank_core.timeutil import Clock, SystemClock, parse_timestamp

T = TypeVar("T", bound=BaseModel)
_LOG = get_logger("inference")


class InferenceFixtureStore:
    """Recorded model outputs, committed with each product under fixtures/inference/."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, task_name: str, input_sha: str) -> Path:
        return self.root / task_name / f"{input_sha[:24]}.json"

    def load(self, task_name: str, input_sha: str) -> dict[str, Any] | None:
        path = self.path(task_name, input_sha)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict) or data.get("input_sha256") != input_sha:
            return None
        return data

    def save(self, record: dict[str, Any]) -> Path:
        path = self.path(record["task"], record["input_sha256"])
        atomic_write_text(path, json.dumps(record, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        return path


def _validation_summary(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors(include_url=False)[:12]:
        loc = ".".join(str(p) for p in err.get("loc", ()))
        parts.append(f"{loc or '<root>'}: {err.get('msg')}")
    return "; ".join(parts)


class InferenceEngine:
    """Executes :class:`InferenceTask` objects and records every call for audit."""

    def __init__(
        self,
        settings: Settings,
        *,
        fixture_dir: Path | None,
        provider_factory: Callable[[str | None], LLMProvider] | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.settings = settings
        self.clock = clock or SystemClock()
        self.cache = DiskCache(settings.cache_dir / "inference")
        self.fixtures = InferenceFixtureStore(fixture_dir) if fixture_dir is not None else None
        self._provider_factory = provider_factory
        self._providers: dict[str, LLMProvider] = {}
        self._provider_error: str | None = None
        self.calls: list[InferenceCallRecord] = []
        self._writer = JsonLinesWriter(settings.log_dir / "inference.jsonl")

    # -- provider management -------------------------------------------------------------------
    @property
    def model_id(self) -> str | None:
        return self.settings.bedrock_model_id

    def _provider(self, model_id: str | None) -> LLMProvider | None:
        key = model_id or self.settings.bedrock_model_id or "<default>"
        if key in self._providers:
            return self._providers[key]
        try:
            from snowbank_core.inference.asi1 import Asi1Provider, asi1_selected

            if self._provider_factory is not None:
                provider = self._provider_factory(model_id)
            elif asi1_selected():
                provider = Asi1Provider(model_id=model_id)
            else:
                from snowbank_core.inference.bedrock import BedrockProvider

                provider = BedrockProvider(self.settings, model_id=model_id)
        except ConfigError as exc:
            self._provider_error = exc.message
            return None
        except Exception as exc:  # SDK import/credential construction problems
            self._provider_error = f"{type(exc).__name__}: {exc}"
            return None
        self._providers[key] = provider
        return provider

    def summary(self) -> InferenceSummary:
        return InferenceSummary(
            configured_mode=self.settings.inference_mode.value,
            model_id=self.settings.bedrock_model_id,
            calls=list(self.calls),
        )

    # -- public API -------------------------------------------------------------------------
    def run(self, task: InferenceTask[T]) -> InferenceResult[T]:
        input_sha = task.input_sha256()
        mode = self.settings.inference_mode
        cache_key = self._cache_key(task, input_sha, self.settings.bedrock_model_id)
        notes: list[str] = []

        if mode is InferenceMode.OFF:
            return self._unavailable(task, input_sha, cache_key, "inference disabled (SNOWBANK_INFERENCE_MODE=off)")

        if mode is InferenceMode.FIXTURE:
            hit = self._from_fixture(task, input_sha)
            return hit or self._unavailable(
                task,
                input_sha,
                cache_key,
                "no recorded fixture for this exact input (inference mode: fixture)",
            )

        if mode in (InferenceMode.AUTO, InferenceMode.CACHED):
            cached = self._from_cache(task, input_sha, cache_key)
            if cached is not None:
                return cached
            if mode is InferenceMode.CACHED:
                return self._unavailable(task, input_sha, cache_key, "no cached output (inference mode: cached)")

        # live or auto
        live_error = None
        for model_id in self._model_chain():
            provider = self._provider(model_id)
            if provider is None:
                live_error = f"provider not configured: {self._provider_error}"
                break
            try:
                return self._live_call(task, provider, input_sha)
            except InferenceProviderError as exc:
                live_error = exc.message
                notes.append(f"{provider.model_id}: {exc.kind}")
                if exc.kind not in {"model_not_found", "permission_denied"}:
                    break  # only model-access errors justify trying a fallback model
            except InferenceOutputInvalid as exc:
                live_error = exc.message
                break

        if mode is InferenceMode.AUTO:
            hit = self._from_fixture(task, input_sha, fallback_note=live_error)
            if hit is not None:
                return hit
        return self._unavailable(task, input_sha, cache_key, live_error or "live inference failed")

    # -- internals ------------------------------------------------------------------------
    def _model_chain(self) -> list[str | None]:
        chain: list[str | None] = [self.settings.bedrock_model_id]
        chain.extend(m for m in self.settings.bedrock_fallback_model_ids if m != self.settings.bedrock_model_id)
        return chain

    @staticmethod
    def _cache_key(task: InferenceTask[Any], input_sha: str, model_id: str | None) -> str:
        return sha256_hex(f"{model_id}|{task.name}|{task.prompt_version}|{input_sha}|{task.snapshot_id}")[:40]

    def _validate(self, task: InferenceTask[T], payload: Any) -> T | None:
        try:
            if isinstance(payload, str):
                return task.output_model.model_validate_json(payload)
            return task.output_model.model_validate(payload)
        except ValidationError:
            return None

    def _from_cache(self, task: InferenceTask[T], input_sha: str, cache_key: str) -> InferenceResult[T] | None:
        entry = self.cache.get(cache_key)
        if entry is None:
            return None
        output = self._validate(task, entry.get("output"))
        if output is None:
            return None
        if self.settings.record_fixtures and self.fixtures is not None:
            # A recording run must persist outputs even when an identical live call is cached.
            self.fixtures.save({k: v for k, v in entry.items() if not k.startswith("_")})
        record = InferenceCallRecord(
            task=task.name,
            prompt_version=task.prompt_version,
            source=InferenceSource.CACHED,
            model_id=entry.get("model_id"),
            input_sha256=input_sha,
            cache_key=cache_key,
            recorded_at=parse_timestamp(entry.get("recorded_at")),
            input_tokens=entry.get("input_tokens"),
            output_tokens=entry.get("output_tokens"),
        )
        return self._finish(task, output, record)

    def _from_fixture(
        self, task: InferenceTask[T], input_sha: str, fallback_note: str | None = None
    ) -> InferenceResult[T] | None:
        if self.fixtures is None:
            return None
        entry = self.fixtures.load(task.name, input_sha)
        if entry is None:
            return None
        output = self._validate(task, entry.get("output"))
        if output is None:
            return None
        record = InferenceCallRecord(
            task=task.name,
            prompt_version=task.prompt_version,
            source=InferenceSource.FIXTURE,
            model_id=entry.get("model_id"),
            input_sha256=input_sha,
            recorded_at=parse_timestamp(entry.get("recorded_at")),
            input_tokens=entry.get("input_tokens"),
            output_tokens=entry.get("output_tokens"),
            error=f"live inference unavailable, replayed recorded output: {fallback_note}" if fallback_note else None,
        )
        return self._finish(task, output, record)

    def _live_call(self, task: InferenceTask[T], provider: LLMProvider, input_sha: str) -> InferenceResult[T]:
        from anthropic import transform_schema

        schema = transform_schema(task.output_model)
        messages: list[dict[str, Any]] = [{"role": "user", "content": task.user_message()}]
        max_tokens = task.max_tokens
        attempts = 0
        repaired = False
        total_in = total_out = 0
        latency = 0.0
        response: ProviderResponse | None = None
        output: T | None = None
        last_error = ""
        for round_no in range(3):
            try:
                response = provider.complete(
                    system=task.system,
                    messages=messages,
                    json_schema=schema,
                    max_tokens=max_tokens,
                    thinking=task.thinking,
                )
            except InferenceProviderError as exc:
                self._log_call(task, provider.model_id, input_sha, None, error=exc.message, lane=exc.lane)
                if exc.kind == "truncated" and max_tokens < 32000 and round_no < 2:
                    max_tokens = min(32000, max_tokens * 2)
                    continue
                raise
            attempts += response.attempts
            total_in += response.input_tokens or 0
            total_out += response.output_tokens or 0
            latency += response.latency_ms
            self._log_call(task, provider.model_id, input_sha, response, lane=response.lane)
            try:
                output = task.output_model.model_validate_json(response.text)
                break
            except ValidationError as exc:
                last_error = _validation_summary(exc)
                if round_no >= 1:
                    break
                repaired = True
                messages = [
                    *messages,
                    {"role": "assistant", "content": response.text},
                    {
                        "role": "user",
                        "content": (
                            "Your JSON failed validation with these errors: "
                            f"{last_error}. Return the corrected JSON object only, keeping every "
                            "value grounded in the original input."
                        ),
                    },
                ]
        if output is None or response is None:
            raise InferenceOutputInvalid(f"{task.name}: model output failed schema validation: {last_error}")

        recorded_at = self.clock.now()
        # The cache key ignores the lane: every lane serves the same model, so the answer is the same.
        cache_key = self._cache_key(task, input_sha, self.settings.bedrock_model_id)
        stored = {
            "task": task.name,
            "prompt_version": task.prompt_version,
            "model_id": provider.model_id,
            "response_model": response.response_model,
            "input_sha256": input_sha,
            "snapshot_id": task.snapshot_id,
            "recorded_at": recorded_at.isoformat(),
            "input_tokens": total_in,
            "output_tokens": total_out,
            "output": output.model_dump(mode="json"),
        }
        self.cache.put(cache_key, stored)
        if self.settings.record_fixtures and self.fixtures is not None:
            self.fixtures.save(stored)
        record = InferenceCallRecord(
            task=task.name,
            prompt_version=task.prompt_version,
            source=InferenceSource.LIVE,
            model_id=provider.model_id,
            input_sha256=input_sha,
            cache_key=cache_key,
            recorded_at=recorded_at,
            latency_ms=round(latency, 1),
            input_tokens=total_in,
            output_tokens=total_out,
            attempts=attempts,
            repaired=repaired,
            lane=response.lane,
        )
        return self._finish(task, output, record)

    def _unavailable(self, task: InferenceTask[T], input_sha: str, cache_key: str, error: str) -> InferenceResult[T]:
        record = InferenceCallRecord(
            task=task.name,
            prompt_version=task.prompt_version,
            source=InferenceSource.UNAVAILABLE,
            model_id=self.settings.bedrock_model_id,
            input_sha256=input_sha,
            cache_key=cache_key,
            error=error,
        )
        log_event(_LOG, 30, "inference unavailable", task=task.name, error=error)
        return self._finish(task, None, record)

    def _finish(self, task: InferenceTask[T], output: T | None, record: InferenceCallRecord) -> InferenceResult[T]:
        self.calls.append(record)
        return InferenceResult(output=output, record=record)

    def _log_call(
        self,
        task: InferenceTask[Any],
        model_id: str,
        input_sha: str,
        response: ProviderResponse | None,
        *,
        error: str | None = None,
        lane: InferenceLane | None = None,
    ) -> None:
        policy = self.settings.log_content
        entry: dict[str, Any] = {
            "ts": self.clock.now().isoformat(),
            "task": task.name,
            "prompt_version": task.prompt_version,
            "model_id": model_id,
            "input_sha256": input_sha,
            "snapshot_id": task.snapshot_id,
            "request": content_view(task.system + "\n\n" + task.user_message(), policy),
        }
        if response is not None:
            entry.update(
                {
                    "response": content_view(response.text, policy),
                    "response_model": response.response_model,
                    "stop_reason": response.stop_reason,
                    "input_tokens": response.input_tokens,
                    "output_tokens": response.output_tokens,
                    "latency_ms": round(response.latency_ms, 1),
                    "attempts": response.attempts,
                    "request_id": response.request_id,
                }
            )
        if lane is not None:
            entry["lane"] = lane.model_dump(mode="json")
        if error:
            entry["error"] = error
        self._writer.write(entry)


def describe_record(record: InferenceCallRecord) -> str:
    when = record.recorded_at.isoformat() if isinstance(record.recorded_at, datetime) else "n/a"
    lane = f"; lane={record.lane.label}" if record.lane is not None else ""
    return f"{record.task} [{record.source.value}; model={record.model_id}{lane}; recorded={when}]"
