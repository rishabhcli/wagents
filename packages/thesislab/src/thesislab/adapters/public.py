"""Completed exchange price series and independently labelled cross-checks for the dossier."""

from __future__ import annotations

from datetime import datetime, timedelta

from snowbank_core.marketdata import coinbase, deribit, kraken, yahoo
from snowbank_core.marketdata import hyperliquid as hl
from snowbank_core.marketdata.client import company_data, daily_chart, read, settled_funding
from snowbank_core.marketdata.client import perp_closes as completed_perp_closes
from snowbank_core.runtime import RunContext
from snowbank_core.sources import SourcePayload
from snowbank_core.timeutil import iso

from thesislab.adapters.common import FundingSnapshot, Series
from thesislab.schemas import ObservedInput, TargetSpec


def yahoo_closes(ctx: RunContext, symbol: str, as_of: datetime) -> Series:
    p, chart = daily_chart(ctx, symbol)
    points = yahoo.completed_closes(chart, min(as_of, p.retrieved_at or as_of)) if chart else []
    return Series(
        "yahoo", symbol, f"{symbol} regular session close", "USD", "daily", points, p, "indicators.quote[0].close"
    )


def perp_closes(ctx: RunContext, coin: str, as_of: datetime, frequency: str) -> Series:
    interval = "1h" if frequency == "hourly" else "1d"
    p, points = completed_perp_closes(ctx, coin, as_of, interval, 1000, "1000")
    return Series(
        "hyperliquid", coin, f"{coin} perpetual {interval} close", "USD", frequency, points, p, "candleSnapshot[].c"
    )


def funding(ctx: RunContext, coin: str, as_of: datetime) -> FundingSnapshot:
    p, history = settled_funding(ctx, coin, as_of)
    if history and as_of - history[-1][0] > timedelta(hours=2):
        ctx.notice("warning", "stale_funding", f"Discarded stale Hyperliquid funding for {coin}")
        history = []
    return FundingSnapshot("hyperliquid", coin, None, hl.FUNDING_INTERVAL_HOURS, history, None, None, p)


def company(ctx: RunContext, ticker: str, as_of: datetime) -> list[ObservedInput]:
    (p, facts), (sp, reports) = company_data(ctx, ticker, as_of)
    inputs = []
    if facts:
        for name, f in facts.latest.items():
            inputs.append(
                ObservedInput(
                    name=name.replace("_", " "),
                    value=f.value,
                    unit=f.unit,
                    provenance=p.provenance(
                        raw_field=f.raw_path,
                        raw_value=f.value,
                        note=f"{f.form} filed {f.filed} for period ending {f.period_end}, accession {f.accession}",
                    ),
                )
            )
    if reports:
        for report in reports.filings[:3]:
            inputs.append(
                ObservedInput(
                    name=f"{report.form} filed {report.filing_date}",
                    value=None,
                    unit="filing",
                    provenance=sp.provenance(
                        document=report.url, raw_field=f"filings.recent.form[{report.position}]", raw_value=report.form
                    ),
                )
            )
    return inputs


def cross_check(ctx: RunContext, venue: str, asset: str, as_of: datetime, target: TargetSpec) -> list[ObservedInput]:
    values = []

    def add(
        p: SourcePayload, name: str, value: float | None, unit: str, path: str, ts: datetime | None, note: str
    ) -> None:
        if value is None:
            return
        stamp = ts or p.retrieved_at
        if stamp is None or not -120 <= (as_of - stamp).total_seconds() <= 900:
            ctx.notice("warning", "stale_reference", f"{name} excluded because its time is outside the analysis window")
            return
        values.append(
            ObservedInput(
                name=name,
                value=value,
                unit=unit,
                provenance=p.provenance(raw_field=path, raw_value=value, source_timestamp=ts, note=note),
            )
        )

    if venue == "coinbase":
        p, t = read(ctx, coinbase.ticker(coinbase.product_id(asset)), coinbase.parse_ticker)
        if t:
            add(p, f"Coinbase {asset} spot", t.price, "USD", "price", t.time, "Last trade")
    elif venue == "kraken":
        p, k = read(ctx, kraken.ticker(kraken.pair(asset)), lambda data: kraken.parse_ticker(data, asset))
        if k:
            add(
                p,
                f"Kraken {asset} spot",
                k.last,
                "USD",
                f"result.{k.pair_key}.c[0]",
                None,
                "Last trade, retrieval time proxy",
            )
    elif venue == "deribit" and target.threshold and target.threshold > 0:
        p, quotes = read(ctx, deribit.near_options(asset, as_of, target.resolution_time), deribit.parse_options)
        chain = [
            o
            for o in quotes or []
            if o.instrument.startswith(asset + "-")
            and o.expiry > as_of
            and (stamp := o.time or p.retrieved_at)
            and -120 <= (as_of - stamp).total_seconds() <= 900
        ]
        expiry = deribit.expiry_near(deribit.expiries(chain), target.resolution_time)
        if not expiry:
            return []
        fwd = deribit.forward(chain, expiry)
        interpolated = deribit.iv_at_strike(chain, expiry, target.threshold)
        if fwd and interpolated:
            iv, names = interpolated
            rows = [o for o in chain if o.instrument in names]
            ts = min((o.time for o in rows if o.time), default=None)
            note = f"Expiry {iso(expiry)}, strike {target.threshold:g}. Mean call/put IV, linear interpolation with flat wings. {', '.join(names)}"
            path = ", ".join(f"result[{o.position}].mark_iv" for o in rows)
            prob = deribit.prob_above(fwd, target.threshold, iv, (expiry - as_of).total_seconds())
            add(p, "Deribit option forward", fwd, "USD", "result[].underlying_price", ts, "Median forward. " + note)
            add(p, "Deribit strike IV", iv, "fraction", path, ts, note)
            if prob is not None and target.comparator:
                value = prob if target.comparator.startswith(">") else 1 - prob
                add(
                    p,
                    "Deribit risk-neutral reference",
                    value,
                    "probability",
                    path + ", underlying_price",
                    ts,
                    f"Black N(d2) for {target.comparator} at the listed expiry. " + note,
                )
    return values
