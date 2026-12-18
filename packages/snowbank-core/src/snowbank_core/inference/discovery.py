"""Bedrock model discovery and explicit model selection.

Selection policy (recorded in config/inference.toml with the reason):
1. Claude Opus 4.6 when it is listed, ACTIVE and (if probed) actually invocable — the operator's
   stated preference.
2. Otherwise the strongest available Claude model by ``STRENGTH_ORDER``.

Model IDs are never guessed: only IDs returned by ListFoundationModels / ListInferenceProfiles
in the configured account and region are eligible.

Lane discovery (``snowbank models lanes``) does the same across regions for one base model and
records the (region, invoke id) routes that answer as ``[[bedrock.lanes]]``.
"""

from __future__ import annotations

import json
import re
import time
import tomllib
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from snowbank_core.config import BedrockLane, LaneAuth, Settings
from snowbank_core.errors import ConfigError, InferenceProviderError
from snowbank_core.inference.lanes import LaneLimiter, LaneWaitTimeout, base_model_of
from snowbank_core.redaction import redact_text
from snowbank_core.sources import atomic_write_text

PREFERRED_BASE_MODEL = "anthropic.claude-opus-4-6-v1"

# Strongest first. Used only when the preferred model is unavailable.
STRENGTH_ORDER: tuple[str, ...] = (
    "anthropic.claude-fable-5-2",
    "anthropic.claude-fable-5-1",
    "anthropic.claude-fable-5",
    "anthropic.claude-opus-5-5",
    "anthropic.claude-opus-5",
    "anthropic.claude-opus-4-8",
    "anthropic.claude-opus-4-7",
    "anthropic.claude-opus-4-6-v1",
    "anthropic.claude-sonnet-5-5",
    "anthropic.claude-sonnet-5",
    "anthropic.claude-sonnet-4-6",
    "anthropic.claude-haiku-5-5",
)


class ModelCandidate(BaseModel):
    base_model_id: str
    lifecycle: str
    inference_types: list[str]
    invoke_id: str | None = Field(description="ID to pass to InvokeModel (model or inference profile)")
    rank: int | None = None
    probe_ok: bool | None = None
    probe_latency_ms: float | None = None
    probe_error: str | None = None


class DiscoveryReport(BaseModel):
    region: str
    profile: str | None
    discovered_at: datetime
    candidates: list[ModelCandidate]
    selected: ModelCandidate | None
    selection_reason: str
    fallback_model_ids: list[str]


def _profile_prefixes(region: str) -> list[str]:
    geo = region.split("-")[0]
    mapping = {"us": "us.", "eu": "eu.", "ap": "apac.", "ca": "ca.", "sa": "sa."}
    prefix = mapping.get(geo)
    return [p for p in (prefix, "global.") if p]


def discover_bedrock_models(
    settings: Settings,
    *,
    probe: bool = False,
    bedrock_client: Any = None,
    provider_factory: Any = None,
) -> DiscoveryReport:
    """List Claude models visible to the configured account and choose one."""
    region = settings.aws_region
    if not region:
        raise ConfigError("set SNOWBANK_AWS_REGION (or AWS_REGION) before discovery")
    if bedrock_client is None:
        import boto3

        session = boto3.Session(profile_name=settings.aws_profile, region_name=region)
        bedrock_client = session.client("bedrock")

    models = bedrock_client.list_foundation_models(byProvider="anthropic").get("modelSummaries", [])
    profiles: list[str] = []
    token: str | None = None
    while True:
        kwargs: dict[str, Any] = {"typeEquals": "SYSTEM_DEFINED", "maxResults": 1000}
        if token:
            kwargs["nextToken"] = token
        page = bedrock_client.list_inference_profiles(**kwargs)
        profiles.extend(p["inferenceProfileId"] for p in page.get("inferenceProfileSummaries", []))
        token = page.get("nextToken")
        if not token:
            break

    candidates: list[ModelCandidate] = []
    for summary in models:
        base = summary["modelId"]
        lifecycle = summary.get("modelLifecycle", {}).get("status", "UNKNOWN")
        types = list(summary.get("inferenceTypesSupported", []))
        invoke_id: str | None = None
        if "ON_DEMAND" in types:
            invoke_id = base
        else:
            for prefix in _profile_prefixes(region):
                if f"{prefix}{base}" in profiles:
                    invoke_id = f"{prefix}{base}"
                    break
        rank = STRENGTH_ORDER.index(base) if base in STRENGTH_ORDER else None
        candidates.append(
            ModelCandidate(
                base_model_id=base, lifecycle=lifecycle, inference_types=types, invoke_id=invoke_id, rank=rank
            )
        )

    eligible = [c for c in candidates if c.lifecycle == "ACTIVE" and c.invoke_id]

    if probe:
        from snowbank_core.inference.bedrock import BedrockProvider

        factory = provider_factory or (lambda model_id: BedrockProvider(settings, model_id=model_id))
        order = sorted(
            eligible,
            key=lambda c: (c.base_model_id != PREFERRED_BASE_MODEL, c.rank if c.rank is not None else 999),
        )
        for cand in order[:4]:
            try:
                resp = factory(cand.invoke_id).complete(
                    system="You are a connectivity probe.",
                    messages=[{"role": "user", "content": "Reply with the single word: ok"}],
                    json_schema=None,
                    max_tokens=16,
                    thinking=False,
                )
                cand.probe_ok = True
                cand.probe_latency_ms = round(resp.latency_ms, 1)
            except (InferenceProviderError, ConfigError) as exc:
                cand.probe_ok = False
                cand.probe_error = str(exc)[:300]

    def usable(c: ModelCandidate) -> bool:
        return c.probe_ok is not False

    preferred = next((c for c in eligible if c.base_model_id == PREFERRED_BASE_MODEL and usable(c)), None)
    ranked = sorted((c for c in eligible if c.rank is not None and usable(c)), key=lambda c: c.rank or 0)
    if preferred is not None:
        selected: ModelCandidate | None = preferred
        reason = (
            "Claude Opus 4.6 is listed ACTIVE in this account/region"
            + (" and answered a live probe" if preferred.probe_ok else "")
            + "; it is the operator's preferred model, so it is selected even though newer Claude "
            "models are also listed."
        )
    elif ranked:
        selected = ranked[0]
        reason = (
            "Claude Opus 4.6 is not invocable here; selected the strongest available Claude model "
            f"by Snowbank's strength order ({selected.base_model_id})."
        )
    else:
        selected = None
        reason = "no ACTIVE, invocable Claude model was found in this account/region"

    fallbacks = [c.invoke_id for c in ranked if selected is None or c.invoke_id != selected.invoke_id][:2]
    return DiscoveryReport(
        region=region,
        profile=settings.aws_profile,
        discovered_at=datetime.now(UTC),
        candidates=sorted(candidates, key=lambda c: (c.rank is None, c.rank or 0, c.base_model_id)),
        selected=selected,
        selection_reason=reason,
        fallback_model_ids=[f for f in fallbacks if f],
    )


def write_inference_config(report: DiscoveryReport, path: Path) -> None:
    """Persist the selection to config/inference.toml (no credentials are written).

    Recorded ``[[bedrock.lanes]]`` are carried over unchanged; rerun ``snowbank models lanes`` if
    the selected model changes (lanes for another model are ignored at runtime).
    """
    if report.selected is None or report.selected.invoke_id is None:
        raise ConfigError("discovery found no usable model; refusing to write an empty selection")
    previous_lanes = existing_lanes_block(path)
    listed = ", ".join(f"{c.base_model_id} ({c.lifecycle})" for c in report.candidates if c.lifecycle == "ACTIVE")
    fallbacks = ", ".join(f'"{m}"' for m in report.fallback_model_ids)
    reason = report.selection_reason.replace('"', "'")
    text = f"""# Snowbank inference configuration.
# Generated by `snowbank models discover --write` on {report.discovered_at.isoformat()}.
# Contains no credentials. Credentials come from the environment (AWS profile, default chain
# or AWS_BEARER_TOKEN_BEDROCK); see docs/configuration.md.

[bedrock]
model_id = "{report.selected.invoke_id}"
base_model_id = "{report.selected.base_model_id}"
region = "{report.region}"
discovered_at = "{report.discovered_at.isoformat()}"
selection_reason = "{reason}"
fallback_model_ids = [{fallbacks}]
# Active Claude models listed in this account/region at discovery time:
# {listed}
"""
    if previous_lanes:
        text = replace_lanes_block(text, previous_lanes)
    atomic_write_text(path, text)


# -- lanes --------------------------------------------------------------------------------------

# Commercial regions with a Bedrock runtime endpoint that every account has enabled by default.
# Opt-in regions (eu-south-1/2, eu-central-2, ap-south-2, ap-southeast-3/4/5/7, ap-east-2, ca-west-1,
# mx-central-1, il-central-1, me-*, af-south-1) can be added with --regions once enabled.
DEFAULT_LANE_REGIONS: tuple[str, ...] = (
    "us-east-1",
    "us-east-2",
    "us-west-1",
    "us-west-2",
    "ca-central-1",
    "sa-east-1",
    "eu-west-1",
    "eu-west-2",
    "eu-west-3",
    "eu-central-1",
    "eu-north-1",
    "ap-northeast-1",
    "ap-northeast-2",
    "ap-northeast-3",
    "ap-south-1",
    "ap-southeast-1",
    "ap-southeast-2",
)
LANES_BEGIN = "# --- Bedrock lanes"
LANES_END = "# --- end Bedrock lanes ---"
_LANES_HEADER_RE = re.compile(r"^\s*\[\[\s*bedrock\s*\.\s*lanes\s*\]\]\s*(#.*)?$")
_TABLE_HEADER_RE = re.compile(r"^\s*\[\[?\s*[A-Za-z0-9_.\"' -]+\s*\]\]?\s*(#.*)?$")
_ARN_RE = re.compile(r"arn:aws[\w-]*:[^\s\"',)]+")
_ACCOUNT_RE = re.compile(r"\b\d{12}\b")
_PROBE_STOP_KINDS = frozenset({"rate_limited", "timeout", "connection", "http_429", "http_500", "http_503", "http_529"})


class LaneCandidate(BaseModel):
    region: str
    model_id: str = Field(description="invoke id: a system-defined inference profile or the regional model id")
    source: Literal["inference_profile", "regional"]
    probe_ok: bool | None = None
    probe_auth: str | None = Field(default=None, description="credential method that answered (lane vocabulary)")
    probe_latency_ms: float | None = None
    probe_kind: str | None = Field(default=None, description="error kind of a failed probe")
    probe_error: str | None = None
    auth: LaneAuth | None = Field(default=None, description="restriction recorded with the lane")

    @property
    def key(self) -> str:
        return f"{self.region}/{self.model_id}"


class LaneRegion(BaseModel):
    region: str
    listed: bool
    error_code: str | None = None
    error: str | None = None
    candidates: int = 0


class LaneReport(BaseModel):
    base_model_id: str
    profile: str | None
    discovered_at: datetime
    rpm_per_lane: int
    probed: bool
    regions: list[LaneRegion]
    candidates: list[LaneCandidate]

    def answered(self) -> list[LaneCandidate]:
        return [c for c in self.candidates if c.probe_ok]

    def lanes(self) -> list[BedrockLane]:
        return [BedrockLane(region=c.region, model_id=c.model_id, auth=c.auth) for c in self.answered()]


def safe_error(exc: BaseException) -> str:
    """A short error description with credentials, ARNs and account ids removed."""
    text = redact_text(f"{type(exc).__name__}: {exc}")
    text = _ACCOUNT_RE.sub("<account>", _ARN_RE.sub("<arn>", text))
    return text[:240]


def _error_code(exc: BaseException) -> str:
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        code = response.get("Error", {}).get("Code")
        if code:
            return str(code)
    return type(exc).__name__


def _control_client_factory(settings: Settings) -> Callable[[str], Any]:
    import boto3

    session = boto3.Session(profile_name=settings.aws_profile) if settings.aws_profile else boto3.Session()
    return lambda region: session.client("bedrock", region_name=region)


def _runtime_client(settings: Settings, method: str, region: str) -> Any:
    from snowbank_core.inference.bedrock import build_bedrock_client

    return build_bedrock_client(settings, auth=method, region=region)


def _probe_methods(settings: Settings) -> list[str]:
    """Credential methods to probe with. The API key goes first: where it is not valid the request is
    rejected at authentication (no model call, no quota), which tells us the lane needs IAM credentials."""
    if settings.bedrock_auth != "auto":
        return [settings.bedrock_auth]
    methods = ["bearer"] if settings.secret("AWS_BEARER_TOKEN_BEDROCK") is not None else []
    methods.append("profile" if settings.aws_profile else "default_chain")
    return methods


def _list_region(client: Any, region: str, base_model_id: str) -> list[LaneCandidate]:
    found: list[LaneCandidate] = []
    token: str | None = None
    while True:
        kwargs: dict[str, Any] = {"typeEquals": "SYSTEM_DEFINED", "maxResults": 1000}
        if token:
            kwargs["nextToken"] = token
        page = client.list_inference_profiles(**kwargs)
        for summary in page.get("inferenceProfileSummaries", []):
            profile_id = summary.get("inferenceProfileId", "")
            if (
                profile_id != base_model_id
                and base_model_of(profile_id) == base_model_id
                and summary.get("status", "ACTIVE") == "ACTIVE"
            ):
                found.append(LaneCandidate(region=region, model_id=profile_id, source="inference_profile"))
        token = page.get("nextToken")
        if not token:
            break
    for model in client.list_foundation_models(byProvider="anthropic").get("modelSummaries", []):
        if (
            model.get("modelId") == base_model_id
            and "ON_DEMAND" in model.get("inferenceTypesSupported", [])
            and model.get("modelLifecycle", {}).get("status", "ACTIVE") == "ACTIVE"
        ):
            found.append(LaneCandidate(region=region, model_id=base_model_id, source="regional"))
    # Geography profile first, then global, then the regional id.
    found.sort(key=lambda c: (c.source == "regional", c.model_id.startswith("global."), c.model_id))
    return found


def _probe_lane(
    settings: Settings,
    candidate: LaneCandidate,
    methods: Sequence[str],
    runtime_client: Callable[[Settings, str, str], Any],
) -> None:
    """At most one model request per lane: a method rejected at authentication moves to the next."""
    from snowbank_core.inference.bedrock import LANE_AUTH_ERRORS, LANE_AUTH_NAMES, classify_error

    rejected: list[str] = []
    for position, method in enumerate(methods):
        last = position == len(methods) - 1
        try:
            client = runtime_client(settings, method, candidate.region)
        except ConfigError as exc:
            rejected.append(f"{LANE_AUTH_NAMES.get(method, method)}: {exc.message}")
            if last:
                candidate.probe_ok, candidate.probe_kind = False, "credentials"
                candidate.probe_error = "; ".join(rejected)[:300]
            continue
        started = time.perf_counter()
        try:
            client.messages.create(
                model=candidate.model_id,
                max_tokens=16,
                system="You are a connectivity probe.",
                messages=[{"role": "user", "content": "Reply with the single word: ok"}],
            )
        except Exception as exc:
            kind, _, _ = classify_error(exc)
            # A refusal (auth, access, bad request) never reached the model: try the next method.
            # A throttle or a network error might have; stop there to keep one request per lane.
            if not last and (kind in LANE_AUTH_ERRORS or kind not in _PROBE_STOP_KINDS):
                rejected.append(f"{LANE_AUTH_NAMES.get(method, method)}: {kind}")
                continue
            candidate.probe_ok, candidate.probe_kind = False, kind
            candidate.probe_error = f"{kind}: {safe_error(exc)}"[:300]
            if rejected:
                candidate.probe_error = f"{'; '.join(rejected)}; {candidate.probe_error}"[:300]
            return
        candidate.probe_ok = True
        candidate.probe_auth = LANE_AUTH_NAMES.get(method, method)
        candidate.probe_latency_ms = round((time.perf_counter() - started) * 1000, 1)
        if rejected and candidate.probe_auth in ("profile", "api_key", "default"):
            # An earlier method was refused here: record that only this method works on this lane.
            candidate.auth = candidate.probe_auth  # type: ignore[assignment]
        return


def discover_lanes(
    settings: Settings,
    *,
    base_model_id: str | None = None,
    regions: Sequence[str] | None = None,
    probe: bool = False,
    control_client: Callable[[str], Any] | None = None,
    runtime_client: Callable[[Settings, str, str], Any] | None = None,
    limiter: LaneLimiter | None = None,
) -> LaneReport:
    """List the routes to ``base_model_id`` the account can see in each region; optionally probe them.

    Probing is sequential, one 16-token request per lane, and each probe spends a token in the
    shared lane limiter so running agents see it.
    """
    base = base_model_id or (base_model_of(settings.bedrock_model_id) if settings.bedrock_model_id else None)
    if not base:
        raise ConfigError(
            "no base model: pass --model or set SNOWBANK_BEDROCK_MODEL_ID / run `snowbank models discover`"
        )
    if regions is None:
        ordered = list(DEFAULT_LANE_REGIONS)
        if settings.aws_region:
            ordered = [settings.aws_region, *[r for r in ordered if r != settings.aws_region]]
    else:
        ordered = list(dict.fromkeys(r.strip() for r in regions if r.strip()))
    if control_client is None:
        control_client = _control_client_factory(settings)

    region_results: list[LaneRegion] = []
    candidates: list[LaneCandidate] = []
    seen: set[str] = set()
    for region in ordered:
        try:
            found = _list_region(control_client(region), region, base)
        except Exception as exc:  # region not enabled, no Bedrock there, credentials, network
            region_results.append(
                LaneRegion(region=region, listed=False, error_code=_error_code(exc), error=safe_error(exc))
            )
            continue
        fresh = [c for c in found if c.key not in seen]
        seen.update(c.key for c in fresh)
        candidates.extend(fresh)
        region_results.append(LaneRegion(region=region, listed=True, candidates=len(fresh)))

    if probe and candidates:
        methods = _probe_methods(settings)
        runtime = runtime_client or _runtime_client
        shared = limiter or LaneLimiter.for_settings(settings)
        for candidate in candidates:
            try:
                shared.acquire([candidate.key], include_cooling=True, timeout=settings.bedrock_lane_wait_s)
            except LaneWaitTimeout as exc:
                candidate.probe_ok, candidate.probe_kind = False, "busy"
                candidate.probe_error = f"skipped: lane busy ({exc})"
                continue
            _probe_lane(settings, candidate, methods, runtime)

    return LaneReport(
        base_model_id=base,
        profile=settings.aws_profile,
        discovered_at=datetime.now(UTC),
        rpm_per_lane=settings.bedrock_lane_rpm,
        probed=probe,
        regions=region_results,
        candidates=candidates,
    )


def _toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def render_lanes_block(
    lanes: Sequence[BedrockLane],
    *,
    base_model_id: str,
    rpm: int,
    written_at: datetime,
    not_used: Sequence[str] = (),
) -> str:
    lines = [
        f"{LANES_BEGIN}: written by `snowbank models lanes --probe --write` on {written_at.isoformat()} ---",
        f"# Every lane serves the same model ({base_model_id}). Bedrock quotas are per region and",
        "# inference profile, so rotating lanes raises throughput; it never switches models.",
        f"# {len(lanes)} lane(s) x {rpm} requests/min = {len(lanes) * rpm} requests/min.",
        "# auth: omitted = follow SNOWBANK_BEDROCK_AUTH; profile = signed AWS credentials only (the API key",
        "# was refused here); api_key = the Bedrock API key only; default = the default AWS chain only.",
    ]
    for lane in lanes:
        lines += [
            "",
            "[[bedrock.lanes]]",
            f"region = {_toml_str(lane.region)}",
            f"model_id = {_toml_str(lane.model_id)}",
        ]
        if lane.auth:
            lines.append(f"auth = {_toml_str(lane.auth)}")
    if not_used:
        lines += ["", "# Listed or probed without an answer (not used):"]
        lines += [f"#   {item}" for item in not_used]
    lines.append(LANES_END)
    return "\n".join(lines) + "\n"


def replace_lanes_block(text: str, block: str) -> str:
    """Replace every recorded lane (managed block or hand-written tables) with ``block`` at the end.

    Everything else in the file, comments included, is kept byte for byte.
    """
    lines = text.splitlines()
    kept: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith(LANES_BEGIN):
            j = i + 1
            while j < len(lines) and lines[j].strip() != LANES_END:
                j += 1
            if j >= len(lines):
                raise ConfigError(f"unterminated lanes block: '{LANES_BEGIN}' without '{LANES_END}'")
            i = j + 1
            continue
        if _LANES_HEADER_RE.match(line):
            j = i + 1
            while j < len(lines) and not _TABLE_HEADER_RE.match(lines[j]):
                j += 1
            i = j
            continue
        kept.append(line)
        i += 1
    body = "\n".join(kept).rstrip()
    return (body + "\n\n" if body else "") + block.rstrip() + "\n"


def existing_lanes_block(path: Path) -> str | None:
    """The lanes recorded in ``path`` as a block that :func:`replace_lanes_block` can re-insert."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith(LANES_BEGIN):
            for j in range(i + 1, len(lines)):
                if lines[j].strip() == LANES_END:
                    return "\n".join(lines[i : j + 1]) + "\n"
    try:
        raw = tomllib.loads(text).get("bedrock", {}).get("lanes")
    except tomllib.TOMLDecodeError:
        return None
    if not raw:
        return None
    lanes = [BedrockLane.model_validate(item) for item in raw]
    base = base_model_of(lanes[0].model_id)
    return render_lanes_block(lanes, base_model_id=base, rpm=5, written_at=datetime.now(UTC))


def _without_lanes(data: dict[str, Any]) -> dict[str, Any]:
    out = dict(data)
    bedrock = dict(out.get("bedrock", {}))
    bedrock.pop("lanes", None)
    out["bedrock"] = bedrock
    return out


def write_lanes_config(report: LaneReport, path: Path) -> list[BedrockLane]:
    """Record the lanes that answered in ``path``, keeping the rest of the file and its comments."""
    if not report.probed:
        raise ConfigError("refusing to write unprobed lanes: run with --probe so only lanes that answer are recorded")
    lanes = report.lanes()
    if not lanes:
        raise ConfigError("no lane answered the probe; refusing to write an empty lane list")
    try:
        original = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        original = ""
    try:
        before = tomllib.loads(original)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path} is not valid TOML; not touching it: {exc}") from exc
    not_used = [f"{c.region} {c.model_id}: {c.probe_kind or 'no answer'}" for c in report.candidates if not c.probe_ok]
    not_used += [f"{r.region}: listing failed ({r.error_code})" for r in report.regions if not r.listed]
    block = render_lanes_block(
        lanes,
        base_model_id=report.base_model_id,
        rpm=report.rpm_per_lane,
        written_at=report.discovered_at,
        not_used=not_used,
    )
    updated = replace_lanes_block(original, block)
    after = tomllib.loads(updated)
    written = [BedrockLane.model_validate(item) for item in after.get("bedrock", {}).get("lanes", [])]
    if written != lanes or _without_lanes(after) != _without_lanes(before):
        raise ConfigError(f"lane block would change other settings in {path}; edit the file by hand")
    atomic_write_text(path, updated)
    return lanes
