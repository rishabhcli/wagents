"""Shared adapter machinery: memoised gateway fetches and provenance-carrying observations."""

from __future__ import annotations

import json
import math
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from snowbank_core.errors import SourceFetchError
from snowbank_core.http import HttpFetcher
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import DataStatus, Freshness
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from marketgrid.freshness import FUTURE_SKEW_TOLERANCE_S, assess, confidence
from marketgrid.registry import VenueSymbol
from marketgrid.schemas import (
    DerivedMetric,
    FeedFlag,
    InstrumentKind,
    MarketField,
    MarketGridRequest,
    Network,
    ObservedValue,
    ResolvedInstrument,
    SymbolMapping,
    Venue,
)


def num(raw: Any) -> float | None:
    """Parse a venue number. None, '', 'NaN', booleans and non-numeric strings are missing, never 0."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int | float):
        return float(raw) if math.isfinite(raw) else None
    if isinstance(raw, str):
        text = raw.strip().replace(",", "")
        if not text:
            return None
        try:
            value = float(text)
        except ValueError:
            return None
        return value if math.isfinite(value) else None
    return None


def compact(body: Any) -> str:
    return json.dumps(body, separators=(",", ":"), sort_keys=True)


@dataclass
class Book:
    instrument_id: str
    venue: Venue
    network: Network | None
    bids: list[tuple[float, float]]
    asks: list[tuple[float, float]]
    price_units: str
    size_units: str
    source_ts: datetime | None
    payload: SourcePayload
    raw_field: str
    bid_obs_id: str | None = None
    ask_obs_id: str | None = None


@dataclass
class CandleSeries:
    instrument_id: str
    venue: Venue
    interval_s: int
    times: list[datetime]
    closes: list[float]
    payload: SourcePayload
    last_obs_id: str | None = None
    periods_per_year: float | None = None


@dataclass
class FundingInfo:
    instrument_id: str
    venue: Venue
    network: Network | None
    asset: str
    rate_obs_id: str
    rate: float | None
    interval_hours: float | None
    interval_basis: str


@dataclass
class EventContract:
    instrument_id: str
    venue: Venue
    network: Network | None
    contract_id: str
    title: str
    asset: str | None
    rules_text: str
    structured: dict[str, Any]
    payload: SourcePayload
    close_time: datetime | None = None
    yes_bid_id: str | None = None
    yes_ask_id: str | None = None
    last_id: str | None = None
    group_key: str | None = None  # contracts sharing an expiry/series, for monotonicity checks
    source_url: str | None = None


@dataclass
class Collector:
    """Accumulates everything adapters observe during one run."""

    ctx: RunContext
    request: MarketGridRequest
    as_of: datetime
    observations: dict[str, ObservedValue] = field(default_factory=dict)
    books: list[Book] = field(default_factory=list)
    metrics: list[DerivedMetric] = field(default_factory=list)
    candles: list[CandleSeries] = field(default_factory=list)
    funding: list[FundingInfo] = field(default_factory=list)
    contracts: dict[str, EventContract] = field(default_factory=dict)
    instruments: dict[str, ResolvedInstrument] = field(default_factory=dict)
    flags: list[FeedFlag] = field(default_factory=list)
    extras: dict[str, Any] = field(default_factory=dict)
    _memo: dict[tuple[str, str], SourcePayload] = field(default_factory=dict)
    _key_locks: dict[tuple[str, str], threading.Lock] = field(default_factory=dict)
    _lock: threading.RLock = field(default_factory=threading.RLock)

    @property
    def http(self) -> HttpFetcher:
        return self.ctx.http

    # -- fetching ------------------------------------------------------------------------------
    def fetch(self, source: str, resource: str, live: Callable[[], LiveFetch] | None) -> SourcePayload:
        """Fetch once per run: concurrent callers of the same resource wait for the first fetch."""
        key = (source, resource)
        with self._lock:
            if key in self._memo:
                return self._memo[key]
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:
            with self._lock:
                if key in self._memo:
                    return self._memo[key]
            payload = self.ctx.gateway.fetch(source, resource, live)
            with self._lock:
                self._memo[key] = payload
            return payload

    def get_json(
        self,
        source: str,
        resource: str,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        check: Callable[[Any], None] | None = None,
    ) -> SourcePayload:
        def live() -> LiveFetch:
            data, result = self.http.get_json(url, source=source, params=params, headers=headers)
            if check is not None:
                check(data)
            return LiveFetch(data, result.url, result.latency_ms)

        return self.fetch(source, resource, live)

    def post_json(
        self,
        source: str,
        resource: str,
        url: str,
        body: Any,
        headers: dict[str, str] | None = None,
        check: Callable[[Any], None] | None = None,
    ) -> SourcePayload:
        def live() -> LiveFetch:
            data, result = self.http.post_json(url, source=source, json_body=body, headers=headers)
            if check is not None:
                check(data)
            return LiveFetch(data, f"POST {result.url} {compact(body)}", result.latency_ms)

        return self.fetch(source, resource, live)

    # -- instruments ------------------------------------------------------------------------
    def register(
        self,
        sym: VenueSymbol,
        *,
        status: str,
        resolution: str,
        requested_by: str,
        title: str | None = None,
        note: str | None = None,
    ) -> ResolvedInstrument:
        inst = ResolvedInstrument(
            id=sym.instrument_id,
            venue=sym.venue,
            network=sym.network,
            kind=sym.kind,
            asset=sym.asset,
            venue_symbol=sym.venue_symbol,
            title=title,
            status=status,  # type: ignore[arg-type]
            resolution=resolution,  # type: ignore[arg-type]
            requested_by=requested_by,
            note=note,
        )
        with self._lock:
            existing = self.instruments.get(inst.id)
            if existing is None or (existing.status != "resolved" and inst.status == "resolved"):
                self.instruments[inst.id] = inst
        return inst

    def flag(self, flag: FeedFlag) -> None:
        with self._lock:
            if all(f.id != flag.id for f in self.flags):
                self.flags.append(flag)

    # -- observations -----------------------------------------------------------------------
    def observe(
        self,
        payload: SourcePayload,
        sym: VenueSymbol,
        *,
        field: str,
        raw: Any,
        units: str,
        market_field: MarketField,
        raw_field: str,
        source_ts: Any = None,
        scale: float = 1.0,
        source_value: str | None = None,
        mapping_method: str = "registry",
        mapping_note: str | None = None,
        note: str | None = None,
    ) -> ObservedValue:
        value = num(raw)
        if value is not None:
            value *= scale
        ts = parse_timestamp(source_ts) if source_ts is not None else None
        tolerance = self.request.freshness.tolerance(market_field)
        fa = assess(ts, payload.retrieved_at, self.as_of, tolerance)
        testnet = sym.network is Network.TESTNET
        score, factors = confidence(
            payload.status,
            synthetic=payload.synthetic,
            freshness=fa.freshness,
            basis=fa.basis,
            testnet=testnet,
            cache_age_s=payload.cache_age_seconds,
        )
        if value is None:
            score, factors = 0.0, ["value missing in source payload"]
        obs_id = f"obs:{sym.instrument_id}:{field}"
        prov_note = note
        if fa.future_skew_seconds and fa.future_skew_seconds > FUTURE_SKEW_TOLERANCE_S:
            prov_note = (prov_note + "; " if prov_note else "") + (
                f"source timestamp is {fa.future_skew_seconds:.0f}s after as_of"
            )
        obs = ObservedValue(
            id=obs_id,
            instrument_id=sym.instrument_id,
            venue=sym.venue,
            network=sym.network,
            kind=sym.kind,
            field=field,
            value=value,
            units=units,
            symbol=SymbolMapping(
                venue_symbol=sym.venue_symbol,
                canonical_id=sym.instrument_id,
                asset=sym.asset,
                quote=sym.quote,
                method=mapping_method,  # type: ignore[arg-type]
                note=mapping_note or ("; ".join(sym.notes) if sym.notes else None),
            ),
            source_timestamp=ts,
            timestamp_basis=fa.basis,  # type: ignore[arg-type]
            age_seconds=None if fa.age_seconds is None else round(fa.age_seconds, 3),
            freshness=fa.freshness if value is not None else Freshness.UNKNOWN,
            tolerance_seconds=tolerance,
            confidence=score,
            confidence_factors=factors,
            provenance=payload.provenance(
                raw_field=raw_field,
                raw_value=source_value if source_value is not None else raw,
                source_timestamp=ts,
                note=prov_note,
            ),
        )
        with self._lock:
            self.observations.setdefault(obs_id, obs)
            stored = self.observations[obs_id]
        if value is None and payload.status is not DataStatus.UNAVAILABLE:
            self.flag(
                FeedFlag(
                    id=f"flag:missing:{obs_id}",
                    kind="missing_value",
                    severity="info",
                    subject_ids=[obs_id],
                    message=f"{sym.venue.value} returned no usable value for {field} of {sym.instrument_id} "
                    f"({raw_field}={raw!r}); treated as missing, not zero",
                )
            )
        if fa.future_skew_seconds and fa.future_skew_seconds > FUTURE_SKEW_TOLERANCE_S:
            self.flag(
                FeedFlag(
                    id=f"flag:future:{obs_id}",
                    kind="future_timestamp",
                    severity="warning",
                    subject_ids=[obs_id],
                    message=f"{sym.venue.value} {field} is timestamped {fa.future_skew_seconds:.0f}s after the "
                    "analysis time; clocks may be skewed",
                    observed=fa.future_skew_seconds,
                    units="seconds",
                )
            )
        return stored


def kind_label(kind: InstrumentKind) -> str:
    return {
        InstrumentKind.PERPETUAL: "perp",
        InstrumentKind.SPOT: "spot",
        InstrumentKind.EVENT_CONTRACT: "event",
        InstrumentKind.ORACLE: "oracle",
        InstrumentKind.INDEX: "index",
        InstrumentKind.AGENT: "agent",
        InstrumentKind.DATASET: "dataset",
    }[kind]


def require_success_envelope(data: Any) -> None:
    """1024EX envelope check: raise a fetch error when success is false."""
    if not isinstance(data, dict) or not data.get("success", False):
        err = data.get("error", {}) if isinstance(data, dict) else {}
        raise SourceFetchError(
            f"1024EX error {err.get('code', 'unknown')}: {err.get('message', 'no data')}", source="1024ex"
        )
