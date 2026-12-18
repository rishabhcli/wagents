"""Glasser company/industry research adapter.

Free endpoints (endpoint search) need ``GLASSER_API_KEY``. Paid runs (web/news research) cost
money, so they stay disabled unless ``SNOWBANK_GLASSER_ALLOW_RUNS=1``; each run then carries a
``max_charge`` no higher than ``SNOWBANK_GLASSER_MAX_CHARGE_USD`` (default 0.05).
"""

from __future__ import annotations

import uuid

from snowbank_core.errors import SourceNotConfigured
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from thesislab.adapters.common import Document, as_float, strip_html

GLASSER = "https://api.glasser.ai"


def runs_allowed(ctx: RunContext) -> tuple[bool, float]:
    allow = ctx.settings.secret("SNOWBANK_GLASSER_ALLOW_RUNS") or None
    allowed = allow is not None and allow.get_secret_value().strip().lower() in {"1", "true", "yes"}
    cap_secret = ctx.settings.secret("SNOWBANK_GLASSER_MAX_CHARGE_USD")
    cap = as_float(cap_secret.get_secret_value()) if cap_secret else None
    return allowed, min(cap if cap is not None else 0.05, 0.25)


def parse_glasser_research(data: object, payload: SourcePayload, query: str) -> list[Document]:
    if not isinstance(data, dict):
        raise ValueError("Glasser response must be an object")
    output = data.get("output") or {}
    items = output.get("results") or output.get("items") or []
    docs = []
    for i, item in enumerate(items):
        title = (item.get("title") or "").strip()
        text = strip_html(item.get("snippet") or item.get("text") or item.get("description"))
        if not title:
            continue
        published = parse_timestamp(item.get("published_at") or item.get("date"))
        docs.append(
            Document(
                source_id=f"glasser:{data.get('id', 'run')}:{i}",
                source="glasser",
                title=title,
                text=text,
                text_basis="summary" if text else "metadata_only",
                payload=payload,
                year=published.year if published else None,
                venue=f"Glasser web research: {query}",
                url=item.get("url") or item.get("link"),
                published=published,
            )
        )
    return docs


def glasser_research(ctx: RunContext, query: str) -> tuple[list[Document], SourcePayload]:
    key = ctx.settings.secret("GLASSER_API_KEY")
    allowed, cap = runs_allowed(ctx)

    def live() -> LiveFetch:
        if key is None:
            raise SourceNotConfigured("GLASSER_API_KEY is not set", source="glasser")
        if not allowed:
            raise SourceNotConfigured(
                "Glasser research runs are paid; set SNOWBANK_GLASSER_ALLOW_RUNS=1 to enable (capped per run)",
                source="glasser",
            )
        data, res = ctx.http.post_json(
            f"{GLASSER}/v1/solutions/gtm/web_research",
            source="glasser",
            headers={"Authorization": f"Bearer {key.get_secret_value()}", "Idempotency-Key": str(uuid.uuid4())},
            json_body={"action": "news", "query": query, "limit": 8, "max_charge": f"{cap:.2f}"},
        )
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("glasser", f"news:{query}", live)
    if not payload.ok:
        return [], payload
    try:
        return parse_glasser_research(payload.data, payload, query), payload
    except ValueError as exc:
        ctx.notice("warning", "glasser_unparseable", f"Glasser: {exc}", ["glasser"])
        return [], payload
