"""Agentverse agent insights and Glasser datasets.

Agentverse search and insights answer without a key (verified 2026-12-18); a key, when
configured, is sent as a bearer token. Glasser's public catalog is free; paid runs stay disabled
unless SNOWBANK_GLASSER_ALLOW_RUNS=1, and even then every run is capped by
SNOWBANK_GLASSER_MAX_CHARGE_USD.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from snowbank_core.config import DataMode
from snowbank_core.errors import SourceNotConfigured
from snowbank_core.glasser import GLASSER, dollars, paid_run, run_policy
from snowbank_core.schemas import DataStatus
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from marketgrid.adapters.common import Collector, num
from marketgrid.registry import ASSETS, VenueSymbol, agent_id
from marketgrid.schemas import InstrumentKind, MarketField, Network, Venue

F = MarketField
AGENTVERSE = "https://agentverse.ai/v1"
QUOTE_PROVIDER = "anyapi"
QUOTE_ENDPOINT = "/google_finance.quote"
_FINANCE_WORDS = ("stock", "quote", "crypto", "price", "market data", "sec ", "edgar", "finance", "ticker")


def _agentverse_headers(col: Collector) -> dict[str, str] | None:
    key = col.ctx.settings.secret("AGENTVERSE_API_KEY")
    return {"Authorization": f"Bearer {key.get_secret_value()}"} if key else None


def agentverse_search(col: Collector, text: str, limit: int = 5) -> tuple[SourcePayload, list[dict[str, Any]]]:
    payload = col.post_json(
        "agentverse",
        f"search:{text.lower()}:{limit}",
        f"{AGENTVERSE}/search/agents",
        {"search_text": text, "limit": limit, "sort": "relevancy"},
        headers=_agentverse_headers(col),
    )
    if not payload.ok or not isinstance(payload.data, dict):
        return payload, []
    return payload, [a for a in payload.data.get("agents") or [] if isinstance(a, dict)]


def agentverse_listing(col: Collector, payload: SourcePayload, entry: dict[str, Any], requested_by: str) -> None:
    """Marketplace listing signals from the search result: Agentverse-wide interactions, rating, status."""
    address = str(entry.get("address"))
    sym = VenueSymbol(Venue.AGENTVERSE, InstrumentKind.AGENT, Network.MAINNET, address, None, None, agent_id(address))
    for key, field, units in (
        ("total_interactions", "listing_total_interactions", "interactions"),
        ("recent_interactions", "listing_recent_interactions", "interactions"),
        ("rating", "listing_rating", "rating (0-5)"),
    ):
        col.observe(
            payload,
            sym,
            field=field,
            raw=entry.get(key),
            units=units,
            market_field=F.AGENT_INSIGHTS,
            raw_field=f"agents[address={address}].{key}",
            note="Agentverse search listing; aggregate without a source timestamp",
            mapping_method="discovery",
        )
    col.extras.setdefault("agent_listing", {})[sym.instrument_id] = {
        "name": entry.get("name"),
        "status": entry.get("status"),
        "unresponsive": entry.get("unresponsive"),
        "last_updated": entry.get("last_updated"),
        "observation_ids": [f"obs:{sym.instrument_id}:listing_total_interactions"],
    }


def agentverse_insights(col: Collector, address: str, requested_by: str, name: str | None = None) -> None:
    sym = VenueSymbol(Venue.AGENTVERSE, InstrumentKind.AGENT, Network.MAINNET, address, None, None, agent_id(address))
    p = col.get_json(
        "agentverse",
        f"insights:{address}:mainnet",
        f"{AGENTVERSE}/search/analytics/insights/{address}",
        params={"contract": "mainnet"},
        headers=_agentverse_headers(col),
    )
    if not p.ok:
        col.register(sym, status="unavailable", resolution="explicit_request", requested_by=requested_by, note=p.error)
        return
    d = p.data or {}
    col.register(
        sym,
        status="resolved",
        resolution="explicit_request",
        requested_by=requested_by,
        title=name or f"Agentverse agent {address[:16]}…",
    )
    note = "Agentverse analytics; values are aggregates without a source timestamp"
    fields = [
        ("asi1_total_interactions", "interactions"),
        ("asi1_recent_interactions", "interactions"),
        ("asi1_recent_success_interactions", "interactions"),
        ("asi1_recent_timedout_interactions", "interactions"),
        ("recent_uptime", "ratio (non-timeout share)"),
        ("avg_response_time", "unspecified units (undocumented)"),
        ("rating", "rating (0-5)"),
        ("interactions_score", "score"),
    ]
    for key, units in fields:
        col.observe(
            p,
            sym,
            field=key,
            raw=d.get(key),
            units=units,
            market_field=F.AGENT_INSIGHTS,
            raw_field=key,
            note=note,
            mapping_method="explicit_request",
        )


def _glasser_headers(col: Collector) -> dict[str, str] | None:
    key = col.ctx.settings.secret("GLASSER_API_KEY")
    return {"Authorization": f"Bearer {key.get_secret_value()}"} if key else None


def _price_cap(entry: dict[str, Any]) -> Decimal | None:
    """Only a flat amount or a metered upper bound can authorize a run."""
    rule = (entry.get("price") or {}).get("rule") or {}
    if rule.get("type") == "metered":
        return dollars(rule.get("cap_usd"))
    if rule.get("type") == "flat":
        return dollars(rule.get("amount_usd"))
    return None


def _quote_candidates(col: Collector) -> list[dict[str, Any]]:
    """Free discovery of stock-quote endpoints: endpoints/search with a key, else the public catalog.

    Replay modes (fixture, cached) try the recorded search first whether or not a key is configured here, so a
    replay does not depend on local secrets."""
    replay = col.ctx.settings.data_mode in (DataMode.FIXTURE, DataMode.CACHED)
    if replay or _glasser_headers(col) is not None:
        p = col.post_json(
            "glasser",
            "endpoints:search:stock-quote",
            f"{GLASSER}/v1/endpoints/search",
            {
                "use_case": "real-time stock quote for a US equity ticker",
                "query": "AnyAPI Google Finance stock quote",
                "limit": 8,
            },
            headers=_glasser_headers(col),
        )
        if p.ok and isinstance(p.data, dict):
            if p.status is DataStatus.LIVE:
                col.extras["glasser_task"] = p.data.get("task_id")
            return [
                e
                for e in p.data.get("data") or []
                if "quote" in f"{e.get('name')} {e.get('endpoint')}".lower() or "price" in f"{e.get('name')}".lower()
            ]

    def live() -> LiveFetch:
        data, result = col.http.get_json(f"{GLASSER}/public/catalog", source="glasser")
        entries = data.get("entries", []) if isinstance(data, dict) else []
        keep = [
            {
                k: e.get(k)
                for k in ("provider", "endpoint", "name", "description", "category", "price_usd", "price_unit")
            }
            for e in entries
            if any(
                w in f"{e.get('name', '')} {e.get('description', '')} {e.get('category', '')}".lower()
                for w in _FINANCE_WORDS
            )
        ]
        return LiveFetch(
            {
                "endpoint_count": data.get("endpoint_count") if isinstance(data, dict) else None,
                "filter": f"name/description/category mentions any of {list(_FINANCE_WORDS)}",
                "entries": keep,
            },
            result.url,
            result.latency_ms,
        )

    p = col.fetch("glasser", "public:catalog:finance", live)
    if not p.ok or not isinstance(p.data, dict):
        return []
    return [e for e in p.data.get("entries", []) if "quote" in f"{e.get('name')} {e.get('endpoint')}".lower()]


def glasser_reference(col: Collector, asset: str, requested_by: str) -> None:
    """Equity reference quote for an equity perp (e.g. NVDA) through Glasser.

    Discovery, inspection and balance are free. The quote itself is a paid run: it executes live only with
    GLASSER_API_KEY, SNOWBANK_GLASSER_ALLOW_RUNS=1, a per-run cap (SNOWBANK_GLASSER_MAX_CHARGE_USD, default
    0.05) and a cumulative budget (SNOWBANK_GLASSER_BUDGET_USD, default 0.25) tracked in a local ledger.
    Fixture and cached modes replay recorded runs without spending anything.
    """
    info = ASSETS.get(asset)
    if info is None or info.asset_class != "equity":
        return
    cands = _quote_candidates(col)
    priced = sorted(
        ((c, _price_cap(c)) for c in cands),
        key=lambda cp: (
            cp[1] if cp[1] is not None else Decimal("Infinity"),
            f"{cp[0].get('provider')}{cp[0].get('endpoint')}",
        ),
    )
    for c, cap in priced[:3]:
        ident = f"{c.get('provider')}{c.get('endpoint')}"
        sym = VenueSymbol(Venue.GLASSER, InstrumentKind.DATASET, None, ident, asset, "USD", f"dataset:glasser:{ident}")
        col.register(
            sym,
            status="resolved",
            resolution="discovery",
            requested_by=requested_by,
            title=f"{c.get('name')} via Glasser ({c.get('provider')})",
            note="paid endpoint; "
            + (f"maximum charge {cap:g} USD per run" if cap is not None else "price per run not published")
            + " (Glasser endpoint search/catalog)",
        )
    allow, max_charge, budget = run_policy(col.ctx)
    # Never guess the contract of the cheapest search result.
    provider, endpoint = QUOTE_PROVIDER, QUOTE_ENDPOINT
    ident = provider + endpoint
    task = col.extras.get("glasser_task")
    col.extras.setdefault("glasser", {})[asset] = {
        "candidates": [f"{c.get('provider')}{c.get('endpoint')}" for c, _ in priced[:3]],
        "paid_runs_enabled": allow and _glasser_headers(col) is not None,
    }
    venue_symbol = f"{asset}:{info.exchange}" if info.exchange else asset
    sym = VenueSymbol(
        Venue.GLASSER,
        InstrumentKind.DATASET,
        Network.MAINNET,
        venue_symbol,
        asset,
        "USD",
        f"{asset}-USD:quote:glasser-{provider}",
    )
    inspect = col.post_json(
        "glasser",
        f"endpoints:inspect:{ident}",
        f"{GLASSER}/v1/endpoints/inspect",
        {"provider": provider, "endpoint": endpoint, **({"task_id": task} if task else {})},
        headers=_glasser_headers(col),
    )

    def live() -> LiveFetch:
        headers = _glasser_headers(col)
        if headers is None or not allow:
            raise SourceNotConfigured(
                "Glasser paid runs are disabled (needs GLASSER_API_KEY and SNOWBANK_GLASSER_ALLOW_RUNS=1)",
                source="glasser",
            )
        contract = inspect.data if inspect.status is DataStatus.LIVE and isinstance(inspect.data, dict) else {}
        cap = _price_cap(contract)
        if (contract.get("provider"), contract.get("endpoint")) != (provider, endpoint) or cap is None:
            raise SourceNotConfigured("Glasser quote contract or price ceiling unavailable", source="glasser")
        if cap > max_charge or cap > budget:
            raise SourceNotConfigured("Glasser quote exceeds the configured cap or budget", source="glasser")
        bal, _ = col.http.get_json(f"{GLASSER}/v1/balance", source="glasser", headers=headers)
        balance = dollars((bal or {}).get("available_usd"))
        if balance is None or balance < cap:
            raise SourceNotConfigured("Glasser available balance is below the run price", source="glasser")
        return paid_run(
            col.ctx, provider=provider, endpoint=endpoint, inputs={"symbol": venue_symbol}, price=cap, task_id=task
        )

    p = col.fetch("glasser", f"run:{ident}:{venue_symbol}", live)
    record = p.data if p.ok and isinstance(p.data, dict) else {}
    quote = _stock_quote(record, asset, info.exchange)
    col.register(
        sym,
        status="resolved" if quote else "unavailable",
        resolution="discovery",
        requested_by=requested_by,
        title=f"{asset} stock quote via Glasser {ident}",
        note=None if quote else p.error or "no timestamped USD quote for the requested listing",
    )
    if not quote:
        return
    # The same paid response contains the full session range. Keep field-level provenance.
    low, high = num(quote.get("dayLow")), num(quote.get("dayHigh"))
    fields = {"price": "last_price", "previousClose": "previous_close"}
    if low is not None and high is not None and 0 < low <= high:
        fields.update(dayLow="day_low", dayHigh="day_high")
    for raw, field in fields.items():
        value = num(quote.get(raw))
        if value is not None and value > 0:
            col.observe(
                p,
                sym,
                field=field,
                raw=quote[raw],
                units="USD",
                market_field=F.PRICE,
                raw_field=f"output.output.data.items[0].{raw}",
                source_ts=quote["asOfUtc"],
                mapping_method="discovery",
                note=f"Google Finance via AnyAPI, paid Glasser run (charge {record.get('charge_usd')} USD). "
                "Timestamp is the quote as-of time, not the time of each extreme or previous close.",
            )


def _stock_quote(run: dict[str, Any], asset: str, exchange: str | None) -> dict[str, Any] | None:
    """Reject provider errors, ambiguous listings and unrelated nested prices."""
    if run.get("status") != "COMPLETED" or (run.get("provider"), run.get("endpoint")) != (
        QUOTE_PROVIDER,
        QUOTE_ENDPOINT,
    ):
        return None
    try:
        result = run["output"]["output"]
        items = result["data"]["items"]
    except (KeyError, TypeError):
        return None
    if result.get("found") is False or not isinstance(items, list) or len(items) != 1 or not isinstance(items[0], dict):
        return None
    item = items[0]
    if (
        item.get("symbol") != asset
        or item.get("currency") != "USD"
        or (exchange and item.get("exchange") != exchange)
        or parse_timestamp(item.get("asOfUtc")) is None
        or (num(item.get("price")) or 0) <= 0
    ):
        return None
    return item
