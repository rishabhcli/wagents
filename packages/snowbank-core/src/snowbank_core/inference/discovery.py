"""Bedrock model discovery and explicit model selection.

Selection policy (recorded in config/inference.toml with the reason):
1. Claude Opus 4.6 when it is listed, ACTIVE and (if probed) actually invocable — the operator's
   stated preference.
2. Otherwise the strongest available Claude model by ``STRENGTH_ORDER``.

Model IDs are never guessed: only IDs returned by ListFoundationModels / ListInferenceProfiles
in the configured account and region are eligible.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from snowbank_core.config import Settings
from snowbank_core.errors import ConfigError, InferenceProviderError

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
    """Persist the selection to config/inference.toml (no credentials are written)."""
    if report.selected is None or report.selected.invoke_id is None:
        raise ConfigError("discovery found no usable model; refusing to write an empty selection")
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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
