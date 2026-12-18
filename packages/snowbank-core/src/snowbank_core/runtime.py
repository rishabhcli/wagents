"""Per-run context shared by product pipelines.

A :class:`RunContext` bundles the settings, clock, source gateway, HTTP fetcher and inference
engine for one request, and produces the :class:`RunMetadata` attached to the response.
"""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Generic, Literal, TypeVar

import httpx
from pydantic import BaseModel

from snowbank_core.config import Settings, code_version
from snowbank_core.http import HttpFetcher
from snowbank_core.inference.base import InferenceTask, LLMProvider
from snowbank_core.inference.engine import InferenceEngine
from snowbank_core.inference.grounding import ungrounded_numbers
from snowbank_core.schemas import (
    InferenceSource,
    Narrative,
    Notice,
    RunMetadata,
)
from snowbank_core.sources import SourceGateway
from snowbank_core.timeutil import Clock, SystemClock

T = TypeVar("T", bound=BaseModel)


def new_request_id(product: str) -> str:
    return f"{product[:3].lower()}-{uuid.uuid4().hex[:20]}"


@dataclass
class RunContext:
    settings: Settings
    product: str
    product_version: str
    schema_version: str
    request_id: str
    started_at: datetime
    clock: Clock
    gateway: SourceGateway
    engine: InferenceEngine
    http: HttpFetcher
    notices: list[Notice] = field(default_factory=list)

    @classmethod
    def create(
        cls,
        settings: Settings,
        *,
        product: str,
        product_version: str,
        schema_version: str,
        package_root: Path,
        request_id: str | None = None,
        clock: Clock | None = None,
        transport: httpx.BaseTransport | None = None,
        provider_factory: Callable[[str | None], LLMProvider] | None = None,
    ) -> RunContext:
        clock = clock or SystemClock()
        fixtures = package_root / "fixtures"
        return cls(
            settings=settings,
            product=product,
            product_version=product_version,
            schema_version=schema_version,
            request_id=request_id or new_request_id(product),
            started_at=clock.now(),
            clock=clock,
            gateway=SourceGateway(settings, [fixtures / "sources"], clock=clock),
            engine=InferenceEngine(
                settings, fixture_dir=fixtures / "inference", provider_factory=provider_factory, clock=clock
            ),
            http=HttpFetcher(settings, transport=transport),
        )

    def close(self) -> None:
        self.http.close()

    def notice(
        self,
        level: Literal["info", "warning", "critical"],
        code: str,
        message: str,
        related: Iterable[str] = (),
    ) -> Notice:
        n = Notice(level=level, code=code, message=message, related=list(related))
        self.notices.append(n)
        return n

    def metadata(self, *, as_of: datetime, input_sha256: str, rng_seed: int | None = None) -> RunMetadata:
        finished = self.clock.now()
        return RunMetadata(
            request_id=self.request_id,
            product=self.product,
            product_version=self.product_version,
            schema_version=self.schema_version,
            started_at=self.started_at,
            finished_at=finished,
            duration_ms=round((finished - self.started_at).total_seconds() * 1000, 1),
            as_of=as_of,
            data_mode=self.settings.data_mode.value,
            inference=self.engine.summary(),
            code_version=code_version(),
            config_fingerprint=self.settings.fingerprint(),
            input_sha256=input_sha256,
            rng_seed=rng_seed,
        )


@dataclass
class Grounded(Generic[T]):
    """Model output whose prose was checked against computed facts."""

    output: T | None
    narrative: Narrative


def run_grounded(
    engine: InferenceEngine,
    build_task: Callable[[list[str]], InferenceTask[T]],
    texts: Callable[[T], Iterable[str | None]],
    facts: Iterable[float],
) -> Grounded[T]:
    """Run a prose-writing task and verify every number it writes against ``facts``.

    ``build_task(feedback)`` must return the task; ``feedback`` lists numbers the previous draft
    invented (empty on the first attempt). If a corrected draft still contains invented numbers,
    the prose is withheld rather than shown.
    """
    fact_list = list(facts)
    first = engine.run(build_task([]))
    if first.output is None:
        return Grounded(
            output=None,
            narrative=Narrative(
                text=None,
                source=InferenceSource.UNAVAILABLE,
                grounding="not_applicable",
                note=f"narrative unavailable: {first.record.error}",
            ),
        )
    bad = _ungrounded(texts(first.output), fact_list)
    if not bad:
        return Grounded(
            output=first.output,
            narrative=Narrative(text=_join(texts(first.output)), source=first.source, grounding="verified"),
        )
    second = engine.run(build_task(bad))
    if second.output is not None:
        bad2 = _ungrounded(texts(second.output), fact_list)
        if not bad2:
            return Grounded(
                output=second.output,
                narrative=Narrative(
                    text=_join(texts(second.output)),
                    source=second.source,
                    grounding="verified",
                    note="first draft referenced numbers absent from computed facts; corrected draft verified",
                ),
            )
        bad = bad2
    return Grounded(
        output=None,
        narrative=Narrative(
            text=None,
            source=(second.source if second.output is not None else first.source),
            grounding="withheld",
            ungrounded_numbers=bad,
            note="narrative withheld: the model referenced numbers that do not match any computed fact",
        ),
    )


def _ungrounded(texts: Iterable[str | None], facts: list[float]) -> list[str]:
    out: list[str] = []
    for text in texts:
        if text:
            out.extend(ungrounded_numbers(text, facts))
    return sorted(set(out))


def _join(texts: Iterable[str | None]) -> str:
    return "\n\n".join(t for t in texts if t)


def collect_numbers(obj: Any) -> list[float]:
    """Every finite number inside a nested structure (facts for grounding checks)."""
    out: list[float] = []
    if isinstance(obj, BaseModel):
        obj = obj.model_dump(mode="json")
    if isinstance(obj, bool):
        return out
    if isinstance(obj, int | float):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(collect_numbers(v))
    elif isinstance(obj, list | tuple):
        for v in obj:
            out.extend(collect_numbers(v))
    elif isinstance(obj, str):
        with contextlib.suppress(ValueError):
            out.append(float(obj.replace(",", "")))
    return out
