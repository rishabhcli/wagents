"""HTTP client for source adapters: timeouts, bounded retries with jittered backoff,
``Retry-After`` handling for 429/503, and sanitised URLs for provenance."""

from __future__ import annotations

import json
import random
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx

from snowbank_core.config import Settings
from snowbank_core.errors import SourceFetchError
from snowbank_core.logging import get_logger, log_event
from snowbank_core.redaction import redact_text, sanitize_url

_LOG = get_logger("http")
USER_AGENT = "Snowbank/0.1 (local research agent; read-only market data)"
RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class HttpResult:
    url: str  # sanitised
    status_code: int
    latency_ms: float
    attempts: int
    headers: dict[str, str]
    text: str
    content: bytes = b""  # raw body (binary payloads such as PDFs)

    def json(self) -> Any:
        return json.loads(self.text)


class HttpFetcher:
    """Synchronous fetcher shared by adapters. One instance per run is enough."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        backoff_base_s: float = 0.6,
        max_backoff_s: float = 8.0,
        sleep: Any = time.sleep,
    ) -> None:
        self.settings = settings
        self.backoff_base_s = backoff_base_s
        self.max_backoff_s = max_backoff_s
        self._sleep = sleep
        self._lock = threading.Lock()
        self._dead_hosts: dict[tuple[str, int | None], str] = {}
        self._client = httpx.Client(
            timeout=httpx.Timeout(settings.http_timeout_s, connect=min(2.5, settings.http_timeout_s)),
            headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*"},
            follow_redirects=True,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpFetcher:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _delay(self, attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(float(retry_after), self.max_backoff_s * 2)
            except ValueError:
                pass
        base = min(self.max_backoff_s, self.backoff_base_s * (2 ** (attempt - 1)))
        return base * (0.5 + random.random() / 2)

    def request(
        self,
        method: str,
        url: str,
        *,
        source: str,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        data: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        max_retries: int | None = None,
    ) -> HttpResult:
        retries = self.settings.http_max_retries if max_retries is None else max_retries
        attempt = 0
        last_error: str = "no attempt made"
        parsed_url = httpx.URL(url, params=params or {})
        host_key = ((parsed_url.host or "").lower(), parsed_url.port)
        safe_url = sanitize_url(str(parsed_url))
        with self._lock:
            dead_reason = self._dead_hosts.get(host_key) if host_key[0] else None
        if dead_reason is not None:
            log_event(_LOG, 20, "fetch skipped dead host", source=source, url=safe_url, reason=dead_reason)
            raise SourceFetchError(
                f"{dead_reason} (host skipped after earlier connection failure)",
                source=source,
                endpoint=safe_url,
                retryable=False,
            )
        started = time.perf_counter()
        while attempt <= retries:
            attempt += 1
            try:
                response = self._client.request(method, url, params=params, json=json_body, data=data, headers=headers)
            except (httpx.ConnectTimeout, httpx.ConnectError) as exc:
                last_error = f"connection failed ({type(exc).__name__}): {redact_text(str(exc)) or 'unreachable'}"
                if host_key[0]:
                    with self._lock:
                        self._dead_hosts.setdefault(host_key, last_error)
                log_event(_LOG, 30, "fetch connect failed", source=source, url=safe_url, error=last_error)
                raise SourceFetchError(
                    f"{last_error} (after {attempt} attempt)",
                    source=source,
                    endpoint=safe_url,
                    retryable=False,
                ) from exc
            except httpx.TimeoutException as exc:
                last_error = f"timeout after {self.settings.http_timeout_s}s ({type(exc).__name__})"
                retry_after = None
            except httpx.HTTPError as exc:
                last_error = f"network error: {redact_text(str(exc)) or type(exc).__name__}"
                retry_after = None
            else:
                latency = (time.perf_counter() - started) * 1000
                if response.status_code < 400:
                    log_event(
                        _LOG,
                        10,
                        "fetch ok",
                        source=source,
                        url=safe_url,
                        status=response.status_code,
                        latency_ms=round(latency, 1),
                        attempts=attempt,
                    )
                    return HttpResult(
                        url=sanitize_url(str(response.url)),
                        status_code=response.status_code,
                        latency_ms=latency,
                        attempts=attempt,
                        headers={k.lower(): v for k, v in response.headers.items()},
                        text=response.text,
                        content=response.content,
                    )
                body = redact_text(response.text[:300])
                last_error = f"HTTP {response.status_code}: {body}"
                if response.status_code not in RETRYABLE_STATUS:
                    log_event(_LOG, 30, "fetch failed", source=source, url=safe_url, error=last_error)
                    raise SourceFetchError(
                        last_error,
                        source=source,
                        endpoint=safe_url,
                        status_code=response.status_code,
                        retryable=False,
                    )
                retry_after = response.headers.get("retry-after")
            if attempt <= retries:
                delay = self._delay(attempt, retry_after)
                log_event(
                    _LOG,
                    20,
                    "fetch retry",
                    source=source,
                    url=safe_url,
                    attempt=attempt,
                    delay_s=round(delay, 2),
                    error=last_error,
                )
                self._sleep(delay)
        log_event(_LOG, 30, "fetch exhausted", source=source, url=safe_url, error=last_error)
        raise SourceFetchError(
            f"{last_error} (after {attempt} attempts)", source=source, endpoint=safe_url, retryable=True
        )

    def get_json(self, url: str, *, source: str, **kwargs: Any) -> tuple[Any, HttpResult]:
        result = self.request("GET", url, source=source, **kwargs)
        try:
            return result.json(), result
        except json.JSONDecodeError as exc:
            raise SourceFetchError(f"response is not JSON: {exc.msg}", source=source, endpoint=result.url) from exc

    def post_json(self, url: str, *, source: str, **kwargs: Any) -> tuple[Any, HttpResult]:
        result = self.request("POST", url, source=source, **kwargs)
        try:
            return result.json(), result
        except json.JSONDecodeError as exc:
            raise SourceFetchError(f"response is not JSON: {exc.msg}", source=source, endpoint=result.url) from exc

    def get_text(self, url: str, *, source: str, **kwargs: Any) -> tuple[str, HttpResult]:
        result = self.request("GET", url, source=source, **kwargs)
        return result.text, result
