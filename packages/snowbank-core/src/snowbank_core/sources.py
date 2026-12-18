"""Source gateway: the single path through which adapters obtain data.

It enforces honest labelling. A payload is ``live`` only when it was fetched during this run.
Fallbacks keep their original capture time and are labelled ``cached`` or ``fixture``; the
failure that triggered the fallback is preserved in ``fallback_from``/``error``.

Fixture files live in each product's ``fixtures/sources/<source>/<resource-slug>.json``::

    {
      "fixture_version": 1,
      "source": "binance",
      "resource": "klines:BTCUSDT:1h:48",
      "endpoint": "https://data-api.binance.vision/api/v3/klines?...",
      "captured_at": "2026-12-17T22:40:00Z",
      "capture_method": "live_recording" | "synthetic",
      "synthetic_reason": "only for synthetic fixtures: why live capture was impossible",
      "content_sha256": "...",
      "data": <raw payload exactly as the source returned it>
    }
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from snowbank_core.cache import DiskCache
from snowbank_core.config import DataMode, Settings
from snowbank_core.errors import SourceFetchError, SourceNotConfigured
from snowbank_core.hashing import content_hash, sha256_hex
from snowbank_core.logging import get_logger, log_event
from snowbank_core.redaction import sanitize_url
from snowbank_core.schemas import DataStatus, Provenance, SourceReport, StrictModel
from snowbank_core.timeutil import Clock, SystemClock, ensure_utc, parse_timestamp

_LOG = get_logger("sources")
_SLUG_RE = re.compile(r"[^A-Za-z0-9._=-]+")


def atomic_write_text(path: Path, text: str) -> None:
    """Write via a temp file and rename, so concurrent recorders never leave a half-written fixture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def resource_slug(resource: str) -> str:
    slug = _SLUG_RE.sub("_", resource).strip("_")
    if len(slug) > 150:
        slug = f"{slug[:120]}_{sha256_hex(resource)[:16]}"
    return slug or "resource"


@dataclass(frozen=True)
class LiveFetch:
    """What a live fetch function returns to the gateway."""

    data: Any
    endpoint: str
    latency_ms: float | None = None


class SourcePayload(StrictModel):
    """Raw data plus how it was obtained."""

    source: str
    resource: str
    status: DataStatus
    data: Any = None
    endpoint: str | None = None
    retrieved_at: datetime | None = None
    latency_ms: float | None = None
    content_sha256: str | None = None
    fixture_id: str | None = None
    synthetic: bool = False
    cache_age_seconds: float | None = None
    error: str | None = None
    fallback_from: DataStatus | None = None

    @property
    def ok(self) -> bool:
        return self.status is not DataStatus.UNAVAILABLE

    def provenance(
        self,
        *,
        raw_field: str | None = None,
        raw_value: Any = None,
        source_timestamp: datetime | None = None,
        document: str | None = None,
        note: str | None = None,
    ) -> Provenance:
        return Provenance(
            source=self.source,
            endpoint=self.endpoint,
            document=document,
            retrieved_at=self.retrieved_at,
            source_timestamp=source_timestamp,
            data_status=self.status,
            fixture_id=self.fixture_id,
            synthetic=self.synthetic,
            cache_age_seconds=self.cache_age_seconds,
            raw_field=raw_field,
            raw_value=None if raw_value is None else str(raw_value),
            content_sha256=self.content_sha256,
            note=note,
        )

    def report(self) -> SourceReport:
        return SourceReport(
            source=self.source,
            resource=self.resource,
            status=self.status,
            endpoint=self.endpoint,
            retrieved_at=self.retrieved_at,
            latency_ms=self.latency_ms,
            fixture_id=self.fixture_id,
            synthetic=self.synthetic,
            cache_age_seconds=self.cache_age_seconds,
            error=self.error,
            fallback_from=self.fallback_from,
        )


class FixtureRecord(StrictModel):
    fixture_version: int = 1
    source: str
    resource: str
    endpoint: str | None = None
    captured_at: datetime
    capture_method: Literal["live_recording", "synthetic"]
    synthetic_reason: str | None = None
    content_sha256: str | None = None
    data: Any = None
    notes: list[str] = Field(default_factory=list)


class SourceGateway:
    """Routes adapter fetches through live, cache and fixture layers according to DataMode."""

    def __init__(
        self,
        settings: Settings,
        fixture_dirs: Sequence[Path],
        *,
        clock: Clock | None = None,
        cache: DiskCache | None = None,
        record_dir: Path | None = None,
    ) -> None:
        self.settings = settings
        # Overlays from settings come first so scenario fixtures can shadow base fixtures.
        self.fixture_dirs = [*settings.fixture_overlays, *fixture_dirs]
        self.clock = clock or SystemClock()
        self.cache = cache or DiskCache(settings.cache_dir / "sources")
        self.record_dir = record_dir if record_dir is not None else (fixture_dirs[0] if fixture_dirs else None)
        self.reports: list[SourceReport] = []

    # -- fixture access ------------------------------------------------------------------------
    def fixture_path(self, source: str, resource: str) -> Path | None:
        slug = resource_slug(resource)
        for directory in self.fixture_dirs:
            candidate = directory / source / f"{slug}.json"
            if candidate.is_file():
                return candidate
        return None

    def load_fixture(self, source: str, resource: str) -> FixtureRecord | None:
        path = self.fixture_path(source, resource)
        if path is None:
            return None
        try:
            return FixtureRecord.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            log_event(_LOG, 30, "fixture unreadable", source=source, resource=resource, error=str(exc))
            return None

    def _fixture_payload(
        self, source: str, resource: str, fallback_error: str | None, fallback_from: DataStatus | None
    ) -> SourcePayload | None:
        record = self.load_fixture(source, resource)
        if record is None:
            return None
        path = self.fixture_path(source, resource)
        fixture_id = f"{source}/{path.name}" if path else f"{source}/{resource_slug(resource)}.json"
        return SourcePayload(
            source=source,
            resource=resource,
            status=DataStatus.FIXTURE,
            data=record.data,
            endpoint=record.endpoint,
            retrieved_at=ensure_utc(record.captured_at),
            content_sha256=record.content_sha256 or content_hash(record.data),
            fixture_id=fixture_id,
            synthetic=record.capture_method == "synthetic",
            error=fallback_error,
            fallback_from=fallback_from,
        )

    def write_fixture(self, payload: SourcePayload, *, directory: Path | None = None) -> Path | None:
        target = directory or self.record_dir
        if target is None or payload.status is not DataStatus.LIVE:
            return None
        record = FixtureRecord(
            source=payload.source,
            resource=payload.resource,
            endpoint=payload.endpoint,
            captured_at=payload.retrieved_at or self.clock.now(),
            capture_method="live_recording",
            content_sha256=payload.content_sha256,
            data=payload.data,
        )
        path = target / payload.source / f"{resource_slug(payload.resource)}.json"
        atomic_write_text(path, record.model_dump_json(indent=1) + "\n")
        return path

    # -- cache access -----------------------------------------------------------------------
    def _cache_key(self, source: str, resource: str) -> str:
        return f"{resource_slug(source)}-{sha256_hex(resource)[:32]}"

    def _cache_payload(
        self, source: str, resource: str, fallback_error: str | None, fallback_from: DataStatus | None
    ) -> SourcePayload | None:
        entry = self.cache.get(self._cache_key(source, resource))
        if entry is None:
            return None
        retrieved = parse_timestamp(entry.get("retrieved_at"))
        age = (self.clock.now() - retrieved).total_seconds() if retrieved else None
        return SourcePayload(
            source=source,
            resource=resource,
            status=DataStatus.CACHED,
            data=entry.get("data"),
            endpoint=entry.get("endpoint"),
            retrieved_at=retrieved,
            content_sha256=entry.get("content_sha256"),
            cache_age_seconds=age,
            error=fallback_error,
            fallback_from=fallback_from,
        )

    # -- main entry point ---------------------------------------------------------------------
    def fetch(self, source: str, resource: str, live: Callable[[], LiveFetch] | None) -> SourcePayload:
        """Obtain ``resource`` from ``source``. ``live`` is None when no live path exists."""
        mode = self.settings.data_mode
        payload: SourcePayload | None = None
        if mode is DataMode.FIXTURE:
            payload = self._fixture_payload(source, resource, None, None) or self._unavailable(
                source, resource, "no fixture recorded for this resource (data mode: fixture)"
            )
        elif mode is DataMode.CACHED:
            payload = self._cache_payload(source, resource, None, None) or self._unavailable(
                source, resource, "no cached snapshot for this resource (data mode: cached)"
            )
        else:
            payload = self._fetch_live_with_fallback(source, resource, live, mode)
        self.reports.append(payload.report())
        return payload

    def _fetch_live_with_fallback(
        self, source: str, resource: str, live: Callable[[], LiveFetch] | None, mode: DataMode
    ) -> SourcePayload:
        error: str
        if live is None:
            error = "no live adapter path for this resource"
        else:
            started = time.perf_counter()
            try:
                fetched = live()
            except SourceNotConfigured as exc:
                error = f"not configured: {exc.message}"
            except SourceFetchError as exc:
                error = exc.message
            else:
                now = self.clock.now()
                payload = SourcePayload(
                    source=source,
                    resource=resource,
                    status=DataStatus.LIVE,
                    data=fetched.data,
                    endpoint=sanitize_url(fetched.endpoint),
                    retrieved_at=now,
                    latency_ms=fetched.latency_ms
                    if fetched.latency_ms is not None
                    else (time.perf_counter() - started) * 1000,
                    content_sha256=content_hash(fetched.data),
                )
                self.cache.put(
                    self._cache_key(source, resource),
                    {
                        "source": source,
                        "resource": resource,
                        "endpoint": payload.endpoint,
                        "retrieved_at": now.isoformat(),
                        "content_sha256": payload.content_sha256,
                        "data": fetched.data,
                    },
                )
                if self.settings.record_fixtures:
                    self.write_fixture(payload)
                return payload
        log_event(_LOG, 30, "live fetch failed", source=source, resource=resource, error=error, mode=mode.value)
        if mode is DataMode.LIVE:
            return self._unavailable(source, resource, error)
        return (
            self._cache_payload(source, resource, error, DataStatus.LIVE)
            or self._fixture_payload(source, resource, error, DataStatus.LIVE)
            or self._unavailable(source, resource, error)
        )

    def _unavailable(self, source: str, resource: str, error: str) -> SourcePayload:
        return SourcePayload(source=source, resource=resource, status=DataStatus.UNAVAILABLE, error=error)

    def snapshot_id(self) -> str:
        """Hash of every payload used so far (keys inference caches to the data they saw)."""
        return content_hash(
            sorted(
                (r.source, r.resource, r.status.value, r.retrieved_at.isoformat() if r.retrieved_at else None)
                for r in self.reports
            )
        )
