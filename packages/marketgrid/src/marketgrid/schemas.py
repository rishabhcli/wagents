"""MarketGrid request and response contract (``marketgrid.v1``).

Every observed number in a response is an :class:`ObservedValue` with full provenance. Every
computed number is a :class:`DerivedMetric` that names its formula and input ids.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, field_validator, model_validator
from snowbank_core.schemas import (
    DataStatus,
    Freshness,
    InferenceSource,
    Narrative,
    Notice,
    Provenance,
    ResultStatus,
    RunMetadata,
    SourceReport,
    StrictModel,
)
from snowbank_core.timeutil import ensure_utc

SCHEMA_VERSION: Literal["marketgrid.v1"] = "marketgrid.v1"


class Venue(StrEnum):
    RIVERBIT = "riverbit"
    EX1024 = "1024ex"
    KALSHI = "kalshi"
    POLYMARKET = "polymarket"
    BINANCE = "binance"
    OKX = "okx"
    CHAINLINK = "chainlink"
    AGENTVERSE = "agentverse"
    GLASSER = "glasser"
    HYPERLIQUID = "hyperliquid"
    COINBASE = "coinbase"
    KRAKEN = "kraken"
    DERIBIT = "deribit"
    YAHOO = "yahoo"
    EDGAR = "sec_edgar"
    COINGECKO = "coingecko"
    DEFILLAMA = "defillama"
    FEAR_GREED = "fear_greed"


class InstrumentKind(StrEnum):
    PERPETUAL = "perpetual"
    SPOT = "spot"
    EVENT_CONTRACT = "event_contract"
    ORACLE = "oracle"
    INDEX = "index"
    AGENT = "agent"
    DATASET = "dataset"


class Network(StrEnum):
    MAINNET = "mainnet"
    TESTNET = "testnet"


class MarketField(StrEnum):
    PRICE = "price"
    ORDER_BOOK = "order_book"
    FUNDING = "funding"
    OPEN_INTEREST = "open_interest"
    MARK = "mark"
    ORACLE = "oracle"
    VOLUME = "volume"
    ODDS = "odds"
    SETTLEMENT_RULES = "settlement_rules"
    VOLATILITY = "volatility"
    LIQUIDITY = "liquidity"
    AGENT_INSIGHTS = "agent_insights"
    DERIVATIVES = "derivatives"
    FUNDAMENTALS = "fundamentals"
    MARKET_CONTEXT = "market_context"
    HISTORY = "history"


DEFAULT_FIELDS: tuple[MarketField, ...] = (
    MarketField.PRICE,
    MarketField.MARK,
    MarketField.ORACLE,
    MarketField.FUNDING,
    MarketField.OPEN_INTEREST,
    MarketField.VOLUME,
    MarketField.ORDER_BOOK,
    MarketField.LIQUIDITY,
    MarketField.VOLATILITY,
    MarketField.ODDS,
    MarketField.SETTLEMENT_RULES,
)

# Default freshness tolerances in seconds, by field. A request can override any of them.
DEFAULT_TOLERANCE_S: dict[MarketField, float] = {
    MarketField.PRICE: 120.0,
    MarketField.MARK: 120.0,
    MarketField.ORDER_BOOK: 120.0,
    MarketField.LIQUIDITY: 120.0,
    MarketField.FUNDING: 3600.0,
    MarketField.OPEN_INTEREST: 900.0,
    MarketField.VOLUME: 3600.0,
    MarketField.ORACLE: 3900.0,  # Chainlink BTC/USD and ETH/USD heartbeat is 1 h; 5 min grace
    MarketField.ODDS: 300.0,
    MarketField.SETTLEMENT_RULES: 7 * 86400.0,
    MarketField.VOLATILITY: 7200.0,
    MarketField.AGENT_INSIGHTS: 86400.0,
    MarketField.DERIVATIVES: 900.0,
    MarketField.FUNDAMENTALS: 86400.0,
    MarketField.MARKET_CONTEXT: 86400.0,
    MarketField.HISTORY: 5 * 86400.0,
}


# --------------------------------------------------------------------------------------------
# Request
# --------------------------------------------------------------------------------------------
class InstrumentSpec(StrictModel):
    """One instrument, described as free text or as a structured venue/symbol/kind."""

    text: str | None = Field(default=None, max_length=300, description="Free text, e.g. 'BTC perp on Riverbit testnet'")
    venue: Venue | None = None
    symbol: str | None = Field(
        default=None,
        max_length=200,
        description=(
            "Venue-native id: BTC (Riverbit), BTC-USDC (1024EX perp), 28357 (1024EX prediction market), "
            "BTCUSDT (Binance), BTC-USDT-SWAP (OKX), KXBTCD-26DEC1817-T44999.99 (Kalshi market), "
            "KXBTCD-26DEC1817 (Kalshi event) or KXBTCD (Kalshi series), a Polymarket event slug "
            "(or event-slug/market-slug for one market), agent1q... (Agentverse)"
        ),
    )
    kind: InstrumentKind | None = None
    network: Network | None = Field(default=None, description="Venue environment when a venue has several")
    asset: str | None = Field(default=None, max_length=20, description="Underlying asset, e.g. BTC")

    @model_validator(mode="after")
    def _needs_identity(self) -> InstrumentSpec:
        if not (self.text or self.symbol or self.asset):
            raise ValueError("an instrument needs at least one of: text, symbol, asset")
        return self


class TimeWindow(StrictModel):
    start: datetime | None = None
    end: datetime | None = None

    @field_validator("start", "end")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return ensure_utc(v) if v is not None else None

    @model_validator(mode="after")
    def _ordered(self) -> TimeWindow:
        if self.start and self.end and self.end <= self.start:
            raise ValueError("window.end must be after window.start")
        return self


class FreshnessPolicy(StrictModel):
    default_seconds: float | None = Field(
        default=None, gt=0, le=30 * 86400, description="Overrides every field's default tolerance"
    )
    per_field: dict[MarketField, float] = Field(
        default_factory=dict, description="Tolerance in seconds per field (wins over default_seconds)"
    )

    @field_validator("per_field")
    @classmethod
    def _positive(cls, v: dict[MarketField, float]) -> dict[MarketField, float]:
        for key, seconds in v.items():
            if seconds <= 0 or seconds > 30 * 86400:
                raise ValueError(f"tolerance for '{key.value}' must be in (0, 2592000] seconds")
        return v

    def tolerance(self, field: MarketField) -> float:
        if field in self.per_field:
            return self.per_field[field]
        if self.default_seconds is not None:
            return self.default_seconds
        return DEFAULT_TOLERANCE_S[field]


class FeeAssumptions(StrictModel):
    """Trading-cost assumptions for fee-adjusted implied probabilities."""

    kalshi: Literal["published_taker_formula", "none"] = Field(
        default="published_taker_formula",
        description="published_taker_formula: ceil-rounded 0.07 * P * (1 - P) per contract",
    )
    polymarket_bps: float | None = Field(
        default=None, ge=0, le=1000, description="None = use the market's own fee fields"
    )
    ex1024_bps: float = Field(default=0.0, ge=0, le=1000)


class MarketGridRequest(StrictModel):
    schema_version: Literal["marketgrid.v1"] = SCHEMA_VERSION
    question: str | None = Field(default=None, max_length=4000, description="Natural-language question")
    instruments: list[InstrumentSpec] = Field(
        default_factory=list,
        max_length=25,
        description="Instruments as free text or structured venue/symbol/kind/network; resolved against venue data",
    )
    assets: list[str] = Field(default_factory=list, max_length=10, description="Shortcut, e.g. ['BTC','ETH']")
    fields: list[MarketField] | None = Field(default=None, description="None selects the default field set")
    window: TimeWindow | None = Field(default=None, description="Period of interest (used for horizon maths)")
    decision_deadline: datetime | None = Field(
        default=None, description="When the buyer must decide; event contracts settling near it are preferred"
    )
    source_allowlist: list[Venue] | None = Field(
        default=None, min_length=1, description="Only these venues/sources are queried; None allows all"
    )
    freshness: FreshnessPolicy = Field(
        default_factory=FreshnessPolicy, description="Staleness tolerance in seconds, globally and per field"
    )
    detail: Literal["summary", "standard", "full"] = Field(
        default="standard", description="summary drops depth/volume/OI rows; full adds every provenance row"
    )
    comparison: Literal["none", "cross_venue", "reference"] = Field(
        default="cross_venue", description="How observations are grouped for consensus and conflict checks"
    )
    reference_notional_usd: float = Field(
        default=10_000.0, gt=0, le=50_000_000, description="Order size for perp/spot slippage and depth checks"
    )
    event_notional_usd: float = Field(
        default=1_000.0, gt=0, le=5_000_000, description="Order size for event-contract slippage checks"
    )
    volatility_lookback_hours: int = Field(
        default=48, ge=6, le=720, description="Hourly candles used for realised volatility"
    )
    max_event_contracts_per_venue: int = Field(
        default=3, ge=1, le=12, description="Event contracts kept per venue (strikes nearest the anchor price)"
    )
    fees: FeeAssumptions = Field(
        default_factory=FeeAssumptions, description="Fee assumptions used for fee-adjusted break-even probabilities"
    )
    compare_to: str | None = Field(
        default=None, max_length=64, description="'last' or an earlier request_id: report what changed"
    )
    as_of: datetime | None = Field(
        default=None, description="Analysis clock for ages, expiries and horizons; defaults to now (set it to replay)"
    )

    @field_validator("decision_deadline", "as_of")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return ensure_utc(v) if v is not None else None

    @field_validator("assets")
    @classmethod
    def _upper(cls, v: list[str]) -> list[str]:
        out = []
        for item in v:
            token = item.strip().upper()
            if not token or len(token) > 20 or not token.replace("-", "").isalnum():
                raise ValueError(f"asset '{item}' is not a ticker such as BTC or ETH")
            out.append(token)
        return out

    def selected_fields(self) -> list[MarketField]:
        return list(self.fields) if self.fields else list(DEFAULT_FIELDS)


# --------------------------------------------------------------------------------------------
# Response
# --------------------------------------------------------------------------------------------
class SymbolMapping(StrictModel):
    venue_symbol: str
    canonical_id: str
    asset: str | None = None
    quote: str | None = None
    method: Literal["registry", "venue_listing", "explicit_request", "model_validated", "discovery"]
    note: str | None = None


class ObservedValue(StrictModel):
    """A number as reported by a source, with everything needed to audit it."""

    id: str
    instrument_id: str
    venue: Venue
    network: Network | None = None
    kind: InstrumentKind
    field: str = Field(description="Venue-neutral name, e.g. mark_price, yes_ask, funding_rate")
    value: float | None
    units: str
    symbol: SymbolMapping
    source_timestamp: datetime | None = None
    timestamp_basis: Literal["source", "retrieval_proxy"] = Field(
        description="source: the venue timestamped the value; retrieval_proxy: no source time, retrieval time used"
    )
    age_seconds: float | None = None
    freshness: Freshness
    tolerance_seconds: float
    confidence: float = Field(ge=0, le=1)
    confidence_factors: list[str] = Field(default_factory=list)
    provenance: Provenance


class DerivedMetric(StrictModel):
    id: str
    name: str
    value: float | None
    units: str
    formula: str
    inputs: list[str] = Field(description="Ids of observed values or other metrics used")
    instrument_ids: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    note: str | None = None


class ComparisonEntry(StrictModel):
    observation_id: str
    venue: Venue
    network: Network | None
    instrument_id: str
    field: str
    value: float | None
    deviation_bps: float | None = Field(default=None, description="(value / consensus - 1) * 10,000")
    robust_z: float | None = Field(default=None, description="deviation / (1.4826 * MAD), when MAD > 0")
    included_in_consensus: bool
    status: Literal["agrees", "conflict", "stale", "non_comparable", "missing"]
    age_seconds: float | None = None
    data_status: DataStatus | None = None
    note: str | None = None


class ComparisonGroup(StrictModel):
    id: str
    asset: str
    measure: str
    units: str
    deviation_basis: Literal["relative", "absolute"] = Field(
        default="relative", description="relative: (value/consensus - 1) in bps; absolute: (value - consensus) in bps"
    )
    consensus: float | None
    consensus_method: str
    dispersion_bps: float | None
    tolerance_bps: float
    entries: list[ComparisonEntry]


class FeedFlag(StrictModel):
    id: str
    kind: Literal[
        "stale",
        "conflict",
        "non_comparable",
        "missing_value",
        "unavailable_source",
        "future_timestamp",
        "crossed_book",
        "wide_spread",
        "thin_book",
        "synthetic_data",
        "self_referential_index",
        "zero_volume",
        "fallback_data",
    ]
    severity: Literal["info", "warning", "critical"]
    subject_ids: list[str]
    message: str
    threshold: float | None = None
    observed: float | None = None
    units: str | None = None


class VerifiedQuote(StrictModel):
    field: str
    text: str
    verified: bool = Field(description="True when the passage occurs verbatim in the contract text")


class SettlementTerms(StrictModel):
    contract_id: str
    instrument_id: str
    venue: Venue
    network: Network | None = None
    title: str
    underlying: str | None = None
    comparison: Literal["above", "below", "between", "up_or_down", "event", "other"] | None = None
    strike: float | None = None
    strike_upper: float | None = None
    outcome_condition: str | None = None
    settlement_source: str | None = None
    settlement_source_url: str | None = None
    settlement_time: datetime | None = None
    averaging_window_seconds: int | None = None
    close_time: datetime | None = None
    can_close_early: bool | None = None
    rules_text: str | None = Field(default=None, description="Rule text exactly as published")
    rules_sha256: str | None = None
    quotes: list[VerifiedQuote] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)
    consistency_checks: list[str] = Field(default_factory=list)
    extraction: Literal["structured+model", "structured_only", "model_only", "unavailable"]
    inference_source: InferenceSource | None = None
    provenance: Provenance


class SettlementComparison(StrictModel):
    contract_ids: list[str]
    same_underlying: bool | None
    same_source: bool | None
    sources: list[str | None]
    settlement_time_gap_seconds: float | None
    same_averaging_window: bool | None
    strike_gap: float | None
    verdict: Literal["equivalent", "related_with_differences", "not_comparable"]
    differences: list[str]


class Anomaly(StrictModel):
    id: str
    kind: str
    severity: Literal["info", "warning", "critical"]
    description: str
    evidence_ids: list[str]
    possible_explanations: list[str]


class InvalidationCondition(StrictModel):
    id: str
    description: str
    subject_id: str
    metric: str
    operator: Literal[">", "<", "outside", "age_exceeds", "changes", "at_or_after"]
    threshold: float | None = None
    lower: float | None = None
    upper: float | None = None
    current: float | None = None
    units: str | None = None
    deadline: datetime | None = None


class EvidenceVerdict(StrictModel):
    sufficient: bool
    summary: str
    satisfied: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    weak: list[str] = Field(default_factory=list)


class ResolvedInstrument(StrictModel):
    id: str
    venue: Venue
    network: Network | None = None
    kind: InstrumentKind
    asset: str | None = None
    venue_symbol: str
    title: str | None = None
    status: Literal["resolved", "unresolved", "unavailable"]
    resolution: Literal["registry", "explicit_request", "model_validated", "discovery", "deterministic_rule"]
    requested_by: str = Field(description="What in the request led to this instrument")
    note: str | None = None


class ParsedIntent(StrictModel):
    assets: list[str]
    venues: list[Venue]
    fields: list[MarketField]
    comparison: Literal["none", "cross_venue", "reference"]
    decision_deadline: datetime | None = None
    window_start: datetime | None = None
    window_end: datetime | None = None
    strike_hints: list[float] = Field(default_factory=list)
    instrument_hints: list[str] = Field(default_factory=list)
    unsupported: list[str] = Field(default_factory=list)
    parsed_by: Literal["structured_request", "model", "deterministic_fallback"]
    inference_source: InferenceSource | None = None
    notes: list[str] = Field(default_factory=list)


class SnapshotChange(StrictModel):
    key: str
    kind: Literal["value", "flag_added", "flag_removed", "instrument_added", "instrument_removed", "settlement"]
    previous: str | None
    current: str | None
    change_bps: float | None = None


class MarketGridResponse(StrictModel):
    schema_version: Literal["marketgrid.v1"] = SCHEMA_VERSION
    status: ResultStatus = Field(
        description="complete, partial (some sources/inference missing) or insufficient_evidence"
    )
    detail: Literal["summary", "standard", "full"] = "standard"
    question: str | None
    intent: ParsedIntent = Field(description="How the request was understood (model-parsed or deterministic fallback)")
    instruments: list[ResolvedInstrument] = Field(description="Every instrument considered, resolved or not, with why")
    snapshot: list[ObservedValue] = Field(description="Normalised observations; each carries full provenance")
    comparisons: list[ComparisonGroup] = Field(description="Cross-venue consensus groups with per-venue deviations")
    derived: list[DerivedMetric] = Field(description="Computed metrics with formula and input observation ids")
    flags: list[FeedFlag] = Field(description="Stale, conflicting, non-comparable, missing or suspicious feeds")
    settlement: list[SettlementTerms] = Field(description="Settlement interpretation per event contract")
    settlement_comparisons: list[SettlementComparison] = Field(description="Whether contracts are the same bet")
    anomalies: list[Anomaly] = Field(description="Unusual readings with possible explanations")
    invalidation: list[InvalidationCondition] = Field(description="Numeric conditions that invalidate this snapshot")
    valid_until: datetime | None = Field(
        description="Earliest time a freshness tolerance or the decision deadline expires the snapshot"
    )
    evidence: EvidenceVerdict = Field(description="Explicit sufficient / insufficient-evidence verdict")
    changes: list[SnapshotChange] = Field(default_factory=list, description="Differences from compare_to")
    compared_to: str | None = Field(default=None, description="request_id of the snapshot compared against")
    narrative: Narrative = Field(description="Model-written summary, released only if every number is grounded")
    sources: list[SourceReport] = Field(description="Every source call: status, endpoint, retrieval time, error")
    notices: list[Notice]
    metadata: RunMetadata
