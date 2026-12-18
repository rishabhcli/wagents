"""Shared builders for PositionForge tests.

Builders construct in-memory snapshots and scenario sets for isolated unit tests (no network, no
model). End-to-end tests replay the recorded fixtures under ``fixtures/`` instead.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from positionforge.scenarios import ScenarioSet, UnderlyingSpec, build_grid, simulate
from positionforge.schemas import (
    BookLevel,
    ContractTerms,
    FeeModel,
    InstrumentKind,
    InstrumentSnapshot,
    Observed,
    OrderBookView,
    Venue,
)
from snowbank_core.schemas import DataStatus, Provenance

AS_OF = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
PACKAGE_ROOT = Path(__file__).resolve().parents[1]


class Builders:
    as_of = AS_OF

    @staticmethod
    def prov(source: str = "test", status: DataStatus = DataStatus.LIVE, at: datetime = AS_OF) -> Provenance:
        return Provenance(source=source, endpoint=f"https://{source}.example/test", data_status=status, retrieved_at=at)

    @staticmethod
    def levels(rows: list[tuple[float, float]]) -> list[BookLevel]:
        return [BookLevel(price=p, size=s) for p, s in rows]

    @classmethod
    def book(
        cls,
        label: str,
        bids: list[tuple[float, float]],
        asks: list[tuple[float, float]],
        *,
        at: datetime = AS_OF,
        status: DataStatus = DataStatus.LIVE,
    ) -> OrderBookView:
        return OrderBookView(
            side_label=label,
            bids=cls.levels(bids),
            asks=cls.levels(asks),
            source_timestamp=at,
            provenance=cls.prov(status=status, at=at),
        )

    @classmethod
    def perp(
        cls,
        iid: str = "btc_perp",
        *,
        venue: Venue = Venue.RIVERBIT_TESTNET,
        mid: float = 100_000.0,
        half_spread: float = 5.0,
        level_size: float = 0.5,
        n_levels: int = 10,
        step: float = 10.0,
        funding: float = 0.0,
        funding_hours: float = 1.0,
        fee_bps: float = 4.5,
        at: datetime = AS_OF,
        status: DataStatus = DataStatus.LIVE,
    ) -> InstrumentSnapshot:
        bids = [(mid - half_spread - i * step, level_size) for i in range(n_levels)]
        asks = [(mid + half_spread + i * step, level_size) for i in range(n_levels)]
        return InstrumentSnapshot(
            id=iid,
            venue=venue,
            symbol="BTC",
            kind=InstrumentKind.PERPETUAL,
            display_name="BTC perpetual (test)",
            underlying="BTC",
            status="active",
            tradable=True,
            reference_price=Observed(value=mid, units="USD", provenance=cls.prov(status=status, at=at)),
            funding_rate=Observed(value=funding, units="fraction", provenance=cls.prov(status=status, at=at)),
            funding_interval_hours=funding_hours,
            books=[cls.book("perp", bids, asks, at=at, status=status)],
            tick_size=1.0,
            lot_size=0.00001,
            min_size=0.00001,
            min_notional=10.0,
            max_leverage=40.0,
            terms=ContractTerms(underlying="BTC", reference_index="Riverbit oracle", terms_source="venue_reference"),
            fee_model=FeeModel(kind="bps_of_notional", taker_bps=fee_bps, source="default_assumption", note="test"),
            data_status=status,
        )

    @classmethod
    def binary(
        cls,
        iid: str = "btc_binary",
        *,
        venue: Venue = Venue.KALSHI,
        yes_bid: float = 0.47,
        yes_ask: float = 0.48,
        size: float = 500.0,
        terms: ContractTerms | None = None,
        fee: FeeModel | None = None,
        at: datetime = AS_OF,
        status: DataStatus = DataStatus.LIVE,
    ) -> InstrumentSnapshot:
        yes = cls.book(
            "yes",
            [(yes_bid, size), (round(yes_bid - 0.01, 4), size)],
            [(yes_ask, size), (round(yes_ask + 0.01, 4), size)],
            at=at,
            status=status,
        )
        no = cls.book(
            "no",
            [(round(1 - yes_ask, 4), size), (round(1 - yes_ask - 0.01, 4), size)],
            [(round(1 - yes_bid, 4), size), (round(1 - yes_bid + 0.01, 4), size)],
            at=at,
            status=status,
        )
        return InstrumentSnapshot(
            id=iid,
            venue=venue,
            symbol=iid.upper(),
            kind=InstrumentKind.BINARY,
            display_name="test binary",
            underlying=terms.underlying if terms else None,
            status="active",
            tradable=True,
            reference_price=Observed(value=(yes_bid + yes_ask) / 2, units="probability", provenance=cls.prov(at=at)),
            books=[yes, no],
            tick_size=0.01,
            lot_size=1.0,
            min_size=1.0,
            terms=terms,
            fee_model=fee or FeeModel(kind="kalshi_quadratic", rate=0.07, source="observed", note="test"),
            data_status=status,
        )

    @staticmethod
    def terms(
        *,
        strike: float = 100_000.0,
        when: datetime | None = None,
        index: str = "CF Benchmarks BRTI",
        comparator: str = "above",
        window: int | None = 60,
        underlying: str = "BTC",
    ) -> ContractTerms:
        return ContractTerms(
            underlying=underlying,
            reference_index=index,
            settlement_source=index,
            comparator=comparator,  # type: ignore[arg-type]
            strike=strike,
            settlement_time=when or AS_OF + timedelta(hours=10),
            averaging_window_seconds=window,
            terms_source="structured_fields",
        )

    @staticmethod
    def scenarios(
        *,
        spot: float = 100_000.0,
        sigma: float = 0.5,
        hours: float = 10.0,
        n: int = 4000,
        seed: int = 7,
        mu: float = 0.0,
        events: dict[str, float] | None = None,
        extra: list[datetime] | None = None,
    ) -> ScenarioSet:
        end = AS_OF + timedelta(hours=hours)
        grid = build_grid(AS_OF, end, [end, *(extra or [])])
        spec = UnderlyingSpec(name="BTC", spot=spot, sigma=sigma, mu_prior=mu, vol_source="request")
        return simulate(
            as_of=AS_OF,
            grid=grid,
            specs={"BTC": spec},
            correlation=None,
            events=events or {},
            n=n,
            seed=seed,
            basis_vol=0.0006,
            eval_index=len(grid) - 1,
        )

    @staticmethod
    def weights(n: int) -> np.ndarray:
        return np.full(n, 1.0 / n)

    @staticmethod
    def request(**overrides: Any) -> dict[str, Any]:
        """A minimal valid request payload (dict) that tests modify."""
        payload: dict[str, Any] = {
            "schema_version": "positionforge.v1",
            "portfolio_name": "test portfolio",
            "capital": 10_000,
            "instruments": [
                {"id": "btc_perp", "venue": "riverbit_testnet", "symbol": "BTC", "allowed_sides": ["long"]},
                {"id": "btc_reference", "venue": "binance", "symbol": "BTCUSDT", "tradable": False},
            ],
            "price_views": [
                {"underlying": "BTC", "expected_return": 0.01, "source": "test view", "as_of": "2026-12-18T11:00:00Z"}
            ],
            "limits": {"max_drawdown_pct": 0.08},
            "horizon": {"horizon_end": "2026-12-18T22:00:00Z"},
            "as_of": "2026-12-18T12:00:00Z",
        }
        payload.update(overrides)
        return payload


@pytest.fixture
def mk() -> type[Builders]:
    return Builders
