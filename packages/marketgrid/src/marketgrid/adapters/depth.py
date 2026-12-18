"""Keyless spot, perpetual, options, equity and issuer references."""

from __future__ import annotations

from datetime import datetime, timedelta

from snowbank_core.config import DataMode
from snowbank_core.marketdata import OrderBook, calendar, coinbase, context, deribit, kraken, stats, yahoo
from snowbank_core.marketdata import hyperliquid as hl
from snowbank_core.marketdata.client import company_data, daily_chart, perp_closes, read, settled_funding
from snowbank_core.schemas import Freshness
from snowbank_core.sources import SourcePayload
from snowbank_core.timeutil import iso

from marketgrid.adapters.common import Book, CandleSeries, Collector, FundingInfo
from marketgrid.freshness import assess
from marketgrid.registry import VenueSymbol
from marketgrid.schemas import DerivedMetric, Network, ObservedValue
from marketgrid.schemas import InstrumentKind as K
from marketgrid.schemas import MarketField as F
from marketgrid.schemas import Venue as V


def _register(c: Collector, s: VenueSymbol, ok: bool, note: str | None = None) -> None:
    c.register(
        s,
        status="resolved" if ok else "unavailable",
        resolution="registry",
        requested_by=f"asset {s.asset}" if s.asset else "market context",
        note=note,
    )


def _metric(
    c: Collector,
    key: str,
    name: str,
    value: float | None,
    units: str,
    formula: str,
    inputs: list[ObservedValue],
    note: str | None = None,
) -> None:
    if value is None:
        return
    instruments = list(dict.fromkeys(o.instrument_id for o in inputs))
    c.metrics.append(
        DerivedMetric(
            id=f"{key}:{instruments[0]}",
            name=name,
            value=round(value, 9),
            units=units,
            formula=formula,
            inputs=[o.id for o in inputs],
            instrument_ids=instruments,
            note=note,
        )
    )


def _book(c: Collector, s: VenueSymbol, p: SourcePayload, book: OrderBook, path: str) -> None:
    ids = [
        c.observe(
            p,
            s,
            field=f"best_{side}",
            raw=price,
            units="USD",
            market_field=F.ORDER_BOOK,
            raw_field=(f"levels[{0 if side == 'bid' else 1}][0].px" if s.venue is V.HYPERLIQUID else f"{path}{i}[0]"),
            source_ts=book.time,
        ).id
        for side, price, i in (("bid", book.best_bid, "bids[0]"), ("ask", book.best_ask, "asks[0]"))
    ]
    c.books.append(
        Book(
            s.instrument_id,
            s.venue,
            s.network,
            book.bids,
            book.asks,
            "USD",
            s.asset or "base",
            book.time,
            p,
            path,
            *ids,
        )
    )


def spot(c: Collector, asset: str, fields: set[F], venue: V) -> None:
    cb = venue is V.COINBASE
    pair = coinbase.product_id(asset) if cb else kraken.pair(asset)
    s = VenueSymbol(venue, K.SPOT, Network.MAINNET, pair, asset, "USD", f"{asset}-USD:spot:{venue.value}")
    want_book = bool(fields & {F.ORDER_BOOK, F.LIQUIDITY})
    book = None
    if want_book:
        if cb:
            bp, book = read(c.ctx, coinbase.book(pair), coinbase.parse_book, fetch=c.fetch)
            path = ""
        else:
            bp, result = read(c.ctx, kraken.depth(pair), lambda data: kraken.parse_depth(data, asset), fetch=c.fetch)
            book, path = (result[1], f"result.{result[0]}.") if result else (None, "")
        if book:
            _book(c, s, bp, book, path)
    if cb:
        p, ct = read(c.ctx, coinbase.ticker(pair), coinbase.parse_ticker, fetch=c.fetch)
        if ct:
            c.observe(
                p,
                s,
                field="last_price",
                raw=ct.price,
                units="USD",
                market_field=F.PRICE,
                raw_field="price",
                source_ts=ct.time,
            )
            if F.VOLUME in fields:
                c.observe(
                    p,
                    s,
                    field="volume_24h",
                    raw=ct.volume_24h,
                    units=asset,
                    market_field=F.VOLUME,
                    raw_field="volume",
                    source_ts=ct.time,
                )
            if not book:
                for side, value in (("bid", ct.bid), ("ask", ct.ask)):
                    c.observe(
                        p,
                        s,
                        field=f"best_{side}",
                        raw=value,
                        units="USD",
                        market_field=F.PRICE,
                        raw_field=side,
                        source_ts=ct.time,
                    )
        ok = ct is not None
        if c.ctx.chat and c.ctx.settings.data_mode is not DataMode.FIXTURE:
            sp, stats24 = read(c.ctx, coinbase.stats(pair), coinbase.parse_stats, fetch=c.fetch)
            if stats24 is not None:
                if ct is None or ct.price is None:
                    c.observe(
                        sp, s, field="last_price", raw=stats24.last, units="USD", market_field=F.PRICE, raw_field="last"
                    )
                if stats24.opening:
                    opening = c.observe(
                        sp,
                        s,
                        field="open_24h",
                        raw=stats24.opening,
                        units="USD",
                        market_field=F.PRICE,
                        raw_field="open",
                    )
                    _metric(
                        c,
                        "change_24h",
                        f"{asset} 24h change",
                        stats24.last / stats24.opening - 1,
                        "fraction",
                        "last / open - 1",
                        [opening],
                        "Coinbase rolling 24h stats",
                    )
                for key, raw, path in (("day_low", stats24.low, "low"), ("day_high", stats24.high, "high")):
                    if raw is not None and raw > 0:
                        c.observe(sp, s, field=key, raw=raw, units="USD", market_field=F.PRICE, raw_field=path)
                if F.VOLUME in fields and (ct is None or ct.volume_24h is None):
                    c.observe(
                        sp,
                        s,
                        field="volume_24h",
                        raw=stats24.volume,
                        units=asset,
                        market_field=F.VOLUME,
                        raw_field="volume",
                    )
                ok = True
    else:
        p, kt = read(c.ctx, kraken.ticker(pair), lambda data: kraken.parse_ticker(data, asset), fetch=c.fetch)
        if kt:
            prefix = f"result.{kt.pair_key}."
            c.observe(
                p, s, field="last_price", raw=kt.last, units="USD", market_field=F.PRICE, raw_field=prefix + "c[0]"
            )
            if F.VOLUME in fields:
                c.observe(
                    p,
                    s,
                    field="volume_24h",
                    raw=kt.volume_24h,
                    units=asset,
                    market_field=F.VOLUME,
                    raw_field=prefix + "v[1]",
                )
                c.observe(
                    p,
                    s,
                    field="vwap_24h",
                    raw=kt.vwap_24h,
                    units="USD",
                    market_field=F.PRICE,
                    raw_field=prefix + "p[1]",
                )
            if not book:
                for side, value, key in (("bid", kt.bid, "b[0]"), ("ask", kt.ask, "a[0]")):
                    c.observe(
                        p, s, field=f"best_{side}", raw=value, units="USD", market_field=F.PRICE, raw_field=prefix + key
                    )
            if c.ctx.chat:
                for key, raw, raw_fld in (("day_low", kt.low_24h, "l[1]"), ("day_high", kt.high_24h, "h[1]")):
                    if raw is not None and raw > 0:
                        c.observe(
                            p, s, field=key, raw=raw, units="USD", market_field=F.PRICE, raw_field=prefix + raw_fld
                        )
        ok = kt is not None
    _register(c, s, ok or bool(book), p.error)


def hyperliquid(c: Collector, asset: str, fields: set[F]) -> None:
    coin = hl.perp_coin(asset)
    s = VenueSymbol(V.HYPERLIQUID, K.PERPETUAL, Network.MAINNET, coin, asset, "USD", f"{asset}-USD:perp:hyperliquid")
    p, universe = read(
        c.ctx,
        hl.meta_and_asset_ctxs(dex=coin.partition(":")[0] if ":" in coin else ""),
        hl.parse_meta_and_asset_ctxs,
        fetch=c.fetch,
    )
    a = (universe or {}).get(coin)
    if a is None or a.delisted:
        _register(c, s, False, p.error or f"No active {asset} perpetual on Hyperliquid")
        return
    _register(c, s, True)
    for field, raw, key, units, kind in [
        ("mark_price", a.mark, "markPx", "USD", F.MARK),
        ("oracle_price", a.oracle, "oraclePx", "USD", F.ORACLE),
        ("mid_price", a.mid, "midPx", "USD", F.PRICE),
        ("impact_bid", a.impact_bid, "impactPxs[0]", "USD", F.LIQUIDITY),
        ("impact_ask", a.impact_ask, "impactPxs[1]", "USD", F.LIQUIDITY),
        ("open_interest", a.open_interest, "openInterest", asset, F.OPEN_INTEREST),
        ("volume_24h", a.day_notional_volume, "dayNtlVlm", "USD", F.VOLUME),
        ("premium", a.premium, "premium", "fraction", F.FUNDING),
    ]:
        if kind in fields or kind in (F.MARK, F.ORACLE):
            c.observe(p, s, field=field, raw=raw, units=units, market_field=kind, raw_field=a.raw_path(key))
    if F.FUNDING in fields:
        rate = c.observe(
            p,
            s,
            field="funding_rate",
            raw=a.funding_rate,
            units="fraction per hour",
            market_field=F.FUNDING,
            raw_field=a.raw_path("funding"),
        )
        c.funding.append(
            FundingInfo(
                s.instrument_id,
                s.venue,
                s.network,
                asset,
                rate.id,
                rate.value,
                hl.FUNDING_INTERVAL_HOURS,
                "Hyperliquid hourly settlement",
            )
        )
        estimates = None
        if ":" not in coin:
            fp, estimates = read(c.ctx, hl.predicted_fundings(), hl.parse_predicted_fundings, fetch=c.fetch)
        for pred in (estimates or {}).get(coin, []):
            if (
                not pred.interval_hours
                or pred.interval_hours <= 0
                or (pred.next_funding_time and pred.next_funding_time <= c.as_of)
            ):
                continue
            o = c.observe(
                fp,
                s,
                field=f"predicted_funding_{pred.venue}",
                raw=pred.rate,
                units=f"fraction per {pred.interval_hours:g}h",
                market_field=F.FUNDING,
                raw_field=pred.raw_path,
                note=f"Hyperliquid estimate for {pred.venue} at {iso(pred.next_funding_time)}",
            )
            if o.value is not None:
                _metric(
                    c,
                    f"predicted_funding_8h_{pred.venue}",
                    f"{pred.venue} predicted funding",
                    o.value * 8 / pred.interval_hours,
                    "fraction per 8h",
                    f"forecast × 8 / {pred.interval_hours:g}",
                    [o],
                    "Hyperliquid estimate, excluded from observed funding consensus",
                )
        hp, points = settled_funding(c.ctx, coin, c.as_of, fetch=c.fetch)
        if points and rate.value is not None:
            last = c.observe(
                hp,
                s,
                field="last_settled_funding",
                raw=points[-1][1],
                units="fraction per hour",
                market_field=F.FUNDING,
                raw_field="fundingHistory[].fundingRate",
                source_ts=points[-1][0],
            )
            rates = [r for _, r in points]
            _metric(
                c,
                "funding_percentile",
                "7-day funding percentile",
                stats.percentile_rank(rate.value, rates),
                "fraction",
                "share of settled hourly rates ≤ current rate",
                [rate, last],
                f"{len(points)} observations",
            )
    if fields & {F.ORDER_BOOK, F.LIQUIDITY}:
        bp, book = read(c.ctx, hl.l2_book(coin), hl.parse_l2_book, fetch=c.fetch)
        if book and bp.data.get("coin") == coin:
            _book(c, s, bp, book, "levels.")
    if F.VOLATILITY in fields or (F.HISTORY in fields and asset not in yahoo.US_SYMBOLS):
        hours = c.request.volatility_lookback_hours
        cp, points_c = perp_closes(c.ctx, coin, c.as_of, "1h", hours, f"{hours}h", fetch=c.fetch)
        if len(points_c) >= 3:
            last_close = c.observe(
                cp,
                s,
                field="candle_last_close_1h",
                raw=points_c[-1][1],
                units="USD",
                market_field=F.VOLATILITY,
                raw_field="candleSnapshot[].c",
                source_ts=points_c[-1][0],
            )
            c.candles.append(
                CandleSeries(
                    s.instrument_id,
                    s.venue,
                    3600,
                    [t for t, _ in points_c],
                    [v for _, v in points_c],
                    cp,
                    last_close.id,
                )
            )


def derivatives(c: Collector, asset: str, fields: set[F], target: datetime | None, strikes: list[float]) -> None:
    s = VenueSymbol(
        V.DERIBIT, K.INDEX, Network.MAINNET, f"{asset.lower()}_usd", asset, "USD", f"{asset}-USD:index:deribit"
    )
    p, index = read(c.ctx, deribit.index_price(asset), deribit.parse_index_price, fetch=c.fetch)
    _register(c, s, index is not None, p.error)
    if index:
        c.observe(
            p,
            s,
            field="index_price",
            raw=index.index_price,
            units="USD",
            market_field=F.ORACLE,
            raw_field="result.index_price",
            source_ts=index.time,
        )
    if F.DERIVATIVES not in fields:
        return
    fp, futures = read(
        c.ctx, deribit.book_summary(asset, "future"), lambda d: deribit.parse_futures(d, c.as_of), fetch=c.fetch
    )
    for q in futures or []:
        if not q.expiry or q.expiry <= c.as_of or not q.instrument.startswith(asset + "-"):
            continue
        prefix = f"result[{q.position}]"
        mark = c.observe(
            fp,
            s,
            field=f"future_mark_{q.instrument}",
            raw=q.mark,
            units="USD",
            market_field=F.DERIVATIVES,
            raw_field=prefix + ".mark_price",
            source_ts=q.time,
        )
        ref = c.observe(
            fp,
            s,
            field=f"delivery_index_{q.instrument}",
            raw=q.index,
            units="USD",
            market_field=F.DERIVATIVES,
            raw_field=prefix + ".estimated_delivery_price",
            source_ts=q.time,
        )
        _metric(
            c,
            f"annualized_basis_{q.instrument}",
            f"{q.instrument} annualized basis",
            q.annualized_basis,
            "fraction per year",
            "(mark / delivery index − 1) × 365 / days to expiry",
            [mark, ref],
            iso(q.expiry),
        )
    end = int(c.as_of.timestamp() * 1000)
    dp, points = read(
        c.ctx,
        deribit.volatility_index(asset, end - 86400000, end, label="24h"),
        deribit.parse_volatility_index,
        fetch=c.fetch,
    )
    completed = [
        x
        for x in points or []
        if x.time and x.time + timedelta(hours=1) <= min(c.as_of, dp.retrieved_at or c.as_of) and x.close
    ]
    if completed:
        v = completed[-1]
        assert v.time
        c.observe(
            dp,
            s,
            field="dvol_30d",
            raw=v.close,
            units="volatility points",
            market_field=F.VOLATILITY,
            raw_field=f"result.data[{v.position}][4]",
            source_ts=v.time + timedelta(hours=1),
        )
    horizon = target or c.as_of + timedelta(days=7)
    op, chain = read(c.ctx, deribit.near_options(asset, c.as_of, horizon), deribit.parse_options, fetch=c.fetch)
    chain = [
        o
        for o in chain or []
        if o.expiry > c.as_of
        and o.instrument.startswith(asset + "-")
        and assess(o.time, op.retrieved_at, c.as_of, c.request.freshness.tolerance(F.DERIVATIVES)).freshness
        is Freshness.FRESH
    ]
    expiry = deribit.expiry_near(deribit.expiries(chain), horizon)
    atm = deribit.atm_iv(chain, expiry) if expiry else None
    if not atm or not expiry:
        c.ctx.notice("warning", "no_option_chain", f"No fresh unexpired option smile for {asset}")
        return
    expiry_note = f"Deribit expiry {iso(expiry)}. Options are a risk-neutral reference at their own expiry."
    fwd_row = next(o for o in chain if o.expiry == expiry and o.underlying_price == atm.forward)
    fwd = c.observe(
        op,
        s,
        field="option_forward",
        raw=atm.forward,
        units="USD",
        market_field=F.DERIVATIVES,
        raw_field=f"result[{fwd_row.position}].underlying_price",
        source_ts=fwd_row.time,
        note=expiry_note,
    )
    for k in dict.fromkeys([atm.strike, *[strike for strike in strikes if strike > 0][:3]]):
        interp = deribit.iv_at_strike(chain, expiry, k)
        if not interp:
            continue
        iv, names = interp
        obs = [
            c.observe(
                op,
                s,
                field=f"mark_iv_{o.instrument}",
                raw=op.data["result"][o.position]["mark_iv"],
                scale=0.01,
                units="annualized fraction",
                market_field=F.DERIVATIVES,
                raw_field=f"result[{o.position}].mark_iv",
                source_ts=o.time,
                note="mark IV divided by 100",
            )
            for o in chain
            if o.instrument in names
        ]
        key = "atm_iv" if k == atm.strike else f"smile_iv_{k:g}"
        _metric(
            c,
            key,
            f"{asset} {'ATM' if k == atm.strike else 'strike'} IV at {k:g}",
            iv,
            "annualized fraction",
            "mean call/put IV per strike, linear interpolation with flat wings",
            obs,
            expiry_note,
        )
        if k in strikes:
            prob = deribit.prob_above(atm.forward, k, iv, (expiry - c.as_of).total_seconds())
            _metric(
                c,
                f"option_prob_above_{k:g}",
                f"{asset} above {k:g} at option expiry",
                prob,
                "probability",
                "Black N(d2) using the expiry forward and strike IV",
                [fwd, *obs],
                expiry_note,
            )


def _dataset(asset: str | None, venue: V) -> VenueSymbol:
    return VenueSymbol(
        venue, K.DATASET, None, asset or "global", asset, "USD", f"dataset:{venue.value}:{asset or 'global'}"
    )


def equity(c: Collector, asset: str, fields: set[F]) -> None:
    s = _dataset(asset, V.YAHOO)
    p, chart = daily_chart(c.ctx, asset, fetch=c.fetch)
    if not chart:
        _register(c, s, False, p.error)
        return
    try:
        session = calendar.describe(c.as_of)
    except calendar.CalendarRangeError as exc:
        session = f"Session unavailable. {exc}"
    _register(c, s, True, session)
    price = c.observe(
        p,
        s,
        field="last_price",
        raw=chart.price if chart.price_time else None,
        units="USD",
        market_field=F.PRICE,
        raw_field="meta.regularMarketPrice",
        source_ts=chart.price_time,
        note=session,
    )
    if c.ctx.chat:
        for key, raw, path in (
            ("day_low", chart.day_low, "regularMarketDayLow"),
            ("day_high", chart.day_high, "regularMarketDayHigh"),
            ("low_52w", chart.fifty_two_week_low, "fiftyTwoWeekLow"),
            ("high_52w", chart.fifty_two_week_high, "fiftyTwoWeekHigh"),
        ):
            if raw is not None and raw > 0 and chart.price_time:
                c.observe(
                    p,
                    s,
                    field=key,
                    raw=raw,
                    units="USD",
                    market_field=F.PRICE,
                    raw_field=f"meta.{path}",
                    source_ts=chart.price_time,
                )
    if F.VOLUME in fields:
        c.observe(
            p,
            s,
            field="session_volume",
            raw=chart.volume,
            units="shares",
            market_field=F.VOLUME,
            raw_field="meta.regularMarketVolume",
            source_ts=chart.price_time,
        )
    if F.HISTORY in fields or F.VOLATILITY in fields or F.PRICE in fields:
        closes = yahoo.completed_closes(chart, min(c.as_of, p.retrieved_at or c.as_of))
        if not closes:
            return
        last_t, last_v = closes[-1]
        last = c.observe(
            p,
            s,
            field="last_session_close",
            raw=last_v,
            units="USD",
            market_field=F.HISTORY,
            raw_field="indicators.quote[0].close",
            source_ts=last_t,
            note="Completed regular sessions only",
        )
        if F.VOLATILITY in fields or F.HISTORY in fields:
            window = closes[-61:]
            c.candles.append(
                CandleSeries(
                    s.instrument_id,
                    V.YAHOO,
                    86400,
                    [t for t, _ in window],
                    [v for _, v in window],
                    p,
                    last.id,
                    stats.TRADING_DAYS,
                )
            )
        if price.value and chart.price_time and chart.price_time <= c.as_of + timedelta(seconds=120):
            earlier = [(t, v) for t, v in closes if t.date() < chart.price_time.date()]
            if earlier:
                prev_t, prev_v = earlier[-1]
                prev = c.observe(
                    p,
                    s,
                    field="previous_close",
                    raw=prev_v,
                    units="USD",
                    market_field=F.HISTORY,
                    raw_field="indicators.quote[0].close",
                    source_ts=prev_t,
                )
                _metric(
                    c,
                    "session_return",
                    f"{asset} session return",
                    price.value / prev_v - 1,
                    "fraction",
                    "last / previous session close − 1",
                    [price, prev],
                )
        if F.HISTORY not in fields:
            return
        for n in (5, 21, 63):
            if len(closes) > n:
                t, v = closes[-1 - n]
                before = c.observe(
                    p,
                    s,
                    field=f"close_{n}_sessions_ago",
                    raw=v,
                    units="USD",
                    market_field=F.HISTORY,
                    raw_field="indicators.quote[0].close",
                    note=f"Historical close at {iso(t)}, retrieved with the chart",
                )
                _metric(
                    c,
                    f"return_{n}",
                    f"{asset} {n}-session return",
                    last_v / v - 1,
                    "fraction",
                    "last completed close / earlier close − 1",
                    [last, before],
                )
        if asset == "^GSPC":
            return
        bp, benchmark = daily_chart(c.ctx, "^GSPC", fetch=c.fetch)
        if benchmark:
            other = yahoo.completed_closes(benchmark, min(c.as_of, bp.retrieved_at or c.as_of))
            dates, ra, rb = stats.aligned_returns({t.date(): v for t, v in closes}, {t.date(): v for t, v in other})
            if len(dates) < 3:
                return
            bc = stats.beta_correlation(ra[-60:], rb[-60:])
            b = c.observe(
                bp,
                s,
                field="benchmark_close",
                raw={t.date(): v for t, v in other}[dates[-1]],
                units="index points",
                market_field=F.HISTORY,
                raw_field="indicators.quote[0].close",
                source_ts=next(t for t, _ in other if t.date() == dates[-1]),
                note="S&P 500 (^GSPC) benchmark",
            )
            for label, value, formula in (
                ("beta", bc.beta, "cov(asset, index) / var(index)"),
                ("correlation", bc.correlation, "Pearson correlation"),
            ):
                _metric(
                    c,
                    label,
                    f"{asset} {label} vs S&P 500",
                    value,
                    "ratio",
                    formula,
                    [last, b],
                    f"{bc.n} aligned daily log returns",
                )


def issuer(c: Collector, asset: str) -> None:
    s = _dataset(asset, V.EDGAR)
    (fp, facts), (sp, reports) = company_data(c.ctx, asset, c.as_of, fetch=c.fetch)
    _register(c, s, bool(facts or reports), fp.error or sp.error)
    inputs: dict[str, ObservedValue] = {}
    for name, f in (facts.latest if facts else {}).items():
        inputs[name] = c.observe(
            fp,
            s,
            field=name,
            raw=f.value,
            units=f.unit,
            market_field=F.FUNDAMENTALS,
            raw_field=f.raw_path,
            note=f"{f.form} filed {f.filed}, period ending {f.period_end}, accession {f.accession}",
        )
    if facts:
        for period in ("quarter", "annual"):
            rev_key, income_key = f"revenue_{period}", f"net_income_{period}"
            sales, profit = facts.latest.get(rev_key), facts.latest.get(income_key)
            if (
                sales
                and sales.value > 0
                and profit
                and sales.accession
                and (sales.accession, sales.period_start, sales.period_end)
                == (profit.accession, profit.period_start, profit.period_end)
            ):
                _metric(
                    c,
                    f"net_margin_{period}",
                    f"{asset} {period} net margin",
                    profit.value / sales.value,
                    "fraction",
                    "net income / revenue",
                    [inputs[income_key], inputs[rev_key]],
                    f"Period ending {sales.period_end}",
                )
            prior = facts.prior_year.get(rev_key)
            if sales and prior and prior.value > 0:
                base = c.observe(
                    fp,
                    s,
                    field=f"prior_year_{rev_key}",
                    raw=prior.value,
                    units=prior.unit,
                    market_field=F.FUNDAMENTALS,
                    raw_field=prior.raw_path,
                    note=f"Prior-year comparison in {prior.form} filed {prior.filed}, period ending {prior.period_end}, accession {prior.accession}",
                )
                _metric(
                    c,
                    f"revenue_growth_{period}",
                    f"{asset} {period} revenue growth YoY",
                    sales.value / prior.value - 1,
                    "fraction",
                    "revenue / same filing's prior-year revenue − 1",
                    [inputs[rev_key], base],
                    f"{sales.period_end} vs {prior.period_end}",
                )
    for report in (reports.filings if reports else [])[:3]:
        if report.filing_date:
            c.observe(
                sp,
                s,
                field=f"filing_age_{report.position}",
                raw=(c.as_of.astimezone(calendar.NEW_YORK).date() - report.filing_date).days,
                source_value=report.filing_date.isoformat(),
                units="days",
                market_field=F.FUNDAMENTALS,
                raw_field=f"filings.recent.filingDate[{report.position}]",
                note=f"{report.form} filed {report.filing_date} · {report.url}",
            )


def market_context(c: Collector, venue: V) -> None:
    s = _dataset(None, venue)
    if venue is V.COINGECKO:
        p, g = read(c.ctx, context.coingecko_global(), context.parse_coingecko_global, fetch=c.fetch)
        _register(c, s, g is not None, p.error)
        if g:
            for name, val, unit, key in [
                ("global_market_cap", g.total_market_cap_usd, "USD", "total_market_cap.usd"),
                ("btc_dominance", g.btc_dominance_pct, "percent", "market_cap_percentage.btc"),
                (
                    "market_cap_change_24h",
                    g.market_cap_change_24h_pct,
                    "percent",
                    "market_cap_change_percentage_24h_usd",
                ),
            ]:
                c.observe(
                    p,
                    s,
                    field=name,
                    raw=val,
                    units=unit,
                    market_field=F.MARKET_CONTEXT,
                    raw_field="data." + key,
                    source_ts=g.updated_at,
                )
    elif venue is V.DEFILLAMA:
        p, coins = read(c.ctx, context.defillama_stablecoins(), context.parse_stablecoins, fetch=c.fetch)
        _register(c, s, bool(coins), p.error)
        for coin in coins or []:
            if coin.symbol in ("USDT", "USDC", "DAI") and coin.peg_deviation_bps is not None:
                o = c.observe(
                    p,
                    s,
                    field=f"{coin.symbol}_price",
                    raw=coin.price,
                    units="USD",
                    market_field=F.MARKET_CONTEXT,
                    raw_field=f"peggedAssets[{coin.position}].price",
                )
                _metric(
                    c,
                    f"peg_deviation_{coin.symbol}",
                    f"{coin.symbol} peg deviation",
                    coin.peg_deviation_bps,
                    "bps",
                    "(price − 1) × 10000",
                    [o],
                )
    else:
        p, readings = read(c.ctx, context.fear_greed(), context.parse_fear_greed, fetch=c.fetch)
        _register(c, s, bool(readings), p.error)
        if readings:
            x = readings[0]
            c.observe(
                p,
                s,
                field="fear_greed",
                raw=x.value,
                units="index points",
                market_field=F.MARKET_CONTEXT,
                raw_field="data[0].value",
                source_ts=x.time,
                note=x.classification,
            )
