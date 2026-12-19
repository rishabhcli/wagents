"""PositionForge request/response contract, version ``positionforge.v1``.

The request describes the buyer's own thesis (instruments, views with source and timestamp),
capital, risk limits, execution mode and trading rules. The response is a complete paper
portfolio: allocation, exact orders, fills, settlement ledger, risk metrics, hedge verdicts,
triggers, attribution and every assumption used, each number carrying provenance or a formula.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Final, Literal

from pydantic import Field, field_validator, model_validator
from snowbank_core.hashing import content_hash
from snowbank_core.schemas import (
    DataStatus,
    Narrative,
    Notice,
    Probability,
    Provenance,
    ResultStatus,
    RunMetadata,
    SourceReport,
    StrictModel,
)
from snowbank_core.timeutil import ensure_utc

SCHEMA_VERSION: Final = "positionforge.v1"


# =============================================================================================
# enums
# =============================================================================================
class Venue(StrEnum):
    RIVERBIT_TESTNET = "riverbit_testnet"  # perpetuals; public testnet data; orders simulated
    EX1024_TESTNET = "1024ex_testnet"  # perps + event contracts; testnet orders with an HMAC key
    EX1024_MAINNET = "1024ex_mainnet"  # read-only data; paper simulation only
    KALSHI = "kalshi"  # read-only data; paper simulation only
    POLYMARKET = "polymarket"  # read-only data; paper simulation only
    HYPERLIQUID = "hyperliquid"  # paper perpetuals against the public mainnet book
    COINBASE = "coinbase"
    KRAKEN = "kraken"
    YAHOO = "yahoo"
    DERIBIT = "deribit"
    BINANCE = "binance"  # reference prices only, never traded


class InstrumentKind(StrEnum):
    PERPETUAL = "perpetual"  # linear payoff, funding, marked continuously
    BINARY = "binary"  # pays a fixed amount per contract if its outcome occurs, else 0
    REFERENCE = "reference"  # reference price series (e.g. Binance spot); never traded


class Side(StrEnum):
    LONG = "long"  # perps
    SHORT = "short"  # perps
    YES = "yes"  # binaries: buy YES contracts
    NO = "no"  # binaries: buy NO contracts


class ExecutionModeLabel(StrEnum):
    PAPER = "paper"  # simulated fill against the observed order book
    TESTNET = "testnet"  # submitted to the 1024EX testnet with a configured HMAC key
    PLAN_ONLY = "plan_only"  # orders built but not submitted (execution.submit = false or rejected run)


class HedgeVerdict(StrEnum):
    VALID = "valid"  # same event, same settlement source, same window: offsets are real
    PROXY = "proxy"  # same underlying, different index/source; basis risk is quantified, not netted away
    PARTIAL_WINDOW = "partial_window"  # covers only part of the holding period
    INVALID = "invalid"  # different event/underlying/window: the legs do not offset
    AMBIGUOUS = "ambiguous"  # terms could not be established; rejected rather than assumed


# =============================================================================================
# request
# =============================================================================================
class ContractTermsInput(StrictModel):
    """Settlement terms supplied by the buyer (used when venue metadata is missing or to pin terms)."""

    underlying: str | None = Field(default=None, description="e.g. BTC")
    reference_index: str | None = Field(
        default=None, description="Exact index/price series, e.g. 'CF Benchmarks BRTI', 'Binance BTC/USDT 1m close'"
    )
    comparator: Literal["above", "above_or_equal", "below", "below_or_equal", "between"] | None = None
    strike: float | None = Field(default=None, gt=0)
    strike_upper: float | None = Field(default=None, gt=0)
    settlement_time: datetime | None = None
    averaging_window_seconds: int | None = Field(default=None, ge=0, le=86_400)
    payout_per_contract: float = Field(default=1.0, gt=0, le=1000)

    @field_validator("settlement_time")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return ensure_utc(v) if v is not None else None


def _norm_instrument_id(v: object) -> object:
    """Lower-case model-written labels ('ETH' -> 'eth') so they match the id pattern consistently."""
    if not isinstance(v, str):
        return v
    import re

    out = re.sub(r"[^a-z0-9_\-]+", "-", v.strip().lower()).strip("-_")
    return out[:40] or v


class InstrumentRef(StrictModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_\-]{0,39}$", description="Your label for this instrument")

    @field_validator("id", mode="before")
    @classmethod
    def _norm_id(cls, v: object) -> object:
        return _norm_instrument_id(v)
    venue: Venue
    symbol: str = Field(
        min_length=1,
        max_length=160,
        description=(
            "Riverbit coin ('BTC'), 1024EX perp ('BTC-USDC') or prediction market id/slug, Kalshi market "
            "ticker, Polymarket market slug or id, Binance symbol ('BTCUSDT')"
        ),
    )
    kind: InstrumentKind | None = Field(default=None, description="Inferred from venue/symbol when omitted")
    allowed_sides: list[Side] | None = Field(
        default=None, description="Restrict the optimizer (e.g. ['no'] or ['long']); default: any side"
    )
    terms: ContractTermsInput | None = Field(default=None, description="Buyer-supplied settlement terms")
    tradable: bool = Field(default=True, description="False = reference only (scenarios, no orders)")


class ProbabilityView(StrictModel):
    """The buyer's probability that a binary instrument resolves YES."""

    instrument_id: str

    @field_validator("instrument_id", mode="before")
    @classmethod
    def _norm_ref(cls, v: object) -> object:
        return _norm_instrument_id(v)

    probability: Probability
    source: str = Field(min_length=1, max_length=200, description="Who or what produced the view")
    as_of: datetime = Field(description="When the view was formed")
    note: str | None = Field(default=None, max_length=500)

    @field_validator("as_of")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return ensure_utc(v)


class PriceAnchor(StrictModel):
    price: float = Field(gt=0)
    probability_above: Probability = Field(description="P(underlying >= price at the horizon)")


class PriceView(StrictModel):
    """The buyer's view on an underlying at the horizon (drives perps and binaries that reference it)."""

    underlying: str = Field(min_length=1, max_length=20, description="e.g. BTC")
    expected_return: float | None = Field(
        default=None, ge=-0.9, le=5.0, description="Mean simple return to the horizon, e.g. 0.02 = +2%"
    )
    volatility_annualized: float | None = Field(
        default=None, gt=0, le=5.0, description="Annualised vol; default = observed realised vol"
    )
    anchors: list[PriceAnchor] = Field(default_factory=list, max_length=8)
    source: str = Field(min_length=1, max_length=200)
    as_of: datetime

    @field_validator("as_of")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return ensure_utc(v)


class RiskLimits(StrictModel):
    max_drawdown_pct: float = Field(gt=0, le=1, description="Max tolerated peak-to-trough loss, fraction of capital")
    max_position_pct: float = Field(
        default=0.25, gt=0, le=1, description="Per position: perp notional or binary premium, fraction of capital"
    )
    max_loss_per_position_pct: float | None = Field(
        default=None, gt=0, le=1, description="Per position worst-case loss budget, fraction of capital"
    )
    max_concentration_pct: float = Field(
        default=0.6, gt=0, le=5, description="Gross exposure per underlying/event cluster, fraction of capital"
    )
    max_gross_leverage: float = Field(default=2.0, gt=0, le=20, description="Gross notional / capital")
    kelly_fraction: float = Field(default=0.25, gt=0, le=1, description="Fraction of full Kelly allowed per position")
    cvar_confidence: float = Field(default=0.95, ge=0.8, le=0.995)
    risk_aversion: float = Field(default=3.0, gt=0, le=50, description="CARA coefficient per unit of capital")


class Horizon(StrictModel):
    horizon_end: datetime = Field(description="Positions are evaluated and, by default, closed at this time")
    decision_deadline: datetime | None = Field(default=None, description="No orders may be placed after this time")

    @field_validator("horizon_end", "decision_deadline")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return ensure_utc(v) if v is not None else None


class HedgeSpec(StrictModel):
    primary: str = Field(description="Instrument id of the exposure being hedged")
    hedge: str = Field(description="Instrument id of the hedge leg")
    relation: Literal["protective", "offset_same_event"] = Field(
        default="protective",
        description="protective: hedge pays when the primary loses; offset_same_event: opposite sides of one event",
    )
    ratio: float | None = Field(
        default=None, gt=0, le=1000, description="Hedge units per primary unit; default = minimum-variance ratio"
    )
    required: bool = Field(default=True, description="Reject the portfolio if this hedge is not valid")


class TradingRules(StrictModel):
    stop_loss_pct: float | None = Field(
        default=None, gt=0, le=1, description="Perp exit when the position loses this fraction of its notional"
    )
    take_profit_pct: float | None = Field(default=None, gt=0, le=10)
    time_stop: datetime | None = Field(default=None, description="Close everything by this time (default horizon_end)")
    min_edge_bps: float = Field(default=0.0, ge=0, le=5000, description="Minimum expected edge after costs to enter")
    rebalance_drift_pct: float = Field(
        default=0.25, gt=0, le=10, description="Rebalance when a position's risk weight drifts this much (relative)"
    )
    rebalance_price_move_pct: float = Field(default=0.02, gt=0, le=1)
    hedges: list[HedgeSpec] = Field(default_factory=list, max_length=8)
    constraints_text: str | None = Field(
        default=None, max_length=2000, description="Natural-language constraints parsed by the model (stricter wins)"
    )

    @field_validator("time_stop")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return ensure_utc(v) if v is not None else None


class FeeAssumption(StrictModel):
    taker_bps: float = Field(ge=0, le=500)
    maker_bps: float | None = Field(default=None, ge=-50, le=500)


class CostAssumptions(StrictModel):
    fees: dict[Venue, FeeAssumption] = Field(
        default_factory=dict, description="Override venue fee models (default: venue schedules or documented defaults)"
    )
    funding_rate_per_interval: dict[str, float] = Field(
        default_factory=dict, description="Override funding by instrument id (default: observed current rate persists)"
    )
    slippage_model: Literal["observed_book", "fixed_bps"] = "observed_book"
    fixed_slippage_bps: float = Field(default=10.0, ge=0, le=1000)
    max_slippage_bps: float = Field(default=75.0, gt=0, le=5000, description="Liquidity cap: worst acceptable fill")
    max_book_participation: float = Field(
        default=0.25, gt=0, le=1, description="Max fraction of visible depth (within the slippage cap) to take"
    )
    source_basis_vol_bps: float = Field(
        default=6.0, ge=0, le=500, description="Std-dev of differences between price indices at a settlement instant"
    )


class ExecutionSpec(StrictModel):
    mode: str = Field(default="paper", description="'paper' or 'testnet'. Anything else is refused.")
    submit: bool = Field(default=True, description="False = build and validate orders without submitting")
    allow_paper_fallback: bool = Field(
        default=False, description="In testnet mode without credentials, simulate on paper instead of refusing"
    )
    order_style: Literal["limit", "market"] = "limit"
    limit_offset_bps: float = Field(default=10.0, ge=0, le=500, description="Limit price beyond the touch")
    time_in_force: Literal["IOC", "GTC"] = "IOC"
    max_quote_age_seconds: float = Field(
        default=900.0, gt=0, le=86_400, description="Books older than this (vs as_of) are not traded"
    )
    leverage: int = Field(default=2, ge=1, le=20, description="Leverage sent with testnet perp orders")
    approved_plan: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        description=(
            "Chat review: metadata.input_sha256 of the plan-only run the buyer approved. Recorded in the ledger. "
            "It never widens the allowed modes; it only lets a chat re-run of that exact plan submit once."
        ),
    )


class ShareRange(StrictModel):
    """Reported USD share extremes from one dated Glasser quote in a MarketGrid check."""

    asset: str = Field(min_length=1, max_length=20)
    low: float = Field(gt=0, allow_inf_nan=False)
    high: float = Field(gt=0, allow_inf_nan=False)
    as_of: datetime
    data_status: Literal["fixture", "cached", "live"]

    @model_validator(mode="after")
    def _validate_range(self) -> ShareRange:
        if self.low > self.high or self.as_of.tzinfo is None:
            raise ValueError("need an ordered range and a timestamp with timezone")
        return self


class PretradeCheck(StrictModel):
    """A pre-trade check run before this request (e.g. a MarketGrid feed and settlement check).

    Checks never change sizes or prices. They are reported as notices on the response so the buyer
    sees them on the review and in the report.
    """

    source: str = Field(min_length=1, max_length=60, description="Who ran the check, e.g. 'MarketGrid'")
    severity: Literal["info", "warning", "critical"]
    message: str = Field(min_length=1, max_length=300)
    instrument_ids: list[str] = Field(default_factory=list, max_length=12)
    reference: str | None = Field(default=None, max_length=80, description="e.g. the checker's request id")
    share_range: ShareRange | None = Field(default=None, exclude_if=lambda value: value is None)


class FixedPosition(StrictModel):
    """A position the buyer wants evaluated as-is instead of optimised."""

    instrument_id: str

    @field_validator("instrument_id", mode="before")
    @classmethod
    def _norm_ref(cls, v: object) -> object:
        return _norm_instrument_id(v)

    side: Side
    size: float = Field(gt=0, description="Perps: base units (e.g. BTC); binaries: contracts")


class PositionForgeRequest(StrictModel):
    schema_version: Literal["positionforge.v1"] = SCHEMA_VERSION
    portfolio_name: str = Field(min_length=1, max_length=120)
    capital: float = Field(gt=0, le=100_000_000)
    currency: Literal["USD", "USDC", "USDT"] = "USD"
    instruments: list[InstrumentRef] = Field(min_length=1, max_length=12)
    probability_views: list[ProbabilityView] = Field(default_factory=list, max_length=12)
    price_views: list[PriceView] = Field(default_factory=list, max_length=6)
    limits: RiskLimits
    allowed_venues: list[Venue] | None = Field(default=None, description="Default: the venues of the instruments")
    execution: ExecutionSpec = Field(default_factory=ExecutionSpec)
    horizon: Horizon
    rules: TradingRules = Field(default_factory=TradingRules)
    costs: CostAssumptions = Field(default_factory=CostAssumptions)
    fixed_positions: list[FixedPosition] | None = Field(
        default=None, description="Evaluate these exact positions instead of optimising"
    )
    scenario_count: int = Field(default=4000, ge=500, le=20000)
    as_of: datetime | None = Field(default=None, description="Analysis clock; default now")
    rng_seed: int | None = Field(default=None, ge=0, le=2**32 - 1)
    pretrade_checks: list[PretradeCheck] = Field(
        default_factory=list, max_length=12, description="Checks run before this request; reported as notices"
    )

    @field_validator("as_of")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return ensure_utc(v) if v is not None else None

    @model_validator(mode="after")
    def _unique_ids(self) -> PositionForgeRequest:
        ids = [i.id for i in self.instruments]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"instrument ids must be unique; duplicated: {', '.join(dupes)}")
        return self


def request_sha256(request: PositionForgeRequest) -> str:
    """Content hash of a request (seeds, portfolio ids, testnet recordings and the ledger all key on it).

    Optional fields added after the first release are left out while they hold their defaults, so a
    request that does not use them hashes exactly as it always did.
    """
    dumped = request.model_dump(mode="json")
    if not dumped.get("pretrade_checks"):
        dumped.pop("pretrade_checks", None)
    if dumped["execution"].get("approved_plan") is None:
        dumped["execution"].pop("approved_plan", None)
    return content_hash(dumped)


def plan_sha256(request: PositionForgeRequest) -> str:
    """Hash of the plan-only form of a request: what a chat review shows and ``approved_plan`` names."""
    ex = request.execution.model_copy(update={"submit": False, "approved_plan": None})
    return request_sha256(request.model_copy(update={"execution": ex}))


# =============================================================================================
# response building blocks
# =============================================================================================
class Observed(StrictModel):
    """An observed number with its provenance."""

    value: float
    units: str
    provenance: Provenance


class BookLevel(StrictModel):
    price: float
    size: float


class OrderBookView(StrictModel):
    """Normalised book for one tradable side. Binary prices are per contract (0..payout)."""

    side_label: str = Field(description="e.g. 'perp', 'yes', 'no'")
    bids: list[BookLevel]
    asks: list[BookLevel]
    source_timestamp: datetime | None = None
    provenance: Provenance
    derived_from: str | None = Field(default=None, description="e.g. 'yes asks derived from no bids (1 - price)'")


class TermQuote(StrictModel):
    field: str
    quote: str
    verified: bool = Field(description="True when the quote occurs verbatim in the venue rule text")


class ContractTerms(StrictModel):
    underlying: str | None = None
    reference_index: str | None = None
    settlement_source: str | None = None
    comparator: Literal["above", "above_or_equal", "below", "below_or_equal", "between", "event", "other"] | None = None
    strike: float | None = None
    strike_upper: float | None = None
    settlement_time: datetime | None = None
    averaging_window_seconds: int | None = None
    resolution_mechanism: str | None = None
    payout_per_contract: float = 1.0
    early_close_possible: bool | None = None
    ambiguities: list[str] = Field(default_factory=list)
    quotes: list[TermQuote] = Field(default_factory=list)
    terms_source: Literal[
        "structured_fields", "model_extraction", "structured+model", "user_override", "venue_reference"
    ]
    inference_source: str | None = Field(
        default=None, description="live/cached/fixture/unavailable for model extraction"
    )


class FeeModel(StrictModel):
    kind: Literal["bps_of_notional", "kalshi_quadratic", "polymarket_schedule", "none"]
    taker_bps: float | None = None
    rate: float | None = None
    exponent: float | None = None
    source: Literal["observed", "request", "default_assumption"]
    note: str


class InstrumentSnapshot(StrictModel):
    id: str
    venue: Venue
    symbol: str
    kind: InstrumentKind
    display_name: str
    underlying: str | None
    status: str
    tradable: bool
    reference_price: Observed | None = Field(default=None, description="Mark (perps) or YES mid (binaries)")
    oracle_price: Observed | None = None
    funding_rate: Observed | None = Field(default=None, description="Per funding interval, fraction of notional")
    funding_interval_hours: float | None = None
    open_interest: Observed | None = None
    volume_24h: Observed | None = None
    books: list[OrderBookView] = Field(default_factory=list)
    tick_size: float | None = None
    lot_size: float | None = None
    min_size: float | None = None
    min_notional: float | None = None
    max_leverage: float | None = None
    terms: ContractTerms | None = None
    fee_model: FeeModel
    data_status: DataStatus
    issues: list[str] = Field(default_factory=list)


class UnderlyingModel(StrictModel):
    underlying: str
    spot: Observed
    volatility_annualized: float
    volatility_source: Literal["observed_realized", "request", "default"]
    realized_vol_window: str | None = None
    drift_annualized_posterior: float = Field(description="Implied by the view-weighted scenarios")
    expected_return_to_time_stop: float = Field(description="E_q[S_T / S_0 - 1] at the time stop")
    views_applied: list[str] = Field(default_factory=list)


class ViewResidual(StrictModel):
    view: str
    target: float
    achieved: float
    prior: float


class ScenarioModel(StrictModel):
    method: str
    scenario_count: int
    steps: int
    rng_seed: int
    underlyings: list[UnderlyingModel]
    independent_events: list[str] = Field(default_factory=list)
    view_residuals: list[ViewResidual] = Field(default_factory=list)
    effective_sample_size: float
    entropy_pooling_converged: bool
    equations: list[str] = Field(default_factory=list)


class ResolvedView(StrictModel):
    instrument_id: str
    user_probability: float | None
    user_source: str | None
    user_as_of: datetime | None
    model_probability: float | None = Field(description="P(YES) under the view-weighted scenario matrix")
    market_yes_bid: float | None
    market_yes_ask: float | None
    market_implied_mid: float | None
    edge_yes_after_costs: float | None = Field(description="Per contract, model prob - ask - fee")
    edge_no_after_costs: float | None
    view_age_hours: float | None


class AllocationLine(StrictModel):
    instrument_id: str
    venue: Venue
    kind: InstrumentKind
    side: Side | None
    size: float = Field(description="Perps: base units; binaries: contracts")
    entry_price_estimate: float | None = Field(description="Book-walk average price incl. slippage")
    notional: float = Field(description="Perps: |size| x entry; binaries: premium paid")
    weight_of_capital: float
    margin_required: float
    expected_pnl: float
    worst_case_pnl: float
    max_loss_bound: float = Field(description="Analytic bound: binary premium + fees; perp stop or stress loss")
    kelly_full_fraction: float | None
    kelly_cap_fraction: float | None
    caps: dict[str, float] = Field(default_factory=dict, description="Size caps considered (units)")
    binding_constraints: list[str] = Field(default_factory=list)
    fees_estimate: float
    funding_estimate: float
    slippage_estimate: float
    rationale_codes: list[str] = Field(default_factory=list)


class DistributionStats(StrictModel):
    expected: float
    median: float
    p05: float
    p95: float
    worst_case: float
    best_case: float
    cvar: float = Field(description="Expected loss in the worst (1 - confidence) tail, as a P&L (negative = loss)")
    probability_of_loss: float


class PortfolioMetrics(StrictModel):
    capital: float
    pnl: DistributionStats
    max_loss_bound: float
    drawdown_p95: float = Field(description="95th percentile of path max drawdown, currency units")
    drawdown_limit: float
    expected_max_drawdown: float
    certainty_equivalent: float = Field(description="CARA certainty equivalent of horizon P&L")
    expected_utility_gain: float = Field(description="CE of the portfolio minus CE of holding cash (0)")
    gross_exposure: float
    net_exposure_by_underlying: dict[str, float]
    concentration_by_cluster: dict[str, float] = Field(description="Gross exposure / capital per underlying or event")
    concentration_by_venue: dict[str, float]
    capital_used: float = Field(description="Premiums + margin")
    costs_total: float
    scale_factor: float = Field(description="Uniform scale applied to meet portfolio risk limits (1 = not binding)")
    binding_limits: list[str]


class HedgeTermCompare(StrictModel):
    attribute: str
    primary: str | None
    hedge: str | None
    match: bool | None


class HedgeAssessment(StrictModel):
    primary: str
    hedge: str
    relation: str
    verdict: HedgeVerdict
    reasons: list[str]
    comparisons: list[HedgeTermCompare]
    ratio: float | None = Field(description="Hedge units per primary unit used")
    ratio_method: str | None
    unhedged_pnl_p05: float | None = None
    hedged_pnl_p05: float | None = None
    basis_risk_note: str | None = None
    accepted: bool


class PaperOrder(StrictModel):
    client_order_id: str
    instrument_id: str
    venue: Venue
    venue_symbol: str
    side: Side
    action: Literal["buy", "sell"]
    order_type: Literal["limit", "market"]
    limit_price: float | None
    size: float
    time_in_force: str
    reduce_only: bool = False
    execution_mode: ExecutionModeLabel
    status: Literal["planned", "submitted", "filled", "partially_filled", "cancelled", "rejected"]
    reject_reason: str | None = None
    venue_order_id: str | None = None
    created_at: datetime
    wire_payload: dict[str, object] | None = Field(
        default=None, description="Exact venue request body (testnet) or the simulated equivalent"
    )
    submission: Literal["simulated", "sent", "replayed", "not_sent"] | None = Field(
        default=None,
        description="simulated = paper fill; sent = signed and sent to the 1024EX testnet; replayed = the recorded "
        "testnet reply replayed in fixture mode (nothing sent); not_sent = refused before sending",
    )
    venue_response: dict[str, object] | None = Field(
        default=None, description="The 1024EX testnet reply (live, or replayed from its recording)"
    )


class FillRecord(StrictModel):
    fill_id: str
    client_order_id: str
    instrument_id: str
    venue: Venue
    side: Side
    price: float
    size: float
    notional: float
    fee: float
    slippage_cost: float = Field(description="Cost vs the book mid at fill time")
    liquidity: Literal["taker", "maker"]
    execution_mode: ExecutionModeLabel
    filled_at: datetime
    book_status: DataStatus = Field(description="Status of the book the fill was simulated against")
    book_retrieved_at: datetime | None


class SettlementRecord(StrictModel):
    instrument_id: str
    status: Literal["pending", "settled", "unknown"]
    settlement_time: datetime | None
    outcome: str | None
    payout_per_contract: float | None
    contracts: float
    amount: float | None
    source: str
    execution_mode: ExecutionModeLabel


class PositionState(StrictModel):
    instrument_id: str
    side: Side
    size: float
    avg_entry_price: float
    mark_price: float | None
    unrealized_pnl: float | None
    realized_pnl: float
    fees_paid: float
    funding_paid: float
    execution_mode: ExecutionModeLabel


class PnLSummary(StrictModel):
    as_of: datetime
    realized_pnl: float
    unrealized_pnl: float
    fees_paid: float
    funding_paid: float
    cash: float
    equity: float
    note: str


class AttributionLine(StrictModel):
    instrument_id: str
    price_pnl: float
    funding_pnl: float
    fees: float
    slippage: float
    settlement_pnl: float
    total: float
    basis: Literal["expected_at_horizon", "realized_to_date"]


class Trigger(StrictModel):
    id: str
    kind: Literal[
        "entry", "stop_loss", "take_profit", "time_stop", "rebalance", "hedge_expiry", "settlement", "deadline"
    ]
    instrument_id: str | None
    condition: str = Field(description="Machine-checkable condition, e.g. 'mark <= 43980.5'")
    level: float | None = None
    at_time: datetime | None = None
    action: str


class Assumption(StrictModel):
    name: str
    value: str
    source: Literal["observed", "request", "parsed_constraint", "default_assumption", "derived"]
    detail: str | None = None


class NotTraded(StrictModel):
    key: str = Field(description="Instrument id or hedge group (primary+hedge)")
    reason: str


class LedgerRef(StrictModel):
    portfolio_id: str
    path: str | None = Field(description="Ledger file relative to SNOWBANK_HOME")
    events_written: int
    head_hash: str | None


class PositionForgeResponse(StrictModel):
    schema_version: Literal["positionforge.v1"] = SCHEMA_VERSION
    status: ResultStatus
    decision: Literal["positions", "no_position", "rejected"]
    execution_mode: ExecutionModeLabel = Field(description="Overall mode; every order and fill also carries its own")
    execution_notice: str
    portfolio_id: str
    portfolio_name: str
    capital: float
    currency: str
    instruments: list[InstrumentSnapshot]
    views: list[ResolvedView]
    scenario_model: ScenarioModel | None
    allocation: list[AllocationLine]
    metrics: PortfolioMetrics | None
    hedges: list[HedgeAssessment]
    orders: list[PaperOrder]
    fills: list[FillRecord]
    settlements: list[SettlementRecord]
    positions: list[PositionState]
    results: PnLSummary | None
    attribution: list[AttributionLine]
    triggers: list[Trigger]
    assumptions: list[Assumption]
    rejection_reasons: list[str] = Field(default_factory=list)
    not_traded: list[NotTraded] = Field(
        default_factory=list, description="Why each untraded instrument/group was skipped"
    )
    ledger: LedgerRef | None
    narrative: Narrative
    notices: list[Notice]
    sources: list[SourceReport]
    metadata: RunMetadata
