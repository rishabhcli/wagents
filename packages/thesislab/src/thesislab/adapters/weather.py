"""Physical-system adapters: NOAA National Weather Service forecasts (api.weather.gov) and NCEI
1991-2020 daily climate normals (heating degree days)."""

from __future__ import annotations

from typing import Any

from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from thesislab.adapters.common import Normals, WeatherForecast, as_float

NWS = "https://api.weather.gov"
NCEI = "https://www.ncei.noaa.gov/access/services/data/v1"


def parse_nws_forecast(data: Any, name: str, payload: SourcePayload) -> WeatherForecast:
    props = (data or {}).get("properties") if isinstance(data, dict) else None
    if not isinstance(props, dict) or "periods" not in props:
        raise ValueError("NWS forecast payload has no periods")
    periods = []
    for p in props["periods"]:
        start, end = parse_timestamp(p.get("startTime")), parse_timestamp(p.get("endTime"))
        temp = as_float(p.get("temperature"))
        if start is None or end is None or temp is None:
            continue
        if str(p.get("temperatureUnit", "F")).upper() == "C":
            temp = temp * 9 / 5 + 32
        periods.append((start, end, temp, bool(p.get("isDaytime"))))
    return WeatherForecast(name=name, periods=periods, payload=payload)


def nws_forecast(ctx: RunContext, name: str, lat: float, lon: float) -> WeatherForecast:
    key = f"{lat:.4f},{lon:.4f}"

    def live() -> LiveFetch:
        point, res = ctx.http.get_json(f"{NWS}/points/{key}", source="noaa")
        url = ((point or {}).get("properties") or {}).get("forecast")
        if not url:
            from snowbank_core.errors import SourceFetchError

            raise SourceFetchError("NWS points response has no forecast URL", source="noaa", endpoint=res.url)
        forecast, res2 = ctx.http.get_json(url, source="noaa")
        return LiveFetch(data=forecast, endpoint=res2.url, latency_ms=res.latency_ms + res2.latency_ms)

    payload = ctx.gateway.fetch("noaa", f"forecast:{key}", live)
    if not payload.ok:
        return WeatherForecast(name=name, periods=[], payload=payload)
    try:
        return parse_nws_forecast(payload.data, name, payload)
    except ValueError as exc:
        ctx.notice("warning", "noaa_unparseable", f"NOAA forecast {name}: {exc}", [name])
        return WeatherForecast(name=name, periods=[], payload=payload)


def parse_ncei_normals(data: Any, station: str, payload: SourcePayload) -> Normals:
    if not isinstance(data, list):
        raise ValueError("NCEI normals payload must be a list")
    hdd: dict[str, float] = {}
    tavg: dict[str, float] = {}
    for row in data:
        if row.get("STATION") != station:
            continue
        day = str(row.get("DATE", ""))[-5:]
        h = as_float(str(row.get("DLY-HTDD-NORMAL", "")).strip())
        t = as_float(str(row.get("DLY-TAVG-NORMAL", "")).strip())
        if h is not None:
            hdd[day] = h
        if t is not None:
            tavg[day] = t
    if not hdd:
        raise ValueError(f"no HDD normals for station {station}")
    return Normals(station=station, hdd_by_day=hdd, tavg_by_day=tavg, payload=payload)


def ncei_normals(ctx: RunContext, station: str) -> Normals:
    def live() -> LiveFetch:
        data, res = ctx.http.get_json(
            NCEI,
            source="ncei",
            params={
                "dataset": "normals-daily-1991-2020",
                "stations": station,
                "startDate": "2010-01-01",
                "endDate": "2010-12-31",
                "dataTypes": "DLY-HTDD-NORMAL,DLY-TAVG-NORMAL",
                "format": "json",
            },
        )
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("ncei", f"normals-daily:{station}", live)
    if not payload.ok:
        return Normals(station=station, hdd_by_day={}, tavg_by_day={}, payload=payload)
    try:
        return parse_ncei_normals(payload.data, station, payload)
    except ValueError as exc:
        ctx.notice("warning", "ncei_unparseable", f"NCEI normals {station}: {exc}", [station])
        return Normals(station=station, hdd_by_day={}, tavg_by_day={}, payload=payload)


# ----------------------------------------------------------------------------------------------
# NOAA NCEI Climate Data Online (keyed): observed daily temperatures (GHCND TMAX/TMIN)
# ----------------------------------------------------------------------------------------------
CDO = "https://www.ncei.noaa.gov/cdo-web/api/v2/data"


def parse_cdo_daily(data: Any) -> dict[str, tuple[float | None, float | None]]:
    """date -> (tmax °F, tmin °F)."""
    if not isinstance(data, dict):
        raise ValueError("CDO payload must be an object")
    out: dict[str, list[float | None]] = {}
    for row in data.get("results") or []:
        day = str(row.get("date", ""))[:10]
        v = as_float(row.get("value"))
        slot = out.setdefault(day, [None, None])
        if row.get("datatype") == "TMAX":
            slot[0] = v
        elif row.get("datatype") == "TMIN":
            slot[1] = v
    return {k: (v[0], v[1]) for k, v in out.items()}


def cdo_observed(
    ctx: RunContext, station: str, start: str, end: str
) -> tuple[dict[str, tuple[float | None, float | None]], SourcePayload]:
    token = ctx.settings.secret("NOAA_CDO_TOKEN")

    def live() -> LiveFetch:
        from snowbank_core.errors import SourceNotConfigured

        if token is None:
            raise SourceNotConfigured("NOAA_CDO_TOKEN is not set", source="ncei_cdo")
        data, res = ctx.http.get_json(
            CDO,
            source="ncei_cdo",
            headers={"token": token.get_secret_value()},
            params={
                "datasetid": "GHCND",
                "stationid": f"GHCND:{station}",
                "startdate": start,
                "enddate": end,
                "datatypeid": "TMAX,TMIN",
                "units": "standard",
                "limit": "1000",
            },
        )
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("ncei_cdo", f"ghcnd:{station}:{start}:{end}", live)
    if not payload.ok:
        return {}, payload
    try:
        return parse_cdo_daily(payload.data), payload
    except ValueError as exc:
        ctx.notice("warning", "cdo_unparseable", f"NOAA CDO {station}: {exc}", [station])
        return {}, payload
