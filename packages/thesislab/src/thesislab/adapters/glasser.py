"""Glasser company/industry research adapter (news via ``POST /v1/solutions/gtm/web_research``).

Glasser runs cost money, so they are disabled unless ``SNOWBANK_GLASSER_ALLOW_RUNS=1``. When
enabled, every run carries ``max_charge_usd`` ≤ ``SNOWBANK_GLASSER_MAX_CHARGE_USD`` (default 0.05,
hard ceiling 0.25), and a spend ledger at ``<home>/thesislab/glasser_spend.json`` refuses new runs
once ``SNOWBANK_GLASSER_BUDGET_USD`` (default 0.25) has been charged.
"""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from snowbank_core.errors import SourceFetchError, SourceNotConfigured
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from thesislab.adapters.common import Document, as_float, strip_html

GLASSER = "https://api.glasser.ai"


def _setting(ctx: RunContext, name: str) -> str | None:
    value = ctx.settings.secret(name)
    return value.get_secret_value().strip() if value is not None else None


def run_policy(ctx: RunContext) -> tuple[bool, float, float]:
    """(runs allowed, per-run cap, total budget)."""
    allowed = (_setting(ctx, "SNOWBANK_GLASSER_ALLOW_RUNS") or "").lower() in {"1", "true", "yes"}
    cap = as_float(_setting(ctx, "SNOWBANK_GLASSER_MAX_CHARGE_USD"))
    budget = as_float(_setting(ctx, "SNOWBANK_GLASSER_BUDGET_USD"))
    return allowed, min(cap if cap is not None else 0.05, 0.25), min(budget if budget is not None else 0.25, 1.0)


class SpendLedger:
    def __init__(self, ctx: RunContext) -> None:
        self.path = ctx.settings.home / "thesislab" / "glasser_spend.json"

    def spent(self) -> float:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return 0.0
        return float(sum(as_float(r.get("charge_usd")) or 0.0 for r in data.get("runs", [])))

    def add(self, run_id: str, charge: float, query: str) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {"runs": []}
        data["runs"].append({"run_id": run_id, "charge_usd": charge, "query": query})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def parse_glasser_news(data: Any, payload: SourcePayload, query: str) -> list[Document]:
    if not isinstance(data, dict):
        raise ValueError("Glasser response must be an object")
    output = data.get("output") or {}
    items = output.get("items") or output.get("results") or []
    docs = []
    for i, item in enumerate(items):
        title = (item.get("title") or "").strip()
        text = strip_html(item.get("snippet") or item.get("text"))
        if not title:
            continue
        published = parse_timestamp(item.get("published_at"))
        docs.append(
            Document(
                source_id=f"glasser:{data.get('id', 'run')}:{i}",
                source="glasser",
                title=title,
                text=text,
                text_basis="summary" if text else "metadata_only",
                payload=payload,
                year=published.year if published else None,
                venue=f"{item.get('source') or 'news'} via Glasser",
                url=item.get("url"),
                published=published,
            )
        )
    return docs


def glasser_news(ctx: RunContext, query: str, limit: int = 8) -> tuple[list[Document], SourcePayload]:
    key = ctx.settings.secret("GLASSER_API_KEY")
    allowed, cap, budget = run_policy(ctx)
    ledger = SpendLedger(ctx)

    def live() -> LiveFetch:
        if key is None:
            raise SourceNotConfigured("GLASSER_API_KEY is not set", source="glasser")
        if not allowed:
            raise SourceNotConfigured(
                "Glasser runs are paid; set SNOWBANK_GLASSER_ALLOW_RUNS=1 to enable (capped per run and in total)",
                source="glasser",
            )
        spent = ledger.spent()
        if spent + cap > budget:
            raise SourceNotConfigured(f"Glasser budget reached (${spent:.2f} of ${budget:.2f})", source="glasser")
        headers = {"Authorization": f"Bearer {key.get_secret_value()}", "Idempotency-Key": str(uuid.uuid4())}
        data, res = ctx.http.post_json(
            f"{GLASSER}/v1/solutions/gtm/web_research",
            source="glasser",
            headers=headers,
            json_body={"action": "news", "query": query, "limit": limit, "max_charge_usd": f"{cap:.2f}"},
            max_retries=0,
        )
        run_id = str((data or {}).get("id") or "")
        deadline = time.monotonic() + 45
        while (
            isinstance(data, dict)
            and data.get("status") in {"QUEUED", "RUNNING"}
            and run_id
            and time.monotonic() < deadline
        ):
            time.sleep(2)
            data, _ = ctx.http.get_json(
                f"{GLASSER}/v1/runs/{run_id}",
                source="glasser",
                headers={"Authorization": f"Bearer {key.get_secret_value()}"},
            )
        charge = as_float((data or {}).get("charge_usd")) or 0.0
        ledger.add(run_id, charge, query)
        if not isinstance(data, dict) or data.get("status") != "COMPLETED":
            failure = (data or {}).get("failure") or (data or {}).get("error")
            raise SourceFetchError(f"Glasser run did not complete: {failure}", source="glasser", endpoint=res.url)
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("glasser", f"news:{query}:limit={limit}", live)
    if not payload.ok:
        return [], payload
    try:
        return parse_glasser_news(payload.data, payload, query), payload
    except ValueError as exc:
        ctx.notice("warning", "glasser_unparseable", f"Glasser: {exc}", ["glasser"])
        return [], payload


glasser_research = glasser_news
