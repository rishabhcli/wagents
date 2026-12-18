"""Deterministic analysis of a collected snapshot: comparisons, derived metrics, flags,
anomalies, invalidation conditions and the evidence verdict."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from snowbank_core.marketdata import yahoo
from snowbank_core.schemas import DataStatus, Freshness, SourceReport
from snowbank_core.timeutil import iso

from marketgrid import metrics as M
from marketgrid.adapters.common import Collector, EventContract, FundingInfo
from marketgrid.freshness import assess, equity_session_open
from marketgrid.schemas import (
    Anomaly,
    ComparisonEntry,
    ComparisonGroup,
    DerivedMetric,
    EvidenceVerdict,
    FeedFlag,
    InstrumentKind,
    InvalidationCondition,
    MarketField,
    Network,
    ObservedValue,
    SettlementComparison,
    SettlementTerms,
    Venue,
)

PRICE_TOLERANCE_BPS = 50.0
FUNDING_TOLERANCE_BPS_APR = 1000.0  # 10 percentage points of annualised funding
MARK_INDEX_ALERT_BPS = 25.0
ORACLE_DEVIATION_ALERT_BPS = 25.0
EVENT_MODEL_GAP = 0.15
WIDE_SPREAD_BPS = 50.0
WIDE_EVENT_SPREAD = 0.10
OVERROUND_ALERT = 0.05
PRICE_FIELDS = {"mark_price", "last_price", "index_price", "oracle_price", "mid_price"}


@dataclass
class Analysis:
    comparisons: list[ComparisonGroup] = field(default_factory=list)
    derived: list[DerivedMetric] = field(default_factory=list)
    flags: list[FeedFlag] = field(default_factory=list)
    anomalies: list[Anomaly] = field(default_factory=list)
    invalidation: list[InvalidationCondition] = field(default_factory=list)
    valid_until: datetime | None = None
    evidence: EvidenceVerdict | None = None
    consensus: dict[str, float] = field(default_factory=dict)
    annual_vol: dict[str, float] = field(default_factory=dict)
    vol_metric: dict[str, str] = field(default_factory=dict)
    event_metrics: dict[str, dict[str, float | None]] = field(default_factory=dict)


def _r(x: float | None, digits: int = 6) -> float | None:
    return None if x is None or not math.isfinite(x) else round(x, digits)


class Analyzer:
    def __init__(
        self,
        col: Collector,
        terms: list[SettlementTerms],
        comparisons: list[SettlementComparison],
        reports: list[SourceReport],
        fields: set[MarketField] | None = None,
    ) -> None:
        self.col = col
        self.req = col.request
        self.fields = set(fields) if fields is not None else set(col.request.selected_fields())
        self.as_of = col.as_of
        self.obs = col.observations
        self.terms = {t.instrument_id: t for t in terms}
        self.settlement_comparisons = comparisons
        self.reports = reports
        self.a = Analysis()
        self._derived_ids: set[str] = set()

    # -- helpers ---------------------------------------------------------------------------
    def _metric(
        self,
        id_: str,
        name: str,
        value: float | None,
        units: str,
        formula: str,
        inputs: list[str],
        instruments: list[str],
        assumptions: list[str] | None = None,
        note: str | None = None,
        digits: int = 6,
    ) -> DerivedMetric | None:
        if id_ in self._derived_ids:
            return None
        self._derived_ids.add(id_)
        metric = DerivedMetric(
            id=id_,
            name=name,
            value=_r(value, digits),
            units=units,
            formula=formula,
            inputs=inputs,
            instrument_ids=instruments,
            assumptions=assumptions or [],
            note=note,
        )
        self.a.derived.append(metric)
        return metric

    def _flag(self, flag: FeedFlag) -> None:
        if all(f.id != flag.id for f in self.a.flags):
            self.a.flags.append(flag)

    def _get(self, inst: str, fld: str) -> ObservedValue | None:
        return self.obs.get(f"obs:{inst}:{fld}")

    def _usable(self, o: ObservedValue | None) -> bool:
        return o is not None and o.value is not None and o.freshness is Freshness.FRESH

    # -- main ----------------------------------------------------------------------------------
    def run(self) -> Analysis:
        self.a.derived.extend(self.col.metrics)
        self._book_metrics()
        self._quote_mids()
        self._price_comparisons()
        self._perp_metrics()
        self._volatility()
        self._funding()
        self._oracles()
        self._events()
        self._agents()
        self._source_flags()
        self._stale_flags()
        self._settlement_anomalies()
        self._invalidation()
        self._verdict()
        self.a.flags.extend(f for f in self.col.flags if all(f.id != g.id for g in self.a.flags))
        self.a.flags.sort(key=lambda f: ({"critical": 0, "warning": 1, "info": 2}[f.severity], f.id))
        self.a.derived.sort(key=lambda d: d.id)
        self.a.anomalies.sort(key=lambda x: ({"critical": 0, "warning": 1, "info": 2}[x.severity], x.id))
        return self.a

    # -- books ----------------------------------------------------------------------------
    def _book_metrics(self) -> None:
        for book in sorted(self.col.books, key=lambda b: b.instrument_id):
            inst = book.instrument_id
            prob = book.price_units == "probability"
            notional = self.req.event_notional_usd if prob else self.req.reference_notional_usd
            if not book.bids or not book.asks:
                self._flag(
                    FeedFlag(
                        id=f"flag:one_sided:{inst}",
                        kind="thin_book",
                        severity="warning",
                        subject_ids=[inst],
                        message=f"{book.venue.value} book for {inst} is one-sided or empty "
                        f"({len(book.bids)} bids, {len(book.asks)} asks)",
                    )
                )
                continue
            bid, ask = book.bids[0][0], book.asks[0][0]
            src_ids = [i for i in (book.bid_obs_id, book.ask_obs_id) if i] or [f"book:{inst}"]
            if M.is_crossed(bid, ask):
                self._flag(
                    FeedFlag(
                        id=f"flag:crossed:{inst}",
                        kind="crossed_book",
                        severity="critical",
                        subject_ids=[inst],
                        message=f"{inst} book is crossed: best bid {bid} > best ask {ask}",
                        observed=bid - ask,
                    )
                )
                continue
            mid = M.mid_price(bid, ask)
            self._metric(
                f"mid:{inst}", "book mid price", mid, book.price_units, "(best_bid + best_ask) / 2", src_ids, [inst]
            )
            if prob:
                spread = ask - bid
                self._metric(
                    f"spread:{inst}",
                    "bid/ask spread",
                    spread,
                    "probability points",
                    "best_ask - best_bid",
                    src_ids,
                    [inst],
                )
                if spread > WIDE_EVENT_SPREAD:
                    self._flag(
                        FeedFlag(
                            id=f"flag:wide_spread:{inst}",
                            kind="wide_spread",
                            severity="warning",
                            subject_ids=[inst],
                            message=f"{inst} spread is {spread:.3f} probability points",
                            threshold=WIDE_EVENT_SPREAD,
                            observed=_r(spread, 4),
                            units="probability points",
                        )
                    )
            else:
                sbps = M.spread_bps(bid, ask)
                self._metric(
                    f"spread_bps:{inst}",
                    "bid/ask spread",
                    sbps,
                    "bps",
                    "(best_ask - best_bid) / mid * 1e4",
                    src_ids,
                    [inst],
                    digits=3,
                )
                if sbps is not None and sbps > WIDE_SPREAD_BPS:
                    self._flag(
                        FeedFlag(
                            id=f"flag:wide_spread:{inst}",
                            kind="wide_spread",
                            severity="warning",
                            subject_ids=[inst],
                            message=f"{inst} spread is {sbps:.1f} bps",
                            threshold=WIDE_SPREAD_BPS,
                            observed=_r(sbps, 2),
                            units="bps",
                        )
                    )
                # How far from mid the visible snapshot reaches: beyond that, depth is simply not observed.
                reach_bps = min(
                    abs(M.premium_bps(book.bids[-1][0], mid) or 0.0), abs(M.premium_bps(book.asks[-1][0], mid) or 0.0)
                )
                for band in (10.0, 50.0):
                    depth = M.depth_within_bps(book.bids, mid or 0, band, "bid") + M.depth_within_bps(
                        book.asks, mid or 0, band, "ask"
                    )
                    self._metric(
                        f"depth_{int(band)}bps:{inst}",
                        f"two-sided depth within {band:g} bps of mid",
                        depth,
                        f"{book.price_units} notional",
                        f"sum(price*size) for levels within mid*(1±{band:g}/1e4)",
                        src_ids,
                        [inst],
                        digits=2,
                        note=(
                            f"lower bound: the visible snapshot ({len(book.bids)}x{len(book.asks)} levels) reaches "
                            f"only {reach_bps:.1f} bps from mid"
                            if reach_bps < band
                            else None
                        ),
                    )
            label = "USD" if not prob else "USD (shares × price)"
            for side, levels in (("buy", book.asks), ("sell", book.bids)):
                walk = M.walk_book(levels, notional)
                note = (
                    None
                    if walk.fully_filled
                    else f"book exhausted after {walk.filled_notional:,.2f} of {notional:,.2f}; "
                    "cost is for the visible part only"
                )
                if prob:
                    # Binary contracts: cost in probability points is what moves a break-even, not bps of a
                    # price near zero.
                    cost = None
                    if walk.vwap is not None and mid is not None:
                        cost = walk.vwap - mid if side == "buy" else mid - walk.vwap
                    self._metric(
                        f"slippage_{side}:{inst}",
                        f"market {side} cost for {notional:,.0f} {label}",
                        cost,
                        "probability points vs mid",
                        "walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap",
                        src_ids,
                        [inst],
                        [f"order size {notional:,.2f}; visible book only"],
                        note,
                        digits=4,
                    )
                else:
                    self._metric(
                        f"slippage_{side}:{inst}",
                        f"market {side} slippage for {notional:,.0f} {label}",
                        M.slippage_bps(walk.vwap, mid, side),
                        "bps vs mid",
                        "walk visible levels until notional filled; (vwap / mid - 1) * 1e4",
                        src_ids,
                        [inst],
                        [f"reference notional {notional:,.2f}; visible book only"],
                        note,
                        digits=3,
                    )
                if not walk.fully_filled:
                    self._flag(
                        FeedFlag(
                            id=f"flag:thin:{inst}:{side}",
                            kind="thin_book",
                            severity="warning",
                            subject_ids=[inst],
                            message=f"visible {book.venue.value} book for {inst} cannot fill a {notional:,.0f} USD "
                            f"{side}: only {walk.filled_notional:,.2f} USD available",
                            threshold=notional,
                            observed=_r(walk.filled_notional, 2),
                            units=label,
                        )
                    )

    def _quote_mids(self) -> None:
        """Mid and spread from best bid/ask observations for instruments without a depth book."""
        insts = sorted({o.instrument_id for o in self.obs.values() if o.field == "best_bid"})
        for inst in insts:
            if f"mid:{inst}" in self._derived_ids:
                continue
            bid, ask = self._get(inst, "best_bid"), self._get(inst, "best_ask")
            if not (bid and ask and bid.value and ask.value):
                continue
            if M.is_crossed(bid.value, ask.value):
                self._flag(
                    FeedFlag(
                        id=f"flag:crossed:{inst}",
                        kind="crossed_book",
                        severity="critical",
                        subject_ids=[bid.id, ask.id],
                        message=f"{inst} quote is crossed: bid {bid.value} > ask {ask.value}",
                        observed=bid.value - ask.value,
                    )
                )
                continue
            self._metric(
                f"mid:{inst}",
                "quote mid price",
                M.mid_price(bid.value, ask.value),
                bid.units,
                "(best_bid + best_ask) / 2",
                [bid.id, ask.id],
                [inst],
            )
            self._metric(
                f"spread_bps:{inst}",
                "bid/ask spread",
                M.spread_bps(bid.value, ask.value),
                "bps",
                "(best_ask - best_bid) / mid * 1e4",
                [bid.id, ask.id],
                [inst],
                digits=3,
            )

    # -- price comparison -----------------------------------------------------------------
    def _price_entries(self, asset: str) -> list[tuple[str, ObservedValue | None, float | None, str]]:
        """(entry id, observation, value, field) candidates for the asset's USD price group."""
        out: list[tuple[str, ObservedValue | None, float | None, str]] = []
        insts = sorted(
            {
                o.instrument_id
                for o in self.obs.values()
                if o.symbol.asset == asset
                and o.kind
                in (
                    InstrumentKind.SPOT,
                    InstrumentKind.PERPETUAL,
                    InstrumentKind.INDEX,
                    InstrumentKind.ORACLE,
                    InstrumentKind.DATASET,
                )
            }
        )
        for inst in insts:
            kind = next(o.kind for o in self.obs.values() if o.instrument_id == inst)
            if kind is InstrumentKind.SPOT:
                mid = next((d for d in self.a.derived if d.id == f"mid:{inst}"), None)
                bid = self._get(inst, "best_bid")
                if mid is not None and mid.value is not None and bid is not None:
                    out.append((f"mid:{inst}", bid, mid.value, "book_mid"))
                elif (last := self._get(inst, "last_price")) is not None:
                    out.append((last.id, last, last.value, "last_price"))
            elif kind is InstrumentKind.PERPETUAL:
                for fld in ("mark_price", "index_price", "oracle_price"):
                    o = self._get(inst, fld)
                    if o is not None:
                        out.append((o.id, o, o.value, fld))
            elif kind is InstrumentKind.DATASET:
                o = self._get(inst, "last_price")
                if o is not None:
                    out.append((o.id, o, o.value, "equity_last_price"))
            else:
                for fld in ("index_price", "oracle_price"):
                    o = self._get(inst, fld)
                    if o is not None:
                        out.append((o.id, o, o.value, fld))
        return out

    def _price_comparisons(self) -> None:
        assets = sorted(
            {o.symbol.asset for o in self.obs.values() if o.symbol.asset and o.field in PRICE_FIELDS | {"best_bid"}}
        )
        for asset in assets:
            entries = self._price_entries(asset)
            if not entries:
                continue
            # One representative per instrument: spot mid/last, perp mark, index or oracle. A perp's own index is
            # shown for comparison but not counted again, so one venue cannot carry two votes.
            representative: dict[str, str] = {}
            for eid, o, value, fld in entries:
                if o is None or value is None:
                    continue
                if o.kind is InstrumentKind.PERPETUAL and fld != "mark_price":
                    continue
                representative.setdefault(o.instrument_id, eid)
            closed_refs = {
                eid
                for eid, o, _v, fld in entries
                if o is not None and fld == "equity_last_price" and not equity_session_open(self.col.as_of)
            }
            eligible: list[tuple[str, float]] = [
                (eid, value)
                for eid, o, value, _fld in entries
                if o is not None
                and value is not None
                and representative.get(o.instrument_id) == eid
                and o.network is not Network.TESTNET
                and o.freshness is Freshness.FRESH
                and eid not in closed_refs
            ]
            cons, dropped_idx = M.trimmed_consensus(
                [v for _, v in eligible],
                lambda v, med: abs(M.premium_bps(v, med) or 0.0) <= PRICE_TOLERANCE_BPS,
            )
            dropped = {eligible[i][0] for i in dropped_idx}
            voting = {eid for eid, _ in eligible} - dropped
            rows: list[ComparisonEntry] = []
            for eid, o, value, fld in entries:
                assert o is not None
                dev = M.premium_bps(value, cons.value)
                rz = M.robust_z(value, cons) if value is not None else None
                included = eid in voting
                if value is None:
                    status = "missing"
                elif o.network is Network.TESTNET or eid in closed_refs:
                    status = "non_comparable"
                elif o.freshness is Freshness.STALE:
                    status = "stale"
                elif o.freshness is Freshness.UNKNOWN:
                    status = "non_comparable"
                elif dev is not None and abs(dev) > PRICE_TOLERANCE_BPS:
                    status = "conflict"
                else:
                    status = "agrees"
                note = {
                    "non_comparable": "testnet venue: shown for reference, excluded from consensus",
                    "stale": "older than its freshness tolerance; excluded from consensus",
                }.get(status)
                if o.freshness is Freshness.UNKNOWN and value is not None:
                    note = "timestamp cannot be verified, excluded from consensus"
                if eid in closed_refs:
                    note = (
                        "US equity regular session (09:30-16:00 ET) closed at as_of: last session price shown for "
                        "reference, excluded from consensus; 24/7 perps can move ahead of it"
                    )
                elif status == "conflict" and eid in dropped:
                    note = f"outside ±{PRICE_TOLERANCE_BPS:.0f} bps of the majority; excluded from consensus"
                elif status == "conflict" and included:
                    note = "no majority agrees, so this value still counts; treat the consensus as uncertain"
                elif note is None and not included and status in ("agrees", "conflict"):
                    note = "venue's own index shown for comparison; the instrument votes once (mark price)"
                rows.append(
                    ComparisonEntry(
                        observation_id=eid,
                        venue=o.venue,
                        network=o.network,
                        instrument_id=o.instrument_id,
                        field=fld,
                        value=_r(value, 8),
                        deviation_bps=_r(dev, 3),
                        robust_z=_r(rz, 3),
                        included_in_consensus=included,
                        status=status,  # type: ignore[arg-type]
                        age_seconds=o.age_seconds,
                        data_status=o.provenance.data_status,
                        note=note,
                    )
                )
                if status == "conflict":
                    self._flag(
                        FeedFlag(
                            id=f"flag:conflict:{eid}",
                            kind="conflict",
                            severity="warning",
                            subject_ids=[eid],
                            message=f"{o.venue.value} {fld} for {asset} deviates {dev:+.1f} bps from the "
                            f"{cons.n}-source consensus {cons.value:,.2f}",
                            threshold=PRICE_TOLERANCE_BPS,
                            observed=_r(dev, 2),
                            units="bps",
                        )
                    )
                if eid in closed_refs and dev is not None:
                    self._flag(
                        FeedFlag(
                            id=f"flag:session_closed:{eid}",
                            kind="non_comparable",
                            severity="info",
                            subject_ids=[eid],
                            message=f"{asset} equity reference ({o.venue.value}) is {dev:+.1f} bps from the perp "
                            "consensus, but the US equity regular session was closed at as_of; the gap includes "
                            "any move since the last session",
                            observed=_r(dev, 2),
                            units="bps",
                        )
                    )
                elif status == "non_comparable" and o.network is Network.TESTNET and dev is not None:
                    self._flag(
                        FeedFlag(
                            id=f"flag:testnet:{eid}",
                            kind="non_comparable",
                            severity="info",
                            subject_ids=[eid],
                            message=f"{o.venue.value} testnet {fld} for {asset} is {dev:+.1f} bps from the mainnet "
                            "consensus; testnet prices are not mainnet evidence",
                            observed=_r(dev, 2),
                            units="bps",
                        )
                    )
            group = ComparisonGroup(
                id=f"cmp:{asset}:price_usd",
                asset=asset,
                measure="price (USD-equivalent)",
                units="USD/USDT/USDC",
                consensus=_r(cons.value, 6),
                consensus_method=f"median of {cons.n} fresh mainnet instruments (one value each)"
                + (
                    f"; {len(dropped)} outlier(s) beyond ±{PRICE_TOLERANCE_BPS:.0f} bps of the preliminary median "
                    "excluded"
                    if dropped
                    else ""
                ),
                dispersion_bps=_r(cons.dispersion_bps, 3),
                tolerance_bps=PRICE_TOLERANCE_BPS,
                entries=rows,
            )
            self.a.comparisons.append(group)
            # A testnet-only comparison still has a useful range stress when the stock market is closed.
            self._glasser_stress(rows, closed_refs)
            if cons.value is not None:
                self.a.consensus[asset] = cons.value
                self._metric(
                    f"consensus:{asset}:price_usd",
                    f"{asset} consensus price",
                    cons.value,
                    "USD-equivalent",
                    "median(included comparison entries)",
                    [r.observation_id for r in rows if r.included_in_consensus],
                    [],
                    ["USD, USDT and USDC quotes are treated as equivalent; stablecoin basis is ignored"],
                )
                self._equity_reference(asset, rows, closed_refs)
                for r in rows:
                    if (
                        r.status == "non_comparable"
                        and r.network is Network.TESTNET
                        and r.deviation_bps is not None
                        and abs(r.deviation_bps) > PRICE_TOLERANCE_BPS
                    ):
                        self.a.anomalies.append(
                            Anomaly(
                                id=f"anom:testnet_divergence:{r.observation_id}",
                                kind="testnet_divergence",
                                severity="info",
                                description=f"{r.venue.value} testnet {r.field} for {asset} is {r.deviation_bps:+.1f} bps from the "
                                f"mainnet consensus {cons.value:,.2f}",
                                evidence_ids=[r.observation_id, f"consensus:{asset}:price_usd"],
                                possible_explanations=[
                                    "testnet books are thin and maintained by test market makers",
                                    "the testnet oracle/index may follow a different feed or update cadence",
                                    "testnet collateral is not real money, so arbitrage does not pin the price",
                                ],
                            )
                        )

    def _glasser_stress(self, rows: list[ComparisonEntry], closed_refs: set[str]) -> None:
        """Gross P&L if a perpetual revisits either extreme of the reported cash-equity range."""
        ref = next((r for r in rows if r.venue is Venue.GLASSER and r.field == "equity_last_price"), None)
        if not ref or not ref.value or not self._usable(self.obs.get(ref.observation_id)):
            return
        low = self._get(ref.instrument_id, "day_low")
        high = self._get(ref.instrument_id, "day_high")
        if not low or not high or not low.value or not high.value or not self._usable(low) or not self._usable(high):
            return
        notional = self.req.reference_notional_usd
        session = "regular session closed" if ref.observation_id in closed_refs else "regular session open"
        for r in rows:
            if (
                r.field != "mark_price"
                or not r.value
                or r.value <= 0
                or not self._usable(self.obs.get(r.observation_id))
            ):
                continue
            if r.data_status != ref.data_status:
                continue  # never combine a recorded quote with a live mark
            for extreme in (low, high):
                assert extreme.value is not None
                self._metric(
                    f"glasser_{extreme.field}_pnl:{r.instrument_id}",
                    f"Long P&L at Glasser share {extreme.field.replace('_', ' ')}",
                    notional * (extreme.value / r.value - 1),
                    "USD",
                    f"{notional} USD × ({extreme.field} / mark_price - 1)",
                    [r.observation_id, extreme.id],
                    [r.instrument_id, ref.instrument_id],
                    [
                        "Illustrative gross long P&L before fees, funding and slippage. Reverse signs for a short.",
                        "Assumes the perpetual moves to the share price. No probability or fill is implied.",
                    ],
                    note=f"{ref.data_status} · {session} · ${notional:,.2f} notional",
                    digits=2,
                )

    def _equity_reference(self, asset: str, rows: list[ComparisonEntry], closed_refs: set[str]) -> None:
        """Premium of each perp to the underlying share price, and an anomaly for large gaps."""
        refs = [r for r in rows if r.field == "equity_last_price" and r.value]
        if not refs:
            return
        ref = min(
            refs,
            key=lambda r: (not r.included_in_consensus, r.age_seconds if r.age_seconds is not None else float("inf")),
        )
        ref_obs = self.obs.get(ref.observation_id)
        closed = ref.observation_id in closed_refs
        when = iso(ref_obs.source_timestamp) if ref_obs and ref_obs.source_timestamp else "an unknown time"
        assumptions = [
            f"reference is the {asset} share price reported by {ref.instrument_id} at {when}",
            "US equity regular session closed at as_of: the premium includes any move since the last session"
            if closed
            else "US equity regular session open at as_of",
            "NYSE holidays and early closes are applied for 2026–2027",
        ]
        for r in rows:
            if r.field != "mark_price" or r.value is None or ref.value is None:
                continue
            premium = M.premium_bps(r.value, ref.value)
            self._metric(
                f"equity_premium:{r.instrument_id}",
                "perp mark premium to the share price",
                premium,
                "bps",
                "(perp mark / equity last price - 1) * 1e4",
                [r.observation_id, ref.observation_id],
                [r.instrument_id, ref.instrument_id],
                assumptions,
            )
            if premium is not None and abs(premium) > PRICE_TOLERANCE_BPS and r.network is not Network.TESTNET:
                self.a.anomalies.append(
                    Anomaly(
                        id=f"anom:equity_gap:{r.instrument_id}",
                        kind="perp_vs_share_price_gap",
                        severity="info" if closed else "warning",
                        description=f"{r.instrument_id} mark is {premium:+.1f} bps from the {asset} share price "
                        + ("(equity session closed)" if closed else "(equity session open)"),
                        evidence_ids=[r.observation_id, ref.observation_id],
                        possible_explanations=(
                            [
                                "24/7 perps price news and futures moves that the closed share market has not "
                                "traded yet",
                                "the reference is the last session or extended-hours print, not a live quote",
                                "funding and positioning on the perp venue",
                            ]
                            if closed
                            else [
                                "the perp venue's index lags or diverges from the primary listing",
                                "thin perp book or directional crowding",
                                "quote delay at the reference provider",
                            ]
                        ),
                    )
                )

    # -- perps ------------------------------------------------------------------------------
    def _perp_metrics(self) -> None:
        for inst in sorted({o.instrument_id for o in self.obs.values() if o.kind is InstrumentKind.PERPETUAL}):
            mark = self._get(inst, "mark_price")
            ref = self._get(inst, "oracle_price") or self._get(inst, "index_price")
            asset = mark.symbol.asset if mark else None
            if mark and ref and mark.value and ref.value:
                prem = M.premium_bps(mark.value, ref.value)
                self._metric(
                    f"premium_mark_vs_index:{inst}",
                    "mark premium to own index/oracle",
                    prem,
                    "bps",
                    "(mark / index - 1) * 1e4",
                    [mark.id, ref.id],
                    [inst],
                    digits=3,
                )
                if prem is not None and abs(prem) > MARK_INDEX_ALERT_BPS:
                    self.a.anomalies.append(
                        Anomaly(
                            id=f"anom:mark_index:{inst}",
                            kind="mark_index_divergence",
                            severity="warning" if abs(prem) < 4 * MARK_INDEX_ALERT_BPS else "critical",
                            description=f"{inst} mark is {prem:+.1f} bps from its own index/oracle",
                            evidence_ids=[mark.id, ref.id],
                            possible_explanations=[
                                "directional crowding pushing mark away from index (watch funding)",
                                "a stale or lagging index component",
                                "thin book around the mark price",
                            ],
                        )
                    )
            cons = self.a.consensus.get(asset or "")
            if mark and mark.value and cons:
                self._metric(
                    f"basis_vs_consensus:{inst}",
                    "mark basis to cross-venue consensus",
                    M.premium_bps(mark.value, cons),
                    "bps",
                    "(mark / consensus - 1) * 1e4",
                    [mark.id, f"consensus:{asset}:price_usd"],
                    [inst],
                    digits=3,
                    assumptions=["perpetuals have no expiry, so this basis is not annualised"],
                )

    # -- volatility -------------------------------------------------------------------------
    def _volatility(self) -> None:
        preferred: dict[str, tuple[int, float, str]] = {}
        for series in sorted(self.col.candles, key=lambda s: s.instrument_id):
            vol = M.realized_vol(series.closes, series.periods_per_year or M.SECONDS_PER_YEAR / series.interval_s)
            asset = self.col.instruments[series.instrument_id].asset or series.instrument_id.split("-")[0]
            self._metric(
                f"realized_vol:{series.instrument_id}",
                f"{len(series.closes)}-candle realized volatility",
                vol,
                "annualised fraction",
                "stdev(ln(c_t / c_{t-1})) * sqrt(periods per year)",
                [series.last_obs_id or f"candles:{series.instrument_id}"],
                [series.instrument_id],
                [
                    f"{series.periods_per_year:g} sessions per year"
                    if series.periods_per_year
                    else f"{series.interval_s // 3600}h candles",
                    "sample standard deviation",
                ],
            )
            if vol is not None and self._usable(self.obs.get(series.last_obs_id or "")):
                rank = {Venue.BINANCE: 0, Venue.YAHOO: 0, Venue.HYPERLIQUID: 1}.get(series.venue, 2)
                if asset not in preferred or rank < preferred[asset][0]:
                    preferred[asset] = (rank, vol, f"realized_vol:{series.instrument_id}")
        self.a.annual_vol = {k: v for k, (_, v, _id) in preferred.items()}
        self.a.vol_metric = {k: metric_id for k, (_, _v, metric_id) in preferred.items()}

    # -- funding ------------------------------------------------------------------------------
    def _funding(self) -> None:
        by_asset: dict[str, list[FundingInfo]] = defaultdict(list)
        for f in self.col.funding:
            by_asset[f.asset].append(f)
        for asset, items in sorted(by_asset.items()):
            rows: list[ComparisonEntry] = []
            aprs: list[float] = []
            for f in sorted(items, key=lambda f: f.instrument_id):
                apr = M.funding_apr(f.rate, f.interval_hours)
                p8 = M.funding_per_8h(f.rate, f.interval_hours)
                assumptions = [
                    f"interval {f.interval_hours}h ({f.interval_basis})",
                    "simple (non-compounded) annualisation",
                ]
                self._metric(
                    f"funding_apr:{f.instrument_id}",
                    "annualised funding rate",
                    apr,
                    "fraction per year",
                    "rate * (8760 / interval_hours)",
                    [f.rate_obs_id],
                    [f.instrument_id],
                    assumptions,
                )
                self._metric(
                    f"funding_8h:{f.instrument_id}",
                    "funding normalised to 8h",
                    p8,
                    "rate per 8h",
                    "rate * (8 / interval_hours)",
                    [f.rate_obs_id],
                    [f.instrument_id],
                    assumptions,
                    digits=8,
                )
                o = self.obs.get(f.rate_obs_id)
                if (
                    apr is not None
                    and f.network is not Network.TESTNET
                    and o is not None
                    and o.freshness is Freshness.FRESH
                ):
                    aprs.append(apr)
            cons = M.robust_consensus(aprs)
            for f in sorted(items, key=lambda f: f.instrument_id):
                apr = M.funding_apr(f.rate, f.interval_hours)
                o = self.obs.get(f.rate_obs_id)
                dev = (apr - cons.value) * 10_000 if apr is not None and cons.value is not None else None
                if apr is None:
                    status, inc = "missing", False
                elif f.network is Network.TESTNET:
                    status, inc = "non_comparable", False
                elif o is not None and o.freshness is Freshness.STALE:
                    status, inc = "stale", False
                elif not self._usable(o):
                    status, inc = "non_comparable", False
                elif dev is not None and abs(dev) > FUNDING_TOLERANCE_BPS_APR:
                    status, inc = "conflict", True
                else:
                    status, inc = "agrees", True
                rows.append(
                    ComparisonEntry(
                        observation_id=f"funding_apr:{f.instrument_id}",
                        venue=f.venue,
                        network=f.network,
                        instrument_id=f.instrument_id,
                        field="funding_apr",
                        value=_r(apr, 6),
                        deviation_bps=_r(dev, 2),
                        included_in_consensus=inc,
                        status=status,  # type: ignore[arg-type]
                        age_seconds=o.age_seconds if o else None,
                        data_status=o.provenance.data_status if o else None,
                        note="deviation is absolute, in bps of annualised funding",
                    )
                )
            if rows:
                self.a.comparisons.append(
                    ComparisonGroup(
                        id=f"cmp:{asset}:funding_apr",
                        asset=asset,
                        measure="annualised funding",
                        units="fraction per year",
                        deviation_basis="absolute",
                        consensus=_r(cons.value, 6),
                        consensus_method=f"median of {cons.n} fresh mainnet venues",
                        dispersion_bps=None,
                        tolerance_bps=FUNDING_TOLERANCE_BPS_APR,
                        entries=rows,
                    )
                )
                signs = {math.copysign(1, r.value) for r in rows if r.value and r.network is not Network.TESTNET}
                if len(signs) > 1 or any(r.status == "conflict" for r in rows):
                    self.a.anomalies.append(
                        Anomaly(
                            id=f"anom:funding_divergence:{asset}",
                            kind="funding_divergence",
                            severity="warning",
                            description=f"{asset} funding disagrees across mainnet venues "
                            + (
                                "(opposite signs)"
                                if len(signs) > 1
                                else f"(beyond {FUNDING_TOLERANCE_BPS_APR / 100:.0f}% APR)"
                            ),
                            evidence_ids=[r.observation_id for r in rows],
                            possible_explanations=[
                                "different funding formulas, caps and intervals",
                                "venue-specific positioning and leverage",
                                "rates sampled at different points of their funding periods",
                            ],
                        )
                    )

    # -- oracles -------------------------------------------------------------------------------
    def _oracles(self) -> None:
        for o in sorted(
            (o for o in self.obs.values() if o.kind is InstrumentKind.ORACLE and o.field == "oracle_price"),
            key=lambda o: o.id,
        ):
            asset = o.symbol.asset or ""
            cons = self.a.consensus.get(asset)
            if o.value is None or cons is None:
                continue
            dev = M.premium_bps(o.value, cons)
            self._metric(
                f"oracle_deviation:{o.instrument_id}",
                "oracle deviation from consensus",
                dev,
                "bps",
                "(oracle / consensus - 1) * 1e4",
                [o.id, f"consensus:{asset}:price_usd"],
                [o.instrument_id],
                digits=3,
            )
            if o.age_seconds is not None:
                self._metric(
                    f"oracle_age:{o.instrument_id}",
                    "seconds since last oracle update",
                    o.age_seconds,
                    "seconds",
                    "as_of - updatedAt",
                    [o.id],
                    [o.instrument_id],
                    digits=1,
                )
            if dev is not None and abs(dev) > ORACLE_DEVIATION_ALERT_BPS:
                stale = o.freshness is Freshness.STALE
                self.a.anomalies.append(
                    Anomaly(
                        id=f"anom:oracle_lag:{o.instrument_id}",
                        kind="stale_reference_while_moving" if stale else "oracle_lag",
                        severity="warning" if not stale else "critical",
                        description=f"Chainlink {asset}/USD is {dev:+.1f} bps from the consensus {cons:,.2f} "
                        f"({o.age_seconds:.0f}s since its last update, "
                        + (
                            "beyond its freshness tolerance)"
                            if stale
                            else f"within its {o.tolerance_seconds:.0f}s freshness tolerance: not stale, "
                            "but trailing the market until its next round)"
                        ),
                        evidence_ids=[o.id, f"consensus:{asset}:price_usd"],
                        possible_explanations=[
                            "Chainlink updates on a 0.5% deviation threshold or the heartbeat, so the answer "
                            "lags smaller moves",
                            "network congestion delaying oracle updates",
                            "a fast move since the last round",
                        ],
                    )
                )

    # -- event contracts ------------------------------------------------------------------------------
    def _fee(self, c: EventContract, price: float) -> tuple[float, str]:
        fees = self.req.fees
        if c.venue is Venue.KALSHI:
            if fees.kalshi == "none":
                return 0.0, "fees ignored by request"
            return M.kalshi_taker_fee(price), "Kalshi taker fee ceil(0.07*C*P*(1-P)) per 100 contracts"
        if c.venue is Venue.POLYMARKET:
            if fees.polymarket_bps is not None:
                return price * fees.polymarket_bps / 10_000, f"{fees.polymarket_bps} bps of notional (request)"
            if c.structured.get("fees_enabled") and c.structured.get("taker_base_fee"):
                bps = float(c.structured["taker_base_fee"])
                return price * bps / 10_000, f"market takerBaseFee {bps:g} bps (assumed bps of notional)"
            return 0.0, "market reports no taker fee"
        bps = fees.ex1024_bps + float(c.structured.get("creator_fee_bps") or 0)
        return price * bps / 10_000, f"{bps:g} bps of notional (request + creatorFeeBps)"

    def _events(self) -> None:
        groups: dict[str, list[tuple[float, float]]] = defaultdict(list)
        for inst, c in sorted(self.col.contracts.items()):
            bid_o = self.obs.get(c.yes_bid_id or "")
            ask_o = self.obs.get(c.yes_ask_id or "")
            last_o = self.obs.get(c.last_id or "")
            bid = bid_o.value if bid_o else None
            ask = ask_o.value if ask_o else None
            last = last_o.value if last_o else None
            ids = [x.id for x in (bid_o, ask_o, last_o) if x is not None]
            mid = M.implied_mid(bid if bid else None, ask if ask else None, last)
            em: dict[str, float | None] = {"yes_bid": bid, "yes_ask": ask, "yes_mid": mid}
            self._metric(
                f"implied_prob_mid:{inst}",
                "implied probability (mid)",
                mid,
                "probability",
                "(yes_bid + yes_ask) / 2; last trade only if one side is missing",
                ids,
                [inst],
            )
            if ask:
                fee, basis = self._fee(c, ask)
                be = M.breakeven_buy_yes(ask, fee)
                em["breakeven_buy"] = be
                self._metric(
                    f"breakeven_buy_yes:{inst}",
                    "fee-adjusted break-even probability to buy YES",
                    be,
                    "probability",
                    "yes_ask + taker fee per contract",
                    ids,
                    [inst],
                    [basis],
                )
            if bid:
                fee, basis = self._fee(c, bid)
                bs = M.breakeven_sell_yes(bid, fee)
                em["breakeven_sell"] = bs
                self._metric(
                    f"breakeven_sell_yes:{inst}",
                    "fee-adjusted break-even probability to sell YES",
                    bs,
                    "probability",
                    "yes_bid - taker fee per contract",
                    ids,
                    [inst],
                    [basis],
                )
            t = self.terms.get(inst)
            asset = (t.underlying if t else None) or c.asset
            spot = self.a.consensus.get(asset or "")
            vol = self.a.annual_vol.get(asset or "")
            if t and t.strike and t.comparison in ("above", "below") and spot and vol and t.settlement_time:
                seconds = (t.settlement_time - self.as_of).total_seconds()
                p_above = M.lognormal_prob_above(spot, t.strike, vol, seconds)
                ref = p_above if t.comparison == "above" else (None if p_above is None else 1 - p_above)
                em["reference_prob"] = ref
                self._metric(
                    f"reference_prob_lognormal:{inst}",
                    "driftless lognormal reference probability",
                    ref,
                    "probability",
                    "N(d2), d2 = (ln(S/K) - 0.5 σ² τ) / (σ √τ)",
                    [f"consensus:{asset}:price_usd", self.a.vol_metric.get(asset or "", f"realized_vol:{asset}")],
                    [inst],
                    [
                        f"S = consensus {spot:,.2f}",
                        f"K = {t.strike:,.2f}",
                        f"σ = realized {vol:.4f}",
                        f"τ = {max(seconds, 0) / 3600:.2f} h to {iso(t.settlement_time)}",
                        "zero drift; ignores settlement-source basis and averaging windows; not a market observation",
                    ],
                )
                if mid is not None and ref is not None:
                    gap = mid - ref
                    em["model_gap"] = gap
                    self._metric(
                        f"market_minus_reference:{inst}",
                        "market mid minus lognormal reference",
                        gap,
                        "probability points",
                        "implied_prob_mid - reference_prob_lognormal",
                        [f"implied_prob_mid:{inst}", f"reference_prob_lognormal:{inst}"],
                        [inst],
                    )
                    if abs(gap) > EVENT_MODEL_GAP:
                        self.a.anomalies.append(
                            Anomaly(
                                id=f"anom:event_model_gap:{inst}",
                                kind="event_vs_reference_gap",
                                severity="info",
                                description=f"{c.venue.value} {c.contract_id} mid {mid:.3f} vs lognormal reference {ref:.3f}",
                                evidence_ids=[f"implied_prob_mid:{inst}", f"reference_prob_lognormal:{inst}"],
                                possible_explanations=[
                                    "the market prices fatter tails than a lognormal",
                                    "realized volatility understates implied volatility into the event",
                                    "settlement source or observation time differs from the spot reference",
                                    "stale quotes or a thin book",
                                ],
                            )
                        )
                if mid is not None and c.group_key:
                    groups[c.group_key].append((t.strike, mid if t.comparison == "above" else 1 - mid))
            self.a.event_metrics[inst] = em
            labels = c.structured.get("outcome_labels") or []
            if len(labels) > 2:
                prices = [
                    self.obs[f"obs:{inst}:outcome_price:{lbl}"].value or 0.0
                    for lbl in labels
                    if f"obs:{inst}:outcome_price:{lbl}" in self.obs
                ]
                _, over = M.normalize_outcomes(prices)
                self._metric(
                    f"overround:{inst}",
                    "outcome price sum minus 1",
                    over,
                    "probability points",
                    "sum(outcome prices) - 1",
                    [f"obs:{inst}:outcome_price:{lbl}" for lbl in labels],
                    [inst],
                )
                if abs(over) > OVERROUND_ALERT:
                    self.a.anomalies.append(
                        Anomaly(
                            id=f"anom:overround:{inst}",
                            kind="multi_outcome_overround",
                            severity="info",
                            description=f"{inst} outcome prices sum to {1 + over:.3f}",
                            evidence_ids=[f"overround:{inst}"],
                            possible_explanations=[
                                "independent outcome books are not arbitraged together",
                                "stale outcome prices",
                            ],
                        )
                    )
        for key, pts in sorted(groups.items()):
            bad = M.monotonic_violations(pts)
            if bad:
                self.a.anomalies.append(
                    Anomaly(
                        id=f"anom:monotonicity:{key}",
                        kind="strike_monotonicity_violation",
                        severity="warning",
                        description=f"{key}: probability of finishing above a higher strike exceeds a lower strike for "
                        + ", ".join(f"{k1:,.2f} < {k2:,.2f}" for k1, k2 in bad),
                        evidence_ids=[key],
                        possible_explanations=[
                            "stale quotes on one strike",
                            "thin books",
                            "quotes sampled at different times",
                        ],
                    )
                )

    # -- agents -----------------------------------------------------------------------------------
    def _agents(self) -> None:
        listing: dict[str, dict[str, Any]] = self.col.extras.get("agent_listing", {})
        for inst, info in sorted(listing.items()):
            name = info.get("name") or inst
            evidence = [str(i) for i in info.get("observation_ids") or []]
            if info.get("unresponsive") is True:
                self.a.anomalies.append(
                    Anomaly(
                        id=f"anom:agent_unresponsive:{inst}",
                        kind="agent_unresponsive",
                        severity="warning",
                        description=f"Agentverse marks {name} as unresponsive (listing status "
                        f"'{info.get('status')}', last updated {info.get('last_updated')})",
                        evidence_ids=evidence or [inst],
                        possible_explanations=[
                            "the agent process or its mailbox is offline",
                            "recent requests timed out",
                            "the listing flag lags a recovered agent",
                        ],
                    )
                )
            elif info.get("status") == "inactive":
                self.a.anomalies.append(
                    Anomaly(
                        id=f"anom:agent_inactive:{inst}",
                        kind="agent_inactive",
                        severity="info",
                        description=f"Agentverse lists {name} as inactive (last updated {info.get('last_updated')})",
                        evidence_ids=evidence or [inst],
                        possible_explanations=["the agent is not currently running", "the listing is abandoned"],
                    )
                )
        for inst in sorted({o.instrument_id for o in self.obs.values() if o.kind is InstrumentKind.AGENT}):
            recent = self._get(inst, "asi1_recent_interactions")
            ok = self._get(inst, "asi1_recent_success_interactions")
            timed = self._get(inst, "asi1_recent_timedout_interactions")
            if recent and recent.value:
                if ok and ok.value is not None:
                    self._metric(
                        f"success_rate:{inst}",
                        "recent ASI:One success rate",
                        ok.value / recent.value,
                        "fraction",
                        "recent_success / recent",
                        [ok.id, recent.id],
                        [inst],
                    )
                if timed and timed.value is not None:
                    self._metric(
                        f"timeout_share:{inst}",
                        "recent timeout share",
                        timed.value / recent.value,
                        "fraction",
                        "recent_timedout / recent",
                        [timed.id, recent.id],
                        [inst],
                    )

    # -- source and staleness flags ----------------------------------------------------------------
    def _source_flags(self) -> None:
        for r in sorted(self.reports, key=lambda r: (r.source, r.resource)):
            key = f"{r.source}:{r.resource}"
            if r.status is DataStatus.UNAVAILABLE:
                self._flag(
                    FeedFlag(
                        id=f"flag:unavailable:{key}",
                        kind="unavailable_source",
                        severity="warning",
                        subject_ids=[key],
                        message=f"{r.source} {r.resource} unavailable: {r.error}",
                    )
                )
            elif r.fallback_from is not None:
                self._flag(
                    FeedFlag(
                        id=f"flag:fallback:{key}",
                        kind="fallback_data",
                        severity="warning",
                        subject_ids=[key],
                        message=f"{r.source} {r.resource} served from {r.status.value} data after the live "
                        f"fetch failed ({r.error})",
                    )
                )
            if r.synthetic:
                self._flag(
                    FeedFlag(
                        id=f"flag:synthetic:{key}",
                        kind="synthetic_data",
                        severity="warning",
                        subject_ids=[key],
                        message=f"{r.source} {r.resource} comes from a synthetic fixture, not a recording",
                    )
                )

    def _stale_flags(self) -> None:
        by_inst: dict[str, list[ObservedValue]] = defaultdict(list)
        for o in self.obs.values():
            if o.freshness is Freshness.STALE:
                by_inst[o.instrument_id].append(o)
        quote_fields = {"yes_bid", "yes_ask", "best_bid", "best_ask", "mark_price", "last_price", "oracle_price"}
        for inst, items in sorted(by_inst.items()):
            worst = max(items, key=lambda o: (o.age_seconds or 0) - o.tolerance_seconds)
            fresh = sorted(
                o.field
                for o in self.obs.values()
                if o.instrument_id == inst and o.value is not None and o.freshness is Freshness.FRESH
            )
            fresh_quotes = [f for f in fresh if f in quote_fields]
            self._flag(
                FeedFlag(
                    id=f"flag:stale:{inst}",
                    kind="stale",
                    severity="info" if fresh_quotes else "warning",
                    subject_ids=sorted(o.id for o in items),
                    message=f"{inst}: {', '.join(sorted(o.field for o in items))} older than tolerance "
                    f"(worst {worst.field}: {worst.age_seconds:.0f}s > {worst.tolerance_seconds:.0f}s)"
                    + (f"; quotes used for pricing are fresh ({', '.join(fresh_quotes)})" if fresh_quotes else ""),
                    threshold=worst.tolerance_seconds,
                    observed=worst.age_seconds,
                    units="seconds",
                )
            )

    def _settlement_anomalies(self) -> None:
        for comp in self.settlement_comparisons:
            if comp.verdict == "related_with_differences" and comp.same_source is False:
                self.a.anomalies.append(
                    Anomaly(
                        id=f"anom:settlement_mismatch:{'|'.join(comp.contract_ids)}",
                        kind="settlement_terms_differ",
                        severity="info",
                        description="event contracts on the same asset settle on different sources/times: "
                        + "; ".join(comp.differences[:3]),
                        evidence_ids=comp.contract_ids,
                        possible_explanations=[
                            "the venues reference different price indices (e.g. BRTI vs Binance BTC/USDT)",
                            "different observation times make the probabilities non-comparable without adjustment",
                        ],
                    )
                )

    # -- invalidation ---------------------------------------------------------------------------------
    def _invalidation(self) -> None:
        conds: list[InvalidationCondition] = []
        deadlines: list[datetime] = []
        horizon = 3600.0
        if self.req.decision_deadline:
            horizon = max(300.0, min(horizon, (self.req.decision_deadline - self.as_of).total_seconds()))
        for asset, cons in sorted(self.a.consensus.items()):
            vol = self.a.annual_vol.get(asset)
            sigma = M.horizon_sigma(vol, horizon) if vol else None
            half = max(2 * sigma, 0.0025) if sigma else 0.0025
            lo, hi = cons * (1 - half), cons * (1 + half)
            basis = (
                f"±2σ of a {horizon / 60:.0f}-minute move at realized vol {vol:.4f}"
                if sigma
                else "±25 bps (no volatility estimate)"
            )
            conds.append(
                InvalidationCondition(
                    id=f"inv:{asset}:consensus_band",
                    description=f"{asset} consensus leaves [{lo:,.2f}, {hi:,.2f}] ({basis})",
                    subject_id=f"consensus:{asset}:price_usd",
                    metric="consensus price",
                    operator="outside",
                    lower=_r(lo, 4),
                    upper=_r(hi, 4),
                    current=_r(cons, 4),
                    units="USD-equivalent",
                )
            )
        used: dict[str, ObservedValue] = {}
        for o in self.obs.values():
            if o.value is None or o.freshness is Freshness.STALE:
                continue
            ref = o.source_timestamp or o.provenance.retrieved_at
            if ref is None:
                continue
            expiry = ref + timedelta(seconds=o.tolerance_seconds)
            current = used.get(o.instrument_id)
            if current is None or expiry < (
                current.source_timestamp or current.provenance.retrieved_at or expiry
            ) + timedelta(seconds=current.tolerance_seconds):
                used[o.instrument_id] = o
        for inst, o in sorted(used.items()):
            ref = o.source_timestamp or o.provenance.retrieved_at
            assert ref is not None
            expiry = (ref + timedelta(seconds=o.tolerance_seconds)).replace(microsecond=0)
            deadlines.append(expiry)
            conds.append(
                InvalidationCondition(
                    id=f"inv:{inst}:age",
                    description=f"{inst} {o.field} becomes stale at {iso(expiry)} "
                    f"(tolerance {o.tolerance_seconds:.0f}s)",
                    subject_id=o.id,
                    metric="age",
                    operator="age_exceeds",
                    threshold=o.tolerance_seconds,
                    current=o.age_seconds,
                    units="seconds",
                    deadline=expiry,
                )
            )
        for inst, em in sorted(self.a.event_metrics.items()):
            mid = em.get("yes_mid")
            if mid is not None:
                conds.append(
                    InvalidationCondition(
                        id=f"inv:{inst}:mid_band",
                        description=f"{inst} implied probability moves outside "
                        f"[{max(0, mid - 0.05):.3f}, {min(1, mid + 0.05):.3f}]",
                        subject_id=f"implied_prob_mid:{inst}",
                        metric="implied probability",
                        operator="outside",
                        lower=_r(max(0.0, mid - 0.05), 4),
                        upper=_r(min(1.0, mid + 0.05), 4),
                        current=_r(mid, 4),
                        units="probability",
                    )
                )
            t = self.terms.get(inst)
            if t and t.rules_sha256:
                conds.append(
                    InvalidationCondition(
                        id=f"inv:{inst}:rules",
                        description=f"{inst} published rules change (sha256 {t.rules_sha256[:12]}…)",
                        subject_id=inst,
                        metric="rules_sha256",
                        operator="changes",
                        units=None,
                    )
                )
        for row in (e for g in self.a.comparisons if g.measure == "annualised funding" for e in g.entries):
            if row.value and row.network is not Network.TESTNET:
                conds.append(
                    InvalidationCondition(
                        id=f"inv:{row.instrument_id}:funding_sign",
                        description=f"{row.instrument_id} funding changes sign (now {row.value:+.4f} APR)",
                        subject_id=row.observation_id,
                        metric="funding APR",
                        operator="<" if row.value > 0 else ">",
                        threshold=0.0,
                        current=row.value,
                        units="fraction per year",
                    )
                )
        if self.req.decision_deadline:
            deadlines.append(self.req.decision_deadline)
            conds.append(
                InvalidationCondition(
                    id="inv:decision_deadline",
                    description=f"decision deadline {iso(self.req.decision_deadline)} passes",
                    subject_id="request",
                    metric="time",
                    operator="at_or_after",
                    deadline=self.req.decision_deadline,
                )
            )
        self.a.invalidation = conds
        self.a.valid_until = min(deadlines) if deadlines else None

    # -- evidence verdict ------------------------------------------------------------------------------
    def _verdict(self) -> None:
        fields = self.fields
        satisfied: list[str] = []
        missing: list[str] = []
        weak: list[str] = []
        assets = sorted(
            {o.symbol.asset for o in self.obs.values() if o.symbol.asset and o.kind is not InstrumentKind.DATASET}
        )
        wanted_assets = sorted(set(self.col.extras.get("assets", [])) | set(assets))
        if MarketField.MARKET_CONTEXT in fields:
            got_context = any(
                o.venue in {Venue.COINGECKO, Venue.FEAR_GREED, Venue.DEFILLAMA} and self._usable(o)
                for o in self.obs.values()
            )
            (satisfied if got_context else missing).append(
                "fresh crypto market context" if got_context else "no fresh crypto context"
            )
        if MarketField.FUNDAMENTALS in fields and not set(wanted_assets).intersection(yahoo.US_STOCKS):
            missing.append("Issuer fundamentals require a supported corporate ticker")
        if MarketField.DERIVATIVES in fields and not set(wanted_assets).difference(yahoo.US_SYMBOLS):
            missing.append("Deribit derivatives require a supported crypto asset")
        known_stocks = set(yahoo.US_SYMBOLS) | {
            o.symbol.asset for o in self.obs.values() if o.venue is Venue.YAHOO and o.symbol.asset
        }
        unresolved_assets = {
            i.asset: i.note or f"{i.asset}: unknown or unsupported instrument"
            for i in self.col.instruments.values()
            if i.asset and i.status == "unresolved"
        }
        for asset in wanted_assets:
            is_stock = asset in known_stocks
            for requested, venue, label in [
                (MarketField.FUNDAMENTALS, Venue.EDGAR, "issuer facts"),
                (MarketField.DERIVATIVES, Venue.DERIBIT, "derivatives"),
                (MarketField.HISTORY, Venue.YAHOO, "session history"),
            ]:
                if requested not in fields:
                    continue
                if requested is MarketField.FUNDAMENTALS and asset not in yahoo.US_STOCKS:
                    continue
                if requested is MarketField.DERIVATIVES and is_stock:
                    continue
                if requested is MarketField.HISTORY and not is_stock:
                    venue, label = Venue.HYPERLIQUID, "hourly history"
                valid = any(
                    o.venue is venue
                    and o.symbol.asset == asset
                    and self._usable(o)
                    and (
                        o.field in {"last_session_close", "candle_last_close_1h"}
                        if requested is MarketField.HISTORY
                        else o.field.startswith(("future_mark_", "mark_iv_", "dvol_"))
                        if requested is MarketField.DERIVATIVES
                        else not o.field.startswith("filing_age_")
                    )
                    for o in self.obs.values()
                )
                (satisfied if valid else missing).append(
                    f"{asset} {label} " + ("available" if valid else "unavailable")
                )
            group = next((g for g in self.a.comparisons if g.id == f"cmp:{asset}:price_usd"), None)
            included = [e for e in (group.entries if group else []) if e.included_in_consensus and e.status == "agrees"]
            venues = {e.venue for e in included}
            if fields & {MarketField.PRICE, MarketField.MARK}:
                closed_ref = [
                    e
                    for e in (group.entries if group else [])
                    if e.field == "equity_last_price" and e.value is not None and not e.included_in_consensus
                ]
                if asset in unresolved_assets and not group:
                    missing.append(unresolved_assets[asset])
                elif not included:
                    if closed_ref and not equity_session_open(self.col.as_of):
                        weak.append(f"{asset}: the share-price reference is from a closed equity session")
                    else:
                        missing.append(f"{asset}: no fresh mainnet price that agrees with consensus")
                else:
                    if len(venues) < 2:
                        weak.append(
                            f"{asset}: only one independent mainnet price venue ({', '.join(v.value for v in venues)})"
                        )
                    else:
                        satisfied.append(
                            f"{asset}: {len(included)} agreeing mainnet prices across {len(venues)} venues"
                        )
                    if closed_ref and not equity_session_open(self.col.as_of):
                        weak.append(f"{asset}: the share-price reference is from a closed equity session")
            if MarketField.ORACLE in fields:
                internal = {
                    sid
                    for f in [*self.col.flags, *self.a.flags]
                    if f.kind == "self_referential_index"
                    for sid in f.subject_ids
                }
                refs = [
                    o
                    for o in self.obs.values()
                    if o.symbol.asset == asset
                    and o.field in ("oracle_price", "index_price")
                    and self._usable(o)
                    and o.network is not Network.TESTNET
                ]
                external = [o for o in refs if o.id not in internal]
                if external:
                    satisfied.append(f"{asset}: fresh external mainnet oracle/index price")
                elif refs:
                    weak.append(f"{asset}: only venue-internal index prices (no external oracle or index)")
                else:
                    missing.append(f"{asset}: no fresh mainnet oracle/index price")
            if MarketField.FUNDING in fields:
                fund = [f for f in self.col.funding if f.asset == asset and self._usable(self.obs.get(f.rate_obs_id))]
                main = [f for f in fund if f.network is not Network.TESTNET]
                if main:
                    satisfied.append(f"{asset}: {len(main)} fresh mainnet funding rate(s)")
                elif fund:
                    weak.append(f"{asset}: funding only from testnet venues")
                else:
                    missing.append(f"{asset}: no fresh funding rate")
            if MarketField.VOLATILITY in fields:
                (satisfied if asset in self.a.annual_vol else missing).append(
                    f"{asset}: {'realized volatility computed' if asset in self.a.annual_vol else 'no candle history for volatility'}"
                )
            if fields & {MarketField.ORDER_BOOK, MarketField.LIQUIDITY}:
                books = [
                    b
                    for b in self.col.books
                    if b.instrument_id.startswith(f"{asset}-")
                    and b.bids
                    and b.asks
                    and b.bids[0][0] < b.asks[0][0]
                    and assess(
                        b.source_ts,
                        b.payload.retrieved_at,
                        self.col.as_of,
                        self.col.request.freshness.tolerance(MarketField.ORDER_BOOK),
                    ).freshness
                    is Freshness.FRESH
                ]
                (satisfied if books else missing).append(
                    f"{asset}: {len(books)} two-sided order book(s)" if books else f"{asset}: no two-sided order book"
                )
        if MarketField.ODDS in fields and wanted_assets:
            quoted = [
                i
                for i, em in self.a.event_metrics.items()
                if em.get("yes_mid") is not None
                and self._usable(
                    self.obs.get(self.col.contracts[i].yes_ask_id or "")
                    or self.obs.get(self.col.contracts[i].yes_bid_id or "")
                )
            ]
            (satisfied if quoted else missing).append(
                f"{len(quoted)} event contract(s) with fresh quotes"
                if quoted
                else "no event contract with fresh quotes"
            )
        if MarketField.SETTLEMENT_RULES in fields and self.col.contracts:
            complete = [t for t in self.terms.values() if t.settlement_source and t.settlement_time]
            if len(complete) == len(self.terms) and complete:
                satisfied.append(f"settlement source and time established for all {len(complete)} contracts")
            elif complete:
                weak.append(
                    f"settlement terms incomplete for {len(self.terms) - len(complete)} of {len(self.terms)} contracts"
                )
            else:
                missing.append("no contract has an established settlement source and time")
        if MarketField.AGENT_INSIGHTS in fields:
            agents = [o for o in self.obs.values() if o.kind is InstrumentKind.AGENT and o.value is not None]
            (satisfied if agents else missing).append(
                "agent insight metrics present" if agents else "no agent insights"
            )
        if (
            not wanted_assets
            and MarketField.MARKET_CONTEXT not in fields
            and not any(o.kind is InstrumentKind.AGENT for o in self.obs.values())
        ):
            missing.append("no instrument could be resolved from the request")
        sufficient = not missing
        summary = (
            f"{'Sufficient' if sufficient else 'Insufficient'} evidence: {len(satisfied)} requirement(s) met, "
            f"{len(weak)} weak, {len(missing)} missing"
        )
        self.a.evidence = EvidenceVerdict(
            sufficient=sufficient, summary=summary, satisfied=satisfied, missing=missing, weak=weak
        )
