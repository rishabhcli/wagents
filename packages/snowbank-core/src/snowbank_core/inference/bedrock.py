"""Claude on Amazon Bedrock through the official Anthropic SDK (``AnthropicBedrock``).

Uses the ``bedrock-runtime`` InvokeModel endpoint, which serves Claude Opus 4.6. The SDK is
pinned below 2.0 because 2.x sends API version 2026-10-21, which Bedrock accepts only for
Claude 4.7 and later.

Retries are handled here (SDK retries disabled) so every attempt is logged and rate limits
honour ``Retry-After``.

With ``[[bedrock.lanes]]`` configured, the primary model is served from a pool of lanes (the same
model through several region/inference-profile routes, see :mod:`snowbank_core.inference.lanes`):
a shared limiter picks the lane with the most capacity, a throttle rests that lane for 60 s and the
call moves straight to the next free lane; exponential backoff happens only when every lane is
resting. Without lanes the provider behaves exactly as the single-route provider always has.
"""

from __future__ import annotations

import os
import random
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any

from snowbank_core.config import BedrockLane, Settings
from snowbank_core.errors import ConfigError, InferenceProviderError
from snowbank_core.inference.base import ProviderResponse
from snowbank_core.inference.lanes import (
    BROKEN_LANE_COOLDOWN_S,
    THROTTLE_COOLDOWN_S,
    LaneLimiter,
    LaneWaitTimeout,
    lanes_for_model,
)
from snowbank_core.logging import get_logger, log_event
from snowbank_core.redaction import redact_text
from snowbank_core.schemas import InferenceLane

_LOG = get_logger("inference.bedrock")
RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}
# Credential method names (SNOWBANK_BEDROCK_AUTH vocabulary) -> lane vocabulary (config/inference.toml).
LANE_AUTH_NAMES = {"profile": "profile", "bearer": "api_key", "default_chain": "default", "injected": "injected"}
_LANE_AUTH_ALLOWED = {"profile": {"profile", "default_chain"}, "api_key": {"bearer"}, "default": {"default_chain"}}
# Errors that mean "this credential method cannot use this lane": try the lane's next method.
LANE_AUTH_ERRORS = {"credentials", "authentication", "permission_denied"}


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


def lane_auth_methods(settings: Settings, lane: BedrockLane) -> list[str]:
    """Credential methods allowed for a lane, in the order to try them.

    A lane without ``auth`` follows the settings chain. ``profile`` means signed AWS credentials:
    the named profile, or the default chain (an EC2 instance role) where no profile is configured.
    """
    chain = auth_candidates(settings)
    if lane.auth is None:
        return chain
    if lane.auth == "profile" and not settings.aws_profile and settings.bedrock_auth == "auto":
        return ["default_chain"]
    allowed = _LANE_AUTH_ALLOWED[lane.auth]
    return [method for method in chain if method in allowed]


def build_bedrock_client(settings: Settings, auth: str | None = None, *, region: str | None = None) -> Any:
    """Construct an ``AnthropicBedrock`` client from settings, without exposing credentials."""
    from anthropic import AnthropicBedrock

    region = region or settings.aws_region
    if not region:
        raise ConfigError(
            "AWS region is not configured: set SNOWBANK_AWS_REGION (or AWS_REGION) "
            "or run `snowbank models discover --write`"
        )
    auth = auth or auth_candidates(settings)[0]
    bearer = settings.secret("AWS_BEARER_TOKEN_BEDROCK")
    common: dict[str, Any] = {
        "aws_region": region,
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


# One client per (region, credential method), built on first use and shared by every provider in
# the process (one engine is created per run; clients and their connection pools outlive it).
_CLIENTS: dict[tuple[str, str, str | None, float], Any] = {}
_CLIENTS_LOCK = threading.Lock()
# Per-lane index into lane_auth_methods(): advanced when a method fails with a credential error.
_LANE_AUTH_INDEX: dict[str, int] = {}


def cached_client(settings: Settings, region: str, method: str) -> Any:
    key = (region, method, settings.aws_profile, settings.inference_timeout_s)
    with _CLIENTS_LOCK:
        client = _CLIENTS.get(key)
        if client is None:
            client = build_bedrock_client(settings, auth=method, region=region)
            _CLIENTS[key] = client
        return client


def reset_lane_state() -> None:
    """Forget cached clients and per-lane credential choices (tests; after rotating credentials)."""
    with _CLIENTS_LOCK:
        _CLIENTS.clear()
        _LANE_AUTH_INDEX.clear()


def classify_error(exc: Exception) -> tuple[str, bool, str | None]:
    """Return (kind, retryable, retry_after) for an Anthropic SDK or botocore exception."""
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


class BedrockProvider:
    """LLMProvider backed by Claude on Bedrock: one route, or a pool of lanes for the same model."""

    def __init__(
        self,
        settings: Settings,
        *,
        model_id: str | None = None,
        client: Any = None,
        sleep: Any = time.sleep,
        max_backoff_s: float = 30.0,
        lanes: Sequence[BedrockLane] | None = None,
        limiter: LaneLimiter | None = None,
        client_factory: Callable[[str, str], Any] | None = None,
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
        # Lane pool: only for the model the lanes were recorded for, and never with an injected client.
        pool = tuple(lanes) if lanes is not None else lanes_for_model(settings, resolved)
        self._lanes: dict[str, BedrockLane] = {}
        if client is None:
            for lane in pool:
                if not lane_auth_methods(settings, lane):
                    log_event(_LOG, 30, "bedrock lane skipped: no allowed credential method", lane=lane.key)
                    continue
                self._lanes.setdefault(lane.key, lane)
        self._limiter = limiter
        self._client_factory = client_factory
        self._auth_chain: list[str] = [] if client is not None or self._lanes else auth_candidates(settings)
        self._auth_index = 0
        self.auth_method = "injected" if client is not None else ""
        if client is not None:
            self._client = client
        elif self._lanes:
            self._client = None
            if self._limiter is None:
                self._limiter = LaneLimiter.for_settings(settings)
            self.auth_method = "lanes"
        else:
            self._client = self._first_working_client()

    @property
    def lanes(self) -> tuple[BedrockLane, ...]:
        """The lanes this provider rotates over (empty: the single default route)."""
        return tuple(self._lanes.values())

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
        return classify_error(exc)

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
        started = time.perf_counter()
        if self._lanes:
            message, attempts, lane = self._send_pooled(kwargs)
        else:
            message, attempts, lane = self._send_single(kwargs)
        latency_ms = (time.perf_counter() - started) * 1000
        stop_reason = getattr(message, "stop_reason", None)
        text = "".join(
            getattr(block, "text", "") for block in message.content if getattr(block, "type", None) == "text"
        )
        usage = getattr(message, "usage", None)
        if stop_reason == "refusal":
            raise InferenceProviderError("model declined the request (stop_reason=refusal)", kind="refusal", lane=lane)
        if stop_reason == "max_tokens":
            raise InferenceProviderError(
                f"output truncated at max_tokens={max_tokens}", kind="truncated", retryable=True, lane=lane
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
            lane=lane,
        )

    # -- single route (no lanes configured): unchanged behaviour -----------------------------------
    def _single_lane(self) -> InferenceLane:
        return InferenceLane(
            region=self.settings.aws_region or "default",
            model_id=self.model_id,
            auth=LANE_AUTH_NAMES.get(self.auth_method, self.auth_method) or None,
        )

    def _send_single(self, kwargs: dict[str, Any]) -> tuple[Any, int, InferenceLane]:
        attempts = 0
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
                    f"Bedrock {kind} after {attempts} attempt(s): {detail}",
                    kind=kind,
                    retryable=retryable,
                    lane=self._single_lane(),
                ) from exc
            return message, attempts, self._single_lane()

    # -- lane pool ---------------------------------------------------------------------------------
    def _lane_client(self, lane: BedrockLane, method: str) -> Any:
        if self._client_factory is not None:
            return self._client_factory(lane.region, method)
        return cached_client(self.settings, lane.region, method)

    def _send_pooled(self, kwargs: dict[str, Any]) -> tuple[Any, int, InferenceLane]:
        """Send on the best lane; rotate on throttles; back off only when every lane is resting."""
        limiter = self._limiter
        assert limiter is not None
        settings = self.settings
        max_retries = max(0, settings.inference_max_retries)
        methods_per_lane = {key: lane_auth_methods(settings, lane) for key, lane in self._lanes.items()}
        budget = (max_retries + 1) * (sum(len(m) for m in methods_per_lane.values()) + 1)
        attempts = retries = 0
        skip: set[str] = set()  # lanes no credential method could use during this call
        include_cooling = False
        retry_after: str | None = None
        last_kind, last_detail = "rate_limited", ""
        last_lane: InferenceLane | None = None
        while True:
            usable = [key for key in self._lanes if key not in skip]
            if not usable or attempts >= budget:
                raise InferenceProviderError(
                    f"Bedrock {last_kind} after {attempts} attempt(s) on {len(self._lanes)} lane(s): {last_detail}",
                    kind=last_kind,
                    retryable=last_kind == "rate_limited",
                    lane=last_lane,
                )
            try:
                key = limiter.acquire(usable, include_cooling=include_cooling, timeout=settings.bedrock_lane_wait_s)
            except LaneWaitTimeout as exc:
                raise InferenceProviderError(
                    f"Bedrock rate_limited (local lane limiter): {exc}",
                    kind="rate_limited",
                    retryable=True,
                    lane=last_lane,
                ) from exc
            if key is None:
                # Every usable lane is resting. Throttles justify a backoff; lanes resting after
                # credential/access errors do not (a backoff would not fix them).
                resting = limiter.status(usable)
                if any(s.cooldown_reason is None for s in resting):
                    continue  # a rest just ended
                if not any(s.cooldown_reason == "throttled" for s in resting):
                    reason = resting[0].cooldown_reason or "unavailable"
                    raise InferenceProviderError(
                        f"Bedrock {reason}: every lane is resting after errors "
                        f"({', '.join(f'{s.lane}: {s.cooldown_reason}' for s in resting)})",
                        kind=reason,
                        retryable=False,
                        lane=last_lane,
                    )
                if retries >= max_retries:
                    raise InferenceProviderError(
                        f"Bedrock rate_limited after {attempts} attempt(s): all {len(usable)} lane(s) are throttled",
                        kind="rate_limited",
                        retryable=True,
                        lane=last_lane,
                    )
                retries += 1
                delay = self._backoff(retries, retry_after)
                log_event(
                    _LOG,
                    30,
                    "bedrock lanes all throttled; backing off",
                    model=self.model_id,
                    lanes=len(usable),
                    retry=retries,
                    delay_s=round(delay, 2),
                )
                self._sleep(delay)
                include_cooling = True
                continue
            after_backoff, include_cooling = include_cooling, False
            lane = self._lanes[key]
            methods = methods_per_lane[key]
            index = _LANE_AUTH_INDEX.get(key, 0) % len(methods)
            method = methods[index]
            last_lane = InferenceLane(region=lane.region, model_id=lane.model_id, auth=LANE_AUTH_NAMES[method])
            attempts += 1
            try:
                message = self._lane_client(lane, method).messages.create(**{**kwargs, "model": lane.model_id})
            except Exception as exc:
                if isinstance(exc, ConfigError):  # this credential method is not set up here
                    kind, retryable, lane_retry_after, detail = "credentials", False, None, exc.message
                else:
                    kind, retryable, lane_retry_after = self._classify(exc)
                    detail = redact_text(str(exc))[:400]
                last_kind, last_detail = kind, detail
                if kind == "rate_limited":
                    limiter.cooldown(key, THROTTLE_COOLDOWN_S, "throttled")
                    retry_after = lane_retry_after or retry_after
                    log_event(_LOG, 30, "bedrock lane throttled; rotating", lane=key, attempt=attempts)
                    continue
                if kind in LANE_AUTH_ERRORS and index + 1 < len(methods):
                    _LANE_AUTH_INDEX[key] = index + 1
                    log_event(
                        _LOG,
                        30,
                        "bedrock lane credential fallback",
                        lane=key,
                        from_method=method,
                        to_method=methods[index + 1],
                        reason=detail[:200],
                    )
                    continue
                if kind in LANE_AUTH_ERRORS or kind == "model_not_found":
                    _LANE_AUTH_INDEX.pop(key, None)  # start from the first method after the rest
                    limiter.cooldown(key, BROKEN_LANE_COOLDOWN_S, kind)
                    skip.add(key)
                    log_event(_LOG, 30, "bedrock lane unusable; resting it", lane=key, kind=kind, error=detail[:200])
                    continue
                if retryable and retries < max_retries:
                    retries += 1
                    delay = self._backoff(retries, lane_retry_after)
                    log_event(
                        _LOG,
                        30,
                        "bedrock retry",
                        model=self.model_id,
                        lane=key,
                        kind=kind,
                        attempt=attempts,
                        delay_s=round(delay, 2),
                        error=detail,
                    )
                    self._sleep(delay)
                    continue
                raise InferenceProviderError(
                    f"Bedrock {kind} after {attempts} attempt(s) (lane {key}): {detail}",
                    kind=kind,
                    retryable=retryable,
                    lane=last_lane,
                ) from exc
            if after_backoff:
                limiter.clear_cooldown(key)  # the lane answered: let every process use it again
            return message, attempts, last_lane
