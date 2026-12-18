"""Official-data adapters: FRED, BLS, BEA and the EIA weekly natural-gas storage report."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime
from typing import Any

from snowbank_core.errors import SourceFetchError, SourceNotConfigured
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from thesislab.adapters.common import Series, StorageReport, as_float

FRED_JSON = "https://api.stlouisfed.org/fred/series/observations"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
BLS_API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
BEA_API = "https://apps.bea.gov/api/data"
EIA_STORAGE = "https://ir.eia.gov/ngs/wngsr.json"

KNOWN_SERIES: dict[str, tuple[str, str, str]] = {
    # id: (name, unit, frequency)
    "DHHNGSP": ("Henry Hub natural gas spot price", "USD/MMBtu", "daily"),
    "DCOILWTICO": ("WTI crude oil spot price", "USD/bbl", "daily"),
    "GASREGW": ("US regular gasoline retail price", "USD/gal", "weekly"),
    "CPIAUCSL": ("CPI-U all items, SA", "index", "monthly"),
    "CPILFESL": ("CPI-U less food and energy, SA", "index", "monthly"),
    "CUSR0000SA0": ("CPI-U all items, SA (BLS)", "index", "monthly"),
    "CUUR0000SA0": ("CPI-U all items, NSA (BLS)", "index", "monthly"),
    "CUSR0000SA0L1E": ("CPI-U core, SA (BLS)", "index", "monthly"),
    "UNRATE": ("Unemployment rate", "percent", "monthly"),
    "FEDFUNDS": ("Effective federal funds rate", "percent", "monthly"),
    "DFF": ("Effective federal funds rate (daily)", "percent", "daily"),
    "T10YIE": ("10-year breakeven inflation", "percent", "daily"),
    "GDPC1": ("Real GDP", "billions of chained 2017 USD", "quarterly"),
}


def _series_meta(series_id: str, frequency_hint: str = "daily") -> tuple[str, str, str]:
    return KNOWN_SERIES.get(series_id.upper(), (series_id, "value", frequency_hint))


# ----------------------------------------------------------------------------------------------
# FRED
# ----------------------------------------------------------------------------------------------
def parse_fred(data: Any) -> list[tuple[datetime, float]]:
    """Accepts the FRED JSON API payload or the keyless fredgraph CSV text."""
    points: list[tuple[datetime, float]] = []
    if isinstance(data, dict):
        rows = data.get("observations")
        if rows is None:
            raise ValueError("FRED JSON payload has no 'observations'")
        for row in rows:
            t = parse_timestamp(row.get("date"))
            v = as_float(row.get("value"))
            if t is not None and v is not None:
                points.append((t, v))
    elif isinstance(data, str):
        reader = csv.reader(io.StringIO(data.lstrip("\ufeff")))
        header = next(reader, None)
        if not header or len(header) < 2:
            raise ValueError("FRED CSV has no header")
        for row in reader:
            if len(row) < 2:
                continue
            t = parse_timestamp(row[0])
            v = as_float(row[1])
            if t is not None and v is not None:
                points.append((t, v))
    else:
        raise ValueError(f"unexpected FRED payload type {type(data).__name__}")
    points.sort(key=lambda p: p[0])
    return points


def fred_series(ctx: RunContext, series_id: str) -> Series:
    sid = series_id.strip().upper()
    key = ctx.settings.secret("FRED_API_KEY")

    def live() -> LiveFetch:
        if key is not None:
            data, res = ctx.http.get_json(
                FRED_JSON,
                source="fred",
                params={"series_id": sid, "api_key": key.get_secret_value(), "file_type": "json"},
            )
            return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)
        text, res = ctx.http.get_text(FRED_CSV, source="fred", params={"id": sid})
        if "," not in text.splitlines()[0]:
            raise SourceFetchError("FRED CSV response has no header row", source="fred", endpoint=res.url)
        return LiveFetch(data=text, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("fred", f"series:{sid}", live)
    name, unit, freq = _series_meta(sid)
    points: list[tuple[datetime, float]] = []
    if payload.ok:
        try:
            points = parse_fred(payload.data)
        except ValueError as exc:
            ctx.notice("warning", "fred_unparseable", f"FRED {sid}: {exc}", [sid])
    return Series(source="fred", series_id=sid, name=name, unit=unit, frequency=freq, points=points, payload=payload)


# ----------------------------------------------------------------------------------------------
# BLS
# ----------------------------------------------------------------------------------------------
def parse_bls(data: Any, series_id: str) -> list[tuple[datetime, float]]:
    if not isinstance(data, dict):
        raise ValueError("BLS payload must be a JSON object")
    if data.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError(f"BLS request not processed: {data.get('message')}")
    points: list[tuple[datetime, float]] = []
    for series in (data.get("Results") or {}).get("series") or []:
        if series.get("seriesID") != series_id:
            continue
        for row in series.get("data") or []:
            period = str(row.get("period", ""))
            if not period.startswith("M") or period == "M13":
                continue
            v = as_float(row.get("value"))
            try:
                t = datetime(int(row["year"]), int(period[1:]), 1, tzinfo=UTC)
            except (KeyError, ValueError):
                continue
            if v is not None:
                points.append((t, v))
    points.sort(key=lambda p: p[0])
    return points


def bls_series(ctx: RunContext, series_id: str, start_year: int, end_year: int) -> Series:
    sid = series_id.strip().upper()
    key = ctx.settings.secret("BLS_API_KEY")
    resource = f"series:{sid}:{start_year}-{end_year}"

    def live() -> LiveFetch:
        if key is not None:
            data, res = ctx.http.post_json(
                BLS_API,
                source="bls",
                json_body={
                    "seriesid": [sid],
                    "startyear": str(start_year),
                    "endyear": str(end_year),
                    "registrationkey": key.get_secret_value(),
                },
            )
        else:
            data, res = ctx.http.get_json(
                f"{BLS_API}{sid}", source="bls", params={"startyear": str(start_year), "endyear": str(end_year)}
            )
        if not isinstance(data, dict) or data.get("status") != "REQUEST_SUCCEEDED":
            raise SourceFetchError(
                f"BLS refused the request: {data.get('message') if isinstance(data, dict) else data}",
                source="bls",
                endpoint=res.url,
            )
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("bls", resource, live)
    name, unit, freq = _series_meta(sid, "monthly")
    points: list[tuple[datetime, float]] = []
    if payload.ok:
        try:
            points = parse_bls(payload.data, sid)
        except ValueError as exc:
            ctx.notice("warning", "bls_unparseable", f"BLS {sid}: {exc}", [sid])
    return Series(source="bls", series_id=sid, name=name, unit=unit, frequency=freq, points=points, payload=payload)


# ----------------------------------------------------------------------------------------------
# BEA (requires a free UserID)
# ----------------------------------------------------------------------------------------------
def parse_bea(data: Any, line_number: str = "1") -> list[tuple[datetime, float]]:
    results = ((data or {}).get("BEAAPI") or {}).get("Results") or {}
    if "Error" in results:
        raise ValueError(f"BEA error: {results['Error']}")
    points: list[tuple[datetime, float]] = []
    for row in results.get("Data") or []:
        if str(row.get("LineNumber")) != line_number:
            continue
        period = str(row.get("TimePeriod", ""))
        v = as_float(str(row.get("DataValue", "")).replace(",", ""))
        try:
            year, quarter = int(period[:4]), int(period[-1])
            t = datetime(year, 3 * quarter - 2, 1, tzinfo=UTC)
        except ValueError:
            continue
        if v is not None:
            points.append((t, v))
    points.sort(key=lambda p: p[0])
    return points


def bea_table(ctx: RunContext, table: str, years: list[int]) -> Series:
    key = ctx.settings.secret("BEA_API_KEY")
    resource = f"nipa:{table}:{','.join(str(y) for y in years)}"

    def live() -> LiveFetch:
        if key is None:
            raise SourceNotConfigured("BEA_API_KEY is not set (FRED mirrors most NIPA series)", source="bea")
        data, res = ctx.http.get_json(
            BEA_API,
            source="bea",
            params={
                "UserID": key.get_secret_value(),
                "method": "GetData",
                "datasetname": "NIPA",
                "TableName": table,
                "Frequency": "Q",
                "Year": ",".join(str(y) for y in years),
                "ResultFormat": "JSON",
            },
        )
        err = (((data or {}).get("BEAAPI") or {}).get("Results") or {}).get("Error") if isinstance(data, dict) else None
        if err:
            text = str(err)
            if "userid" in text.lower() or "user id" in text.lower() or "not activated" in text.lower():
                raise SourceNotConfigured(
                    f"BEA rejected the UserID (activation may be pending): {text[:160]}", source="bea"
                )
            raise SourceFetchError(f"BEA error: {text[:200]}", source="bea", endpoint=res.url)
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("bea", resource, live)
    points: list[tuple[datetime, float]] = []
    if payload.ok:
        try:
            points = parse_bea(payload.data)
        except ValueError as exc:
            ctx.notice("warning", "bea_unparseable", f"BEA {table}: {exc}", [table])
    return Series(
        source="bea",
        series_id=table,
        name=f"BEA NIPA {table} line 1",
        unit="percent",
        frequency="quarterly",
        points=points,
        payload=payload,
    )


# ----------------------------------------------------------------------------------------------
# EIA weekly natural gas storage report (keyless JSON release file)
# ----------------------------------------------------------------------------------------------
def parse_eia_storage(data: Any, payload: SourcePayload) -> StorageReport:
    if isinstance(data, str):
        data = json.loads(data.lstrip("\ufeff"))
    if not isinstance(data, dict) or not data.get("series"):
        raise ValueError("EIA storage payload has no series")
    total = next((s for s in data["series"] if "total lower 48" in str(s.get("name", "")).lower()), data["series"][0])
    calc = total.get("calculated") or {}
    values = {str(d[0]): as_float(d[1]) for d in total.get("data") or [] if isinstance(d, list) and len(d) >= 2}
    current_week = str(data.get("current_week") or "")
    year_ago = str(data.get("year_ago") or "")
    release = str(data.get("release_date") or "").split(" ")[0]
    release_dt = None
    if release:
        try:
            release_dt = datetime.strptime(release, "%Y-%b-%d").replace(tzinfo=UTC)
        except ValueError:
            release_dt = parse_timestamp(release)
    return StorageReport(
        report_date=release_dt,
        week_ending=parse_timestamp(current_week),
        total_bcf=values.get(current_week),
        net_change_bcf=as_float(calc.get("net_change")),
        year_ago_bcf=values.get(year_ago),
        five_year_avg_bcf=as_float(calc.get("5yr-avg")),
        payload=payload,
    )


def eia_storage(ctx: RunContext) -> StorageReport | None:
    def live() -> LiveFetch:
        text, res = ctx.http.get_text(EIA_STORAGE, source="eia")
        try:
            data = json.loads(text.lstrip("\ufeff"))
        except json.JSONDecodeError as exc:
            raise SourceFetchError(f"EIA storage file is not JSON: {exc.msg}", source="eia", endpoint=res.url) from exc
        # The release file is served through a signed redirect; record the stable public URL.
        return LiveFetch(data=data, endpoint=EIA_STORAGE, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("eia", "storage:weekly:lower48", live)
    if not payload.ok:
        return StorageReport(None, None, None, None, None, None, payload)
    try:
        return parse_eia_storage(payload.data, payload)
    except (ValueError, KeyError, TypeError) as exc:
        ctx.notice("warning", "eia_unparseable", f"EIA storage report: {exc}", ["eia"])
        return StorageReport(None, None, None, None, None, None, payload)


# ----------------------------------------------------------------------------------------------
# EIA API v2 (keyed): any v1-style series id through /v2/seriesid
# ----------------------------------------------------------------------------------------------
EIA_V2 = "https://api.eia.gov/v2/seriesid"
EIA_KNOWN: dict[str, tuple[str, str, str]] = {
    "NG.RNGWHHD.D": ("Henry Hub natural gas spot price (EIA)", "USD/MMBtu", "daily"),
    "NG.NW2_EPG0_SWO_R48_BCF.W": ("Working gas in storage, lower 48 (EIA)", "Bcf", "weekly"),
    "PET.RWTC.D": ("WTI Cushing spot price (EIA)", "USD/bbl", "daily"),
    "PET.EMM_EPMR_PTE_NUS_DPG.W": ("US regular gasoline retail price (EIA)", "USD/gal", "weekly"),
}


def parse_eia_v2(data: Any) -> list[tuple[datetime, float]]:
    if not isinstance(data, dict) or "response" not in data:
        raise ValueError(f"EIA v2 payload has no response: {str(data)[:200]}")
    points = []
    for row in data["response"].get("data") or []:
        t = parse_timestamp(row.get("period"))
        v = as_float(row.get("value"))
        if t is not None and v is not None:
            points.append((t, v))
    points.sort(key=lambda p: p[0])
    return points


def eia_series(ctx: RunContext, series_id: str, length: int = 2500) -> Series:
    sid = series_id.strip().upper()
    key = ctx.settings.secret("EIA_API_KEY")

    def live() -> LiveFetch:
        if key is None:
            raise SourceNotConfigured("EIA_API_KEY is not set", source="eia")
        data, res = ctx.http.get_json(
            f"{EIA_V2}/{sid}", source="eia", params={"api_key": key.get_secret_value(), "length": str(length)}
        )
        if isinstance(data, dict) and data.get("error"):
            raise SourceFetchError(f"EIA error: {data.get('error')}", source="eia", endpoint=res.url)
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("eia", f"series:{sid}:len={length}", live)
    name, unit, freq = EIA_KNOWN.get(sid, (sid, "value", "daily"))
    points: list[tuple[datetime, float]] = []
    if payload.ok:
        try:
            points = parse_eia_v2(payload.data)
        except ValueError as exc:
            ctx.notice("warning", "eia_unparseable", f"EIA {sid}: {exc}", [sid])
    return Series(source="eia", series_id=sid, name=name, unit=unit, frequency=freq, points=points, payload=payload)
