"""Markdown rendering helpers shared by product reports."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from datetime import datetime

from snowbank_core.schemas import DataStatus, InferenceSource, Notice, Provenance, RunMetadata
from snowbank_core.timeutil import iso

STATUS_LABEL = {
    DataStatus.LIVE: "LIVE",
    DataStatus.CACHED: "CACHED",
    DataStatus.FIXTURE: "FIXTURE",
    DataStatus.UNAVAILABLE: "UNAVAILABLE",
}


def esc(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    head = "| " + " | ".join(esc(h) for h in headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(esc(c) for c in row) + " |" for row in rows]
    return (
        "\n".join([head, sep, *body]) if body else head + "\n" + sep + "\n| " + " | ".join("—" for _ in headers) + " |"
    )


def num(value: float | None, digits: int = 2, *, sign: bool = False) -> str:
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "n/a"
    fmt = f"{{:{'+' if sign else ''},.{digits}f}}"
    return fmt.format(value)


def money(value: float | None, currency: str = "USD", digits: int = 2) -> str:
    if value is None or not math.isfinite(value):
        return "n/a"
    symbol = "$" if currency.upper() in {"USD", "USDC", "USDT"} else ""
    suffix = "" if symbol else f" {currency}"
    sign = "-" if value < 0 else ""
    return f"{sign}{symbol}{abs(value):,.{digits}f}{suffix}"


def pct(value: float | None, digits: int = 2, *, sign: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return "n/a"
    fmt = f"{{:{'+' if sign else ''}.{digits}f}}%"
    return fmt.format(value * 100)


def bps(value: float | None, digits: int = 1) -> str:
    if value is None or not math.isfinite(value):
        return "n/a"
    return f"{value * 10_000:.{digits}f} bps"


def ts(value: datetime | None) -> str:
    return iso(value) or "n/a"


def status(value: DataStatus | InferenceSource | str) -> str:
    raw = value.value if isinstance(value, DataStatus | InferenceSource) else str(value)
    return raw.upper()


def provenance_line(p: Provenance) -> str:
    parts = [f"{p.source} [{status(p.data_status)}{', synthetic' if p.synthetic else ''}]"]
    if p.endpoint:
        parts.append(p.endpoint)
    if p.document:
        parts.append(p.document)
    if p.source_timestamp:
        parts.append(f"source ts {ts(p.source_timestamp)}")
    if p.retrieved_at:
        parts.append(f"retrieved {ts(p.retrieved_at)}")
    if p.cache_age_seconds is not None:
        parts.append(f"cache age {p.cache_age_seconds:.0f}s")
    if p.fixture_id:
        parts.append(f"fixture {p.fixture_id}")
    return " · ".join(parts)


def notices_section(notices: Sequence[Notice]) -> str:
    if not notices:
        return "_No warnings._"
    icon = {"info": "ℹ️", "warning": "⚠️", "critical": "⛔"}
    return "\n".join(f"- {icon.get(n.level, '-')} **{n.code}**: {n.message}" for n in notices)


def metadata_section(meta: RunMetadata) -> str:
    counts = meta.inference.counts
    inference = ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "no calls"
    lines = [
        f"- Request `{meta.request_id}` · {meta.product} {meta.product_version} · schema {meta.schema_version}",
        f"- As of {ts(meta.as_of)} · started {ts(meta.started_at)} · {num(meta.duration_ms, 0)} ms",
        f"- Data mode `{meta.data_mode}` · inference mode `{meta.inference.configured_mode}` "
        f"(model `{meta.inference.model_id}`; calls: {inference})",
        f"- Code `{meta.code_version}` · config `{meta.config_fingerprint}` · input sha256 `{meta.input_sha256[:16]}…`",
    ]
    if meta.rng_seed is not None:
        lines.append(f"- Simulation seed `{meta.rng_seed}`")
    for call in meta.inference.calls:
        lines.append(
            f"  - inference `{call.task}` → {call.source.value}"
            + (f" ({call.model_id})" if call.model_id else "")
            + (f"; lane `{call.lane.label}`" if call.lane else "")
            + (f"; recorded {ts(call.recorded_at)}" if call.recorded_at else "")
            + (f"; note: {esc(call.error)}" if call.error else "")
        )
    return "\n".join(lines)
