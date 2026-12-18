"""Shared schema vocabulary for provenance, data status, run metadata and validation issues.

Every product response embeds these types so that a buyer can always tell:
- where a number came from (source, endpoint/document, retrieval and source timestamps),
- whether it was live, cached, a fixture or unavailable,
- how inference contributed (live model call, cached call, recorded fixture, or none),
- which request, code version and configuration produced the result.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from snowbank_core.timeutil import ensure_utc


class StrictModel(BaseModel):
    """Base model: unknown fields are rejected, whitespace is trimmed, datetimes are UTC."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        populate_by_name=True,
        use_enum_values=False,
    )


UTCDateTime = Annotated[datetime, Field(description="ISO-8601 timestamp, normalised to UTC")]
Probability = Annotated[float, Field(ge=0.0, le=1.0)]
Confidence = Annotated[float, Field(ge=0.0, le=1.0)]


class DataStatus(StrEnum):
    """How a piece of source data was obtained."""

    LIVE = "live"  # fetched from the source during this run
    CACHED = "cached"  # served from the local snapshot cache of an earlier live fetch
    FIXTURE = "fixture"  # served from a committed fixture (recorded or explicitly synthetic)
    UNAVAILABLE = "unavailable"  # could not be obtained; no value is reported


class Freshness(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    UNKNOWN = "unknown"  # source gave no timestamp, so freshness cannot be judged


class InferenceSource(StrEnum):
    """How a model output was obtained."""

    LIVE = "live"  # model called during this run
    CACHED = "cached"  # identical call served from the local inference cache
    FIXTURE = "fixture"  # recorded real model output replayed for offline/deterministic runs
    UNAVAILABLE = "unavailable"  # no output; the product degrades to deterministic results only


class ResultStatus(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"  # some sources or inference steps were unavailable; output says which
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"  # evidence cannot support a decision
    REJECTED = "rejected"  # request was valid JSON but semantically unusable (e.g. invalid hedge)
    ERROR = "error"


class Provenance(StrictModel):
    """Where a value came from."""

    source: str = Field(description="Source identifier, e.g. 'binance', 'kalshi', 'fred'")
    endpoint: str | None = Field(default=None, description="Sanitised URL or API path (no credentials)")
    document: str | None = Field(default=None, description="Document id, title or URL for text sources")
    retrieved_at: UTCDateTime | None = Field(
        default=None, description="When the data was fetched (capture time for fixtures)"
    )
    source_timestamp: UTCDateTime | None = Field(
        default=None, description="Timestamp reported by the source for this value, if any"
    )
    data_status: DataStatus
    fixture_id: str | None = Field(default=None, description="Fixture file id when data_status=fixture")
    synthetic: bool = Field(
        default=False, description="True when the fixture was constructed, not recorded from the source"
    )
    cache_age_seconds: float | None = Field(default=None, description="Age of cached data when served")
    raw_field: str | None = Field(default=None, description="Field path inside the raw payload")
    raw_value: str | None = Field(default=None, description="Raw value exactly as received")
    content_sha256: str | None = Field(default=None, description="Hash of the raw payload snapshot")
    note: str | None = None

    @field_validator("retrieved_at", "source_timestamp")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return ensure_utc(v) if v is not None else None


class SourceReport(StrictModel):
    """Outcome of one source fetch within a run."""

    source: str
    resource: str = Field(description="Logical resource key, e.g. 'klines:BTCUSDT:1h'")
    status: DataStatus
    endpoint: str | None = None
    retrieved_at: UTCDateTime | None = None
    latency_ms: float | None = None
    fixture_id: str | None = None
    synthetic: bool = False
    cache_age_seconds: float | None = None
    error: str | None = Field(default=None, description="Why the source is unavailable or fell back")
    fallback_from: DataStatus | None = Field(
        default=None, description="The mode that failed before this fallback (auto mode)"
    )


class ValidationIssue(StrictModel):
    """One precise validation problem."""

    field: str = Field(description="Dotted path to the offending field, e.g. 'views[1].probability'")
    problem: str = Field(description="Human-readable explanation of what is wrong and what is expected")
    code: str = Field(default="invalid", description="Machine-readable error type")
    input_value: str | None = Field(default=None, description="Truncated representation of the input")


class InferenceLane(StrictModel):
    """The Bedrock route that served a live call: same model, one of several region/profile lanes."""

    region: str
    model_id: str = Field(description="the invoke id actually sent (inference profile or regional id)")
    auth: str | None = Field(default=None, description="credential method used: profile, api_key or default")

    @property
    def label(self) -> str:
        return f"{self.region}/{self.model_id}"


class InferenceCallRecord(StrictModel):
    """Audit record of one inference task."""

    task: str
    prompt_version: str
    source: InferenceSource
    model_id: str | None = None
    input_sha256: str
    cache_key: str | None = None
    recorded_at: UTCDateTime | None = Field(
        default=None, description="When the underlying live call happened (for cached/fixture outputs)"
    )
    latency_ms: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    attempts: int = 0
    repaired: bool = Field(default=False, description="True if a schema-repair retry was needed")
    error: str | None = None
    # Omitted from serialized output when absent, so records written before lanes existed are unchanged.
    lane: InferenceLane | None = Field(
        default=None,
        description="Bedrock lane (region + invoke id) that served a live call",
        exclude_if=lambda v: v is None,
    )


class InferenceSummary(StrictModel):
    configured_mode: str
    model_id: str | None
    calls: list[InferenceCallRecord] = Field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for call in self.calls:
            out[call.source.value] = out.get(call.source.value, 0) + 1
        return out


class RunMetadata(StrictModel):
    """Reproducibility metadata attached to every response."""

    request_id: str
    product: str
    product_version: str
    schema_version: str
    started_at: UTCDateTime
    finished_at: UTCDateTime | None = None
    duration_ms: float | None = None
    as_of: UTCDateTime = Field(description="Analysis clock used for freshness, expiry and horizon math")
    data_mode: str
    inference: InferenceSummary
    code_version: str = Field(description="Git commit of the code that produced the result, if known")
    config_fingerprint: str = Field(description="Hash of the non-secret configuration")
    input_sha256: str = Field(description="Hash of the validated request")
    rng_seed: int | None = Field(default=None, description="Seed for any simulation in this run")


class Notice(StrictModel):
    """A warning or limitation surfaced to the buyer."""

    level: Literal["info", "warning", "critical"]
    code: str
    message: str
    related: list[str] = Field(default_factory=list, description="Ids of related values or sources")


class Narrative(StrictModel):
    """Model-written explanation, checked against computed facts before release."""

    text: str | None = Field(default=None, description="None when inference was unavailable or withheld")
    source: InferenceSource
    grounding: Literal["verified", "withheld", "not_applicable"] = Field(
        description="verified: every number in the text matches a computed fact; withheld: it did not"
    )
    ungrounded_numbers: list[str] = Field(default_factory=list)
    note: str | None = None

    @classmethod
    def for_chat(cls) -> Narrative:
        return cls(
            source=InferenceSource.UNAVAILABLE,
            grounding="not_applicable",
            note="Chat uses the computed results directly. No prose generation was requested.",
        )


class ErrorBody(StrictModel):
    """Error payload for HTTP, CLI and agent transports."""

    status: Literal["error"] = "error"
    code: str
    message: str
    issues: list[ValidationIssue] = Field(default_factory=list)
    request_id: str | None = None


def model_schema(model: type[BaseModel]) -> dict[str, Any]:
    """JSON Schema for a request/response model (used by docs, HTTP and CLI)."""
    return model.model_json_schema(mode="serialization")
