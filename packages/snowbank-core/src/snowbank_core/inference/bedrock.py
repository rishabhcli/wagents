"""Claude on Amazon Bedrock through the official Anthropic SDK (``AnthropicBedrock``).

Uses the ``bedrock-runtime`` InvokeModel endpoint, which serves Claude Opus 4.6. The SDK is
pinned below 2.0 because 2.x sends API version 2026-10-21, which Bedrock accepts only for
Claude 4.7 and later.

Retries are handled here (SDK retries disabled) so every attempt is logged and rate limits
honour ``Retry-After``.
"""

from __future__ import annotations

import os
import random
import time
from typing import Any

from snowbank_core.config import Settings
from snowbank_core.errors import ConfigError, InferenceProviderError
from snowbank_core.inference.base import ProviderResponse
from snowbank_core.logging import get_logger, log_event
from snowbank_core.redaction import redact_text

_LOG = get_logger("inference.bedrock")
RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


def auth_candidates(settings: Settings) -> list[str]:
    """Credential methods to try, in order. Explicit settings pin one; ``auto`` walks the chain
    profile -> Bedrock API key -> default AWS chain, so an expired SSO/login session falls back."""
    if settings.bedrock_auth != "auto":
        return [settings.bedrock_auth]
    chain: list[str] = []
    if settings.aws_profile:
        chain.append("profile")
    if settings.secret("AWS_BEARER_TOKEN_BEDROCK") is not None:
        chain.append("bearer")
    chain.append("default_chain")
    return chain


def build_bedrock_client(settings: Settings, auth: str | None = None) -> Any:
    """Construct an ``AnthropicBedrock`` client from settings, without exposing credentials."""
    from anthropic import AnthropicBedrock

    if not settings.aws_region:
        raise ConfigError(
            "AWS region is not configured: set SNOWBANK_AWS_REGION (or AWS_REGION) "
            "or run `snowbank models discover --write`"
        )
    auth = auth or auth_candidates(settings)[0]
    bearer = settings.secret("AWS_BEARER_TOKEN_BEDROCK")
    common: dict[str, Any] = {
        "aws_region": settings.aws_region,
        "timeout": settings.inference_timeout_s,
        "max_retries": 0,
    }
    if auth == "bearer":
        if bearer is None:
            raise ConfigError("SNOWBANK_BEDROCK_AUTH=bearer but AWS_BEARER_TOKEN_BEDROCK is not set")
        return AnthropicBedrock(api_key=bearer.get_secret_value(), **common)
    if auth == "profile":
        if not settings.aws_profile:
            raise ConfigError("SNOWBANK_BEDROCK_AUTH=profile but no AWS profile is configured")
        if os.environ.get("AWS_BEARER_TOKEN_BEDROCK"):
            raise ConfigError(
                "both an AWS profile and AWS_BEARER_TOKEN_BEDROCK are set; unset one or set "
                "SNOWBANK_BEDROCK_AUTH=bearer explicitly"
            )
        return AnthropicBedrock(aws_profile=settings.aws_profile, **common)
    if auth == "default_chain":
        return AnthropicBedrock(**common)
    raise ConfigError(f"unknown SNOWBANK_BEDROCK_AUTH value: {auth}")


class BedrockProvider:
    """LLMProvider backed by Claude on Bedrock."""

    def __init__(
        self,
        settings: Settings,
        *,
        model_id: str | None = None,
        client: Any = None,
        sleep: Any = time.sleep,
        max_backoff_s: float = 30.0,
    ) -> None:
        resolved = model_id or settings.bedrock_model_id
        if not resolved:
            raise ConfigError(
                "no Bedrock model configured: set SNOWBANK_BEDROCK_MODEL_ID or run `snowbank models discover --write`"
            )
        self.model_id: str = resolved
        self.settings = settings
        self._sleep = sleep
        self._max_backoff_s = max_backoff_s
        self._auth_chain: list[str] = [] if client is not None else auth_candidates(settings)
        self._auth_index = 0
        self.auth_method = "injected" if client is not None else ""
        if client is not None:
            self._client = client
        else:
            self._client = self._first_working_client()

    def _first_working_client(self) -> Any:
        last: ConfigError | None = None
        while self._auth_index < len(self._auth_chain):
            method = self._auth_chain[self._auth_index]
            try:
                client = build_bedrock_client(self.settings, auth=method)
            except ConfigError as exc:
                last = exc
                self._auth_index += 1
                continue
            self.auth_method = method
            return client
        raise last or ConfigError("no Bedrock credential method is available")

    def _advance_auth(self, reason: str) -> bool:
        """Switch to the next credential method after a credential failure."""
        if not self._auth_chain or self._auth_index + 1 >= len(self._auth_chain):
            return False
        previous = self.auth_method
        self._auth_index += 1
        try:
            self._client = self._first_working_client()
        except ConfigError:
            return False
        log_event(
            _LOG,
            30,
            "bedrock credential fallback",
            model=self.model_id,
            from_method=previous,
            to_method=self.auth_method,
            reason=reason[:200],
        )
        return True

    def _classify(self, exc: Exception) -> tuple[str, bool, str | None]:
        """Return (kind, retryable, retry_after) for an SDK or botocore exception."""
        import anthropic

        retry_after: str | None = None
        if isinstance(exc, anthropic.APITimeoutError):
            return "timeout", True, None
        if isinstance(exc, anthropic.APIConnectionError):
            return "connection", True, None
        if isinstance(exc, anthropic.RateLimitError):
            retry_after = exc.response.headers.get("retry-after") if exc.response is not None else None
            return "rate_limited", True, retry_after
        if isinstance(exc, anthropic.AuthenticationError):
            return "authentication", False, None
        if isinstance(exc, anthropic.PermissionDeniedError):
            return "permission_denied", False, None
        if isinstance(exc, anthropic.NotFoundError):
            return "model_not_found", False, None
        if isinstance(exc, anthropic.BadRequestError):
            return "bad_request", False, None
        if isinstance(exc, anthropic.APIStatusError):
            status = exc.status_code
            retry_after = exc.response.headers.get("retry-after") if exc.response is not None else None
            return f"http_{status}", status in RETRYABLE_STATUS, retry_after
        try:
            from botocore.exceptions import BotoCoreError, ClientError
        except ImportError:  # pragma: no cover - botocore is a dependency
            BotoCoreError = ClientError = ()  # type: ignore[assignment,misc]
        if isinstance(exc, BotoCoreError | ClientError):
            return "credentials", False, None
        return type(exc).__name__, False, None

    def _backoff(self, attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(float(retry_after), self._max_backoff_s)
            except ValueError:
                pass
        base = min(self._max_backoff_s, 1.5 * (2 ** (attempt - 1)))
        return base * (0.5 + random.random() / 2)

    def complete(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        json_schema: dict[str, Any] | None,
        max_tokens: int,
        thinking: bool,
    ) -> ProviderResponse:
        kwargs: dict[str, Any] = {
            "model": self.model_id,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
        }
        if json_schema is not None:
            kwargs["output_config"] = {"format": {"type": "json_schema", "schema": json_schema}}
        if thinking:
            kwargs["thinking"] = {"type": "adaptive"}
        attempts = 0
        started = time.perf_counter()
        max_attempts = max(1, self.settings.inference_max_retries + 1)
        while True:
            attempts += 1
            try:
                message = self._client.messages.create(**kwargs)
            except Exception as exc:
                kind, retryable, retry_after = self._classify(exc)
                detail = redact_text(str(exc))[:400]
                if kind in {"credentials", "authentication"} and self._advance_auth(detail):
                    continue
                if retryable and attempts < max_attempts:
                    delay = self._backoff(attempts, retry_after)
                    log_event(
                        _LOG,
                        30,
                        "bedrock retry",
                        model=self.model_id,
                        kind=kind,
                        attempt=attempts,
                        delay_s=round(delay, 2),
                        error=detail,
                    )
                    self._sleep(delay)
                    continue
                raise InferenceProviderError(
                    f"Bedrock {kind} after {attempts} attempt(s): {detail}", kind=kind, retryable=retryable
                ) from exc
            break
        latency_ms = (time.perf_counter() - started) * 1000
        stop_reason = getattr(message, "stop_reason", None)
        text = "".join(
            getattr(block, "text", "") for block in message.content if getattr(block, "type", None) == "text"
        )
        usage = getattr(message, "usage", None)
        if stop_reason == "refusal":
            raise InferenceProviderError("model declined the request (stop_reason=refusal)", kind="refusal")
        if stop_reason == "max_tokens":
            raise InferenceProviderError(
                f"output truncated at max_tokens={max_tokens}", kind="truncated", retryable=True
            )
        return ProviderResponse(
            text=text,
            model_id=self.model_id,
            response_model=getattr(message, "model", None),
            stop_reason=stop_reason,
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
            latency_ms=latency_ms,
            attempts=attempts,
            request_id=getattr(message, "_request_id", None),
            raw_usage=usage.model_dump() if usage is not None and hasattr(usage, "model_dump") else {},
        )
