"""Glasser company/industry research adapter: news search through Glasser's metered run API.

Route: ``POST /v1/runs`` with provider ``serper`` and endpoint ``/news`` (Google News: title, link,
source, date and snippet for about ten articles; listed at a flat $0.001 per call). Before every run
the listed price is read from the free ``POST /v1/endpoints/inspect`` endpoint and the run is refused
unless the price is a flat amount within the per-run cap; the run also carries ``max_charge_usd`` so
Glasser enforces the cap server-side. (The normalised ``/v1/solutions/gtm/web_research`` news route
rejects ``max_charge_usd``, so it is not used.)

Glasser runs cost money, so they are disabled unless ``SNOWBANK_GLASSER_ALLOW_RUNS=1``. When
enabled, the per-run cap is ``SNOWBANK_GLASSER_MAX_CHARGE_USD`` (default 0.05, hard ceiling 0.25),
and a spend ledger at ``<home>/thesislab/glasser_spend.json`` refuses new runs once
``SNOWBANK_GLASSER_BUDGET_USD`` (default 0.25) could be exceeded.
"""

from __future__ import annotations

import json
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from snowbank_core.errors import SourceFetchError, SourceNotConfigured
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from thesislab.adapters.common import Document, as_float, strip_html

GLASSER = "https://api.glasser.ai"
NEWS_PROVIDER = "serper"
NEWS_ENDPOINT = "/news"
DONE = {"COMPLETED", "SUCCEEDED", "SUCCESS", "DONE"}
PENDING = {"QUEUED", "RUNNING", "PENDING", "IN_PROGRESS"}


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


def _news_items(data: dict[str, Any]) -> list[dict[str, Any]]:
    output = data.get("output")
    if isinstance(output, dict):
        for key in ("news", "items", "results", "articles"):
            if isinstance(output.get(key), list):
                return [i for i in output[key] if isinstance(i, dict)]
    if isinstance(output, list):
        return [i for i in output if isinstance(i, dict)]
    return []


_UNITS = {"minute": 60, "min": 60, "hour": 3600, "day": 86400, "week": 7 * 86400, "month": 30 * 86400}


def _published(value: Any, reference: datetime | None) -> datetime | None:
    """Absolute timestamps, ``Dec 16, 2026`` style dates, or ``21 hours ago`` relative to the run time."""
    stamp = parse_timestamp(value) if isinstance(value, str) and value[:1].isdigit() and "-" in value else None
    if stamp is not None:
        return stamp
    if not isinstance(value, str):
        return None
    text = value.strip()
    for fmt in ("%b %d, %Y", "%d %b %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
    parts = text.lower().split()
    if reference is not None and len(parts) == 3 and parts[2] == "ago" and parts[0].isdigit():
        unit = parts[1].rstrip("s")
        if unit in _UNITS:
            return reference - timedelta(seconds=int(parts[0]) * _UNITS[unit])
    return None


def parse_glasser_news(data: Any, payload: SourcePayload, query: str, limit: int = 8) -> list[Document]:
    """News results become one document per article when articles carry snippets; headline-only results
    (Google News via Serper returns title, source and date) become a single headline digest, so the
    extractor can quote headlines verbatim."""
    if not isinstance(data, dict):
        raise ValueError("Glasser response must be an object")
    reference = parse_timestamp(data.get("completed_at") or data.get("created_at"))
    run_id = str(data.get("id", "run"))
    articles = []
    for item in _news_items(data):
        title = strip_html(item.get("title")).strip()
        if title:
            text = strip_html(item.get("snippet") or item.get("description") or item.get("text"))
            published = _published(item.get("date") or item.get("published_at") or item.get("age"), reference)
            articles.append((title, text, published, item))
        if len(articles) >= limit:
            break
    venue = f"Google News via Glasser ({NEWS_PROVIDER}{NEWS_ENDPOINT})"
    if any(text for _, text, _, _ in articles):
        return [
            Document(
                source_id=f"glasser:{run_id}:{i}",
                source="glasser",
                title=title,
                text=text,
                text_basis="summary" if text else "metadata_only",
                payload=payload,
                year=published.year if published else None,
                venue=f"{item.get('source') or 'news'}; {venue}",
                url=item.get("link") or item.get("url"),
                published=published,
            )
            for i, (title, text, published, item) in enumerate(articles)
        ]
    if not articles:
        return []
    lines = []
    for title, _, published, item in articles:
        when = published.strftime("%Y-%m-%d") if published else str(item.get("date") or "undated")
        lines.append(f"{title} ({item.get('source') or 'unknown outlet'}, {when})")
    dates = [p for _, _, p, _ in articles if p is not None]
    latest = max(dates) if dates else None
    return [
        Document(
            source_id=f"glasser:{run_id}:headlines",
            source="glasser",
            title=f'Industry news headlines for "{query}" ({len(articles)} articles)',
            text="\n".join(lines),
            text_basis="summary",
            payload=payload,
            year=latest.year if latest else None,
            venue=venue,
            url=str(data.get("run_url") or "") or None,
            published=latest,
        )
    ]


def listed_price(ctx: RunContext, auth: dict[str, str]) -> float:
    """Flat per-call price of the news endpoint from the free inspect endpoint (refuses non-flat pricing)."""
    data, _ = ctx.http.post_json(
        f"{GLASSER}/v1/endpoints/inspect",
        source="glasser",
        headers=auth,
        json_body={"provider": NEWS_PROVIDER, "endpoint": NEWS_ENDPOINT},
    )
    rule = ((data or {}).get("price") or {}).get("rule") or {}
    price = as_float(rule.get("amount_usd"))
    if rule.get("type") != "flat" or price is None:
        raise SourceFetchError(
            f"Glasser {NEWS_PROVIDER}{NEWS_ENDPOINT} has no flat listed price; refusing a paid run", source="glasser"
        )
    return price


def _charge(data: dict[str, Any], fallback: float) -> float:
    for key in ("charge_usd", "charged_usd", "cost_usd", "amount_usd"):
        value = as_float(data.get(key))
        if value is not None:
            return value
    billing = data.get("billing") or data.get("charge") or {}
    if isinstance(billing, dict):
        for key in ("charge_usd", "amount_usd", "total_usd"):
            value = as_float(billing.get(key))
            if value is not None:
                return value
    return fallback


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
            raise SourceNotConfigured(f"Glasser budget reached (${spent:.3f} of ${budget:.2f})", source="glasser")
        auth = {"Authorization": f"Bearer {key.get_secret_value().strip()}"}
        price = listed_price(ctx, auth)
        if price > cap:
            raise SourceNotConfigured(
                f"Glasser {NEWS_PROVIDER}{NEWS_ENDPOINT} lists ${price:.4f} per call, above the ${cap:.2f} cap",
                source="glasser",
            )
        data, res = ctx.http.post_json(
            f"{GLASSER}/v1/runs",
            source="glasser",
            headers={**auth, "Idempotency-Key": str(uuid.uuid4())},
            json_body={
                "provider": NEWS_PROVIDER,
                "endpoint": NEWS_ENDPOINT,
                "input": {"q": query},
                "max_charge_usd": f"{cap:.2f}",
            },
            max_retries=0,  # never repeat a paid call automatically
        )
        run_id = str((data or {}).get("id") or (data or {}).get("run_id") or "")
        deadline = time.monotonic() + 45
        while (
            isinstance(data, dict)
            and str(data.get("status", "")).upper() in PENDING
            and run_id
            and time.monotonic() < deadline
        ):
            time.sleep(2)
            data, _ = ctx.http.get_json(f"{GLASSER}/v1/runs/{run_id}", source="glasser", headers=auth)
        record = data if isinstance(data, dict) else {}
        ledger.add(run_id, _charge(record, price), query)
        status = str(record.get("status", "")).upper()
        if status not in DONE and not (not status and _news_items(record)):
            failure = record.get("failure") or record.get("error") or status or "no status"
            raise SourceFetchError(f"Glasser run did not complete: {failure}", source="glasser", endpoint=res.url)
        return LiveFetch(data=record, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("glasser", f"{NEWS_PROVIDER}_news:{query}", live)
    if not payload.ok:
        return [], payload
    try:
        return parse_glasser_news(payload.data, payload, query, limit), payload
    except ValueError as exc:
        ctx.notice("warning", "glasser_unparseable", f"Glasser: {exc}", ["glasser"])
        return [], payload


glasser_research = glasser_news
