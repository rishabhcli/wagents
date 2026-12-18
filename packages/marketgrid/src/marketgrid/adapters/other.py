"""Agentverse agent insights and Glasser datasets.

Agentverse search and insights answer without a key (verified 2026-12-18); a key, when
configured, is sent as a bearer token. Glasser's public catalog is free; paid runs stay disabled
unless SNOWBANK_GLASSER_ALLOW_RUNS=1, and even then every run is capped by
SNOWBANK_GLASSER_MAX_CHARGE_USD.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from snowbank_core.config import DataMode
from snowbank_core.errors import SourceFetchError, SourceNotConfigured
from snowbank_core.sources import LiveFetch, SourcePayload

from marketgrid.adapters.common import Collector
from marketgrid.registry import ASSETS, VenueSymbol, agent_id
from marketgrid.schemas import InstrumentKind, MarketField, Network, Venue

F = MarketField
AGENTVERSE = "https://agentverse.ai/v1"
GLASSER = "https://api.glasser.ai"
_FINANCE_WORDS = ("stock", "quote", "crypto", "price", "market data", "sec ", "edgar", "finance", "ticker")


def _flag(col: Collector, name: str) -> str | None:
    value = col.ctx.settings.secret(name)
    return value.get_secret_value().strip() if value else None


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


def _price_cap(entry: dict[str, Any]) -> float | None:
    """Maximum charge of one run from a Glasser price rule (cap for metered, amount for flat)."""
    price = entry.get("price") or {}
    rule = price.get("rule") or {}
    for key in ("cap_usd", "amount_usd", "base_usd"):
        if rule.get(key) is not None:
            try:
                return float(rule[key])
            except (TypeError, ValueError):
                return None
    try:
        raw = entry.get("price_usd")
        return float(str(raw)) if raw is not None else None
    except (TypeError, ValueError):
        return None


def _spend_ledger(col: Collector) -> Path:
    return col.ctx.settings.home / "marketgrid" / "glasser_spend.json"


def _spent(col: Collector) -> float:
    try:
        rows = json.loads(_spend_ledger(col).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0.0
    return float(sum(float(r.get("charge_usd") or 0) for r in rows))


def _record_spend(col: Collector, entry: dict[str, Any]) -> None:
    path = _spend_ledger(col)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        rows = []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=1), encoding="utf-8")


def _quote_candidates(col: Collector, requested_by: str) -> list[dict[str, Any]]:
    """Free discovery of stock-quote endpoints: endpoints/search with a key, else the public catalog.

    Replay modes (fixture, cached) try the recorded search first whether or not a key is configured here, so a
    replay does not depend on local secrets."""
    replay = col.ctx.settings.data_mode in (DataMode.FIXTURE, DataMode.CACHED)
    if replay or _glasser_headers(col) is not None:
        p = col.post_json(
            "glasser",
            "endpoints:search:stock-quote",
            f"{GLASSER}/v1/endpoints/search",
            {"use_case": "real-time stock quote for a US equity ticker", "query": "stock quote", "limit": 8},
            headers=_glasser_headers(col),
        )
        if p.ok and isinstance(p.data, dict):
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
    cands = _quote_candidates(col, requested_by)
    priced = sorted(
        ((c, _price_cap(c)) for c in cands),
        key=lambda cp: (cp[1] if cp[1] is not None else 9e9, f"{cp[0].get('provider')}{cp[0].get('endpoint')}"),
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
    max_charge = float(_flag(col, "SNOWBANK_GLASSER_MAX_CHARGE_USD") or "0.05")
    budget = float(_flag(col, "SNOWBANK_GLASSER_BUDGET_USD") or "0.25")
    allow = _flag(col, "SNOWBANK_GLASSER_ALLOW_RUNS") == "1"
    chosen = next(
        (
            (c, cap)
            for c, cap in priced
            if cap is not None and cap <= max_charge and str(c.get("endpoint", "")).endswith("google_finance.quote")
        ),
        None,
    ) or next(((c, cap) for c, cap in priced if cap is not None and cap <= max_charge), None)
    col.extras.setdefault("glasser", {})[asset] = {
        "candidates": [f"{c.get('provider')}{c.get('endpoint')}" for c, _ in priced[:3]],
        "paid_runs_enabled": allow and _glasser_headers(col) is not None,
        "max_charge_usd": max_charge,
        "budget_usd": budget,
    }
    if chosen is None:
        return
    entry, cap = chosen
    provider, endpoint = str(entry.get("provider")), str(entry.get("endpoint"))
    venue_symbol = f"{asset}:{info.exchange}" if info.exchange and "google_finance" in endpoint else asset
    ident = f"{provider}{endpoint}"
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
        {"provider": provider, "endpoint": endpoint},
        headers=_glasser_headers(col),
    )
    sample = (inspect.data or {}).get("sample_input") if inspect.ok and isinstance(inspect.data, dict) else None
    key_name = next(iter(sample), "symbol") if isinstance(sample, dict) and sample else "symbol"
    run_input = {key_name: venue_symbol}

    def live() -> LiveFetch:
        headers = _glasser_headers(col)
        if headers is None or not allow:
            raise SourceNotConfigured(
                "Glasser paid runs are disabled (needs GLASSER_API_KEY and SNOWBANK_GLASSER_ALLOW_RUNS=1)",
                source="glasser",
            )
        if cap is None or cap > max_charge:
            raise SourceNotConfigured(
                f"run price cap {cap} exceeds SNOWBANK_GLASSER_MAX_CHARGE_USD={max_charge}", source="glasser"
            )
        if _spent(col) + cap > budget:
            raise SourceNotConfigured(
                f"Glasser budget {budget} USD would be exceeded (spent {_spent(col):.5f})", source="glasser"
            )
        bal, _ = col.http.get_json(f"{GLASSER}/v1/balance", source="glasser", headers=headers)
        if float((bal or {}).get("available_usd") or 0) < cap:
            raise SourceNotConfigured("Glasser available balance is below the run price", source="glasser")
        idem = str(uuid.uuid4())
        data, result = col.http.post_json(
            f"{GLASSER}/v1/runs",
            source="glasser",
            json_body={
                "provider": provider,
                "endpoint": endpoint,
                "input": run_input,
                "metadata": {"purpose": "marketgrid equity reference quote"},
            },
            headers={**headers, "Idempotency-Key": idem},
            max_retries=0,
        )
        run = data or {}
        for _ in range(20):
            if str(run.get("status", "")).upper() in {"COMPLETED", "FAILED", "STOPPED", "TIMED_OUT"}:
                break
            time.sleep(2)
            run, _ = col.http.get_json(f"{GLASSER}/v1/runs/{run.get('id')}", source="glasser", headers=headers)
        _record_spend(
            col,
            {
                "run_id": run.get("id"),
                "endpoint": ident,
                "charge_usd": run.get("charge_usd"),
                "status": run.get("status"),
                "at": col.ctx.clock.now().isoformat(),
            },
        )
        if str(run.get("status", "")).upper() != "COMPLETED":
            raise SourceFetchError(
                f"Glasser run ended with status {run.get('status')}: {run.get('failure')}", source="glasser"
            )
        return LiveFetch(
            {
                k: run.get(k)
                for k in (
                    "id",
                    "status",
                    "provider",
                    "endpoint",
                    "output",
                    "charge_usd",
                    "charge_basis",
                    "created_at",
                    "completed_at",
                )
            },
            result.url,
            result.latency_ms,
        )

    p = col.fetch("glasser", f"run:{ident}:{venue_symbol}", live)
    if not p.ok:
        col.register(
            sym,
            status="unavailable",
            resolution="discovery",
            requested_by=requested_by,
            title=f"{asset} stock quote via Glasser {ident}",
            note=p.error,
        )
        return
    price, path, ts = _find_price((p.data or {}).get("output"))
    col.register(
        sym,
        status="resolved" if price is not None else "unavailable",
        resolution="discovery",
        requested_by=requested_by,
        title=f"{asset} stock quote via Glasser {ident}",
        note=None if price is not None else "run output had no recognised last-price field",
    )
    if price is not None:
        col.observe(
            p,
            sym,
            field="last_price",
            raw=price,
            units="USD",
            market_field=F.PRICE,
            raw_field=f"output{path}",
            source_ts=ts,
            mapping_method="discovery",
            note=f"equity reference quote from a paid Glasser run (charge {(p.data or {}).get('charge_usd')} USD); "
            "stock-exchange price, may be outside regular trading hours",
        )


_PRICE_KEYS = (
    "price",
    "last_price",
    "lastprice",
    "regular_market_price",
    "regularmarketprice",
    "last",
    "current_price",
)
_TIME_KEYS = ("timestamp", "time", "last_trade_time", "updated_at", "as_of", "asofutc", "market_time")


def _find_price(output: Any, path: str = "") -> tuple[float | None, str, Any]:
    """Depth-first search for a last-price field in a Glasser run output."""
    if isinstance(output, dict):
        ts = next((output[k] for k in output if k.lower() in _TIME_KEYS), None)
        for k, v in output.items():
            if k.lower() in _PRICE_KEYS and not isinstance(v, dict | list):
                from marketgrid.adapters.common import num

                value = num(v)
                if value is not None and value > 0:
                    return value, f"{path}.{k}", ts
        for k, v in output.items():
            if isinstance(v, dict | list):
                value, sub, sub_ts = _find_price(v, f"{path}.{k}")
                if value is not None:
                    return value, sub, sub_ts or ts
    elif isinstance(output, list):
        for i, v in enumerate(output[:5]):
            value, sub, sub_ts = _find_price(v, f"{path}[{i}]")
            if value is not None:
                return value, sub, sub_ts
    return None, "", None
