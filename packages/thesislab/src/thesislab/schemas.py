"""ThesisLab request/response contract, version ``thesislab.v1``.

A request names a falsifiable target (an observable variable, a comparator and a threshold at a
resolution time, or a binary event tied to a market), the evidence ThesisLab may use, and an
optional paper-decision block. The response is a research dossier: a probability *range*, the
evidence behind it with verified passages, the model and its equations, scenarios, ablations,
walk-forward scores, a market comparison, a paper position or an explicit no-position, and a
forecast record that can be scored later.
"""

from __future__ import annotations

from datetime import datetime
from typing import Final, Literal, cast

from pydantic import Field, HttpUrl, field_validator, model_validator
from snowbank_core.schemas import (
    InferenceSource,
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

SCHEMA_VERSION: Final = "thesislab.v1"

SourceFamily = Literal[
    "papers",
    "central_bank_research",
    "official_data",
    "physical",
    "prediction_markets",
    "exchange",
    "company",
    "historical_analogues",
]
ALL_SOURCE_FAMILIES: tuple[str, ...] = (
    "papers",
    "central_bank_research",
    "official_data",
    "physical",
    "prediction_markets",
    "exchange",
    "company",
    "historical_analogues",
)

SignalFamily = Literal[
    "market_model",
    "macro_model",
    "prediction_market",
    "historical_analogues",
    "funding_liquidity",
    "physical_constraints",
    "literature",
    "company_industry",
    "prior",
]
ALL_SIGNAL_FAMILIES: tuple[str, ...] = (
    "market_model",
    "macro_model",
    "prediction_market",
    "historical_analogues",
    "funding_liquidity",
    "physical_constraints",
    "literature",
    "company_industry",
    "prior",
)

Comparator = Literal[">", ">=", "<", "<="]


def _utc(value: datetime | None) -> datetime | None:
    return ensure_utc(value) if value is not None else None


# ----------------------------------------------------------------------------------------------
# request
# ----------------------------------------------------------------------------------------------
class Observable(StrictModel):
    """How ThesisLab observes the target variable."""

    source: Literal["binance", "fred", "bls", "eia", "yahoo", "hyperliquid"] = Field(
        description="Data source that publishes the variable"
    )
    series: str = Field(
        min_length=1, max_length=64, description="Symbol or series id, e.g. BTCUSDT, DHHNGSP, CUSR0000SA0, NG.RNGWHHD.D"
    )
    transform: Literal["level", "pct_change_mom", "pct_change_yoy", "change"] = Field(
        default="level", description="Transform applied before comparing with the threshold"
    )
    frequency: Literal["hourly", "daily", "weekly", "monthly"] = "daily"
    reference_period: str | None = Field(
        default=None,
        pattern=r"^\d{4}-\d{2}$",
        description="Period the resolving print refers to (YYYY-MM) for monthly releases, e.g. 2026-12",
    )


class TargetSpec(StrictModel):
    kind: Literal["threshold", "binary_event"] = Field(
        default="threshold",
        description="threshold: observable compared with a threshold at resolution; binary_event: a yes/no event",
    )
    description: str = Field(min_length=10, max_length=1000, description="Unambiguous resolution definition")
    observable: Observable | None = None
    comparator: Comparator | None = None
    threshold: float | None = None
    unit: str | None = Field(default=None, max_length=40)
    rounding_decimals: int | None = Field(
        default=None, ge=0, le=6, description="Decimals the resolution source reports (affects the effective threshold)"
    )
    resolution_time: datetime
    resolution_source: str = Field(min_length=3, max_length=300)

    @field_validator("resolution_time")
    @classmethod
    def normalize_utc(cls, v: datetime | None) -> datetime | None:
        return _utc(v)


class EventWindow(StrictModel):
    start: datetime
    end: datetime

    @field_validator("start", "end")
    @classmethod
    def normalize_utc(cls, v: datetime | None) -> datetime | None:
        return _utc(v)

    @model_validator(mode="after")
    def _order(self) -> EventWindow:
        if self.end <= self.start:
            raise ValueError("event_window.end must be after event_window.start")
        return self


class ResearchContext(StrictModel):
    asset: str | None = Field(default=None, max_length=80)
    market: str | None = Field(default=None, max_length=120)
    company: str | None = Field(default=None, max_length=120)
    macro: str | None = Field(default=None, max_length=200)
    physical_system: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)


class WeatherPoint(StrictModel):
    name: str = Field(min_length=2, max_length=60)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    ncei_station: str = Field(min_length=5, max_length=20, description="NCEI station id for 1991-2020 normals")
    weight: float = Field(default=1.0, gt=0, le=100, description="Demand weight (e.g. population or gas load)")


class MarketRef(StrictModel):
    venue: Literal["kalshi", "polymarket", "1024ex"]
    market_id: str = Field(
        min_length=1, max_length=160, description="Kalshi ticker, Polymarket slug or 1024EX market id"
    )
    outcome: str | None = Field(default=None, max_length=80, description="Outcome label for multi-outcome markets")


class ExchangeSymbol(StrictModel):
    venue: Literal["binance", "riverbit", "ex1024", "okx", "hyperliquid", "coinbase", "kraken", "deribit"]
    symbol: str = Field(min_length=1, max_length=40)


class SourceSelection(StrictModel):
    families: list[SourceFamily] = Field(default_factory=lambda: cast(list[SourceFamily], list(ALL_SOURCE_FAMILIES)))
    search_terms: list[str] = Field(default_factory=list, max_length=8)
    arxiv_ids: list[str] = Field(default_factory=list, max_length=10)
    dois: list[str] = Field(default_factory=list, max_length=10)
    urls: list[HttpUrl] = Field(default_factory=list, max_length=5)
    fred_series: list[str] = Field(default_factory=list, max_length=8)
    bls_series: list[str] = Field(default_factory=list, max_length=6)
    bea_tables: list[str] = Field(default_factory=list, max_length=3)
    eia_storage: bool = False
    noaa_points: list[WeatherPoint] = Field(default_factory=list, max_length=8)
    markets: list[MarketRef] = Field(default_factory=list, max_length=6)
    exchange_symbols: list[ExchangeSymbol] = Field(default_factory=list, max_length=6)
    glasser_queries: list[str] = Field(default_factory=list, max_length=3)

    @field_validator("families")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("at least one source family must be allowed")
        return list(dict.fromkeys(v))


class PriorBelief(StrictModel):
    probability: float = Field(gt=0.0, lt=1.0, description="Strictly between 0 and 1 (log-odds must be finite)")
    source: str = Field(min_length=2, max_length=200)
    timestamp: datetime
    rationale: str | None = Field(default=None, max_length=1000)

    @field_validator("timestamp")
    @classmethod
    def normalize_utc(cls, v: datetime | None) -> datetime | None:
        return _utc(v)


class PaperDecisionRequest(StrictModel):
    market: MarketRef = Field(description="The contract a paper position would use")
    capital: float = Field(gt=0, le=1e9)
    currency: Literal["USD", "USDC"] = "USD"
    max_position_fraction: float = Field(default=0.05, gt=0, le=1)
    max_loss: float | None = Field(default=None, gt=0)
    max_contracts: int | None = Field(default=None, gt=0, le=1_000_000)
    kelly_fraction: float = Field(default=0.25, gt=0, le=1)
    risk_aversion: float = Field(default=2.0, ge=0, le=20, description="CRRA coefficient for expected utility")
    fee_model: Literal["kalshi", "flat", "none"] = "kalshi"
    flat_fee_per_contract: float = Field(default=0.0, ge=0, le=0.25)
    slippage: float = Field(default=0.01, ge=0, le=0.2, description="Probability points paid beyond the quote")
    min_edge: float = Field(
        default=0.02, ge=0, le=0.5, description="Required edge after costs at the conservative bound"
    )


class AnalysisOptions(StrictModel):
    n_simulations: int = Field(default=20_000, ge=2_000, le=200_000)
    interval_level: float = Field(default=0.9, description="Credible level of the reported range: 0.8, 0.9 or 0.95")

    @field_validator("interval_level")
    @classmethod
    def allowed_level(cls, v: float) -> float:
        if not any(abs(v - lvl) < 1e-9 for lvl in (0.8, 0.9, 0.95)):
            raise ValueError("interval_level must be one of 0.8, 0.9, 0.95")
        return v

    max_documents: int = Field(default=6, ge=0, le=12)
    walk_forward_cases: int = Field(default=120, ge=20, le=500)


class ThesisRequest(StrictModel):
    schema_version: Literal["thesislab.v1"] = SCHEMA_VERSION
    question: str = Field(min_length=10, max_length=2000)
    hypothesis: str | None = Field(default=None, max_length=1000)
    target: TargetSpec
    context: ResearchContext = Field(default_factory=ResearchContext)
    event_window: EventWindow | None = None
    decision_deadline: datetime
    sources: SourceSelection = Field(default_factory=SourceSelection)
    acceptable_uncertainty: float = Field(
        default=0.3, gt=0, le=1, description="Maximum acceptable width of the probability interval"
    )
    decision: PaperDecisionRequest | None = None
    prior: PriorBelief | None = None
    competing_hypotheses: list[str] = Field(default_factory=list, max_length=8)
    disabled_families: list[SignalFamily] = Field(
        default_factory=list, description="Signal families removed from the main run (ablation demo)"
    )
    options: AnalysisOptions = Field(default_factory=AnalysisOptions)
    as_of: datetime | None = None
    rng_seed: int | None = Field(default=None, ge=0, le=2**32 - 1)

    @field_validator("decision_deadline", "as_of")
    @classmethod
    def normalize_utc(cls, v: datetime | None) -> datetime | None:
        return _utc(v)


# ----------------------------------------------------------------------------------------------
# response
# ----------------------------------------------------------------------------------------------
class ProbabilityRange(StrictModel):
    lower: Probability
    median: Probability
    upper: Probability
    level: float = Field(description="Credible level of [lower, upper]")
    width: float
    method: str
    within_acceptable_uncertainty: bool


class ResolvedTarget(StrictModel):
    kind: str
    description: str
    observable: Observable | None
    comparator: Comparator | None
    threshold: float | None
    effective_threshold: float | None = Field(description="Threshold after applying reported rounding")
    unit: str | None
    resolution_time: datetime
    resolution_source: str
    horizon_hours: float
    filled_by_model: list[str] = Field(default_factory=list, description="Fields the model proposed and code verified")
    ambiguities: list[str] = Field(default_factory=list)


class ObservedInput(StrictModel):
    name: str
    value: float | None
    unit: str
    provenance: Provenance


class Citation(StrictModel):
    source_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    venue: str | None = None
    url: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    text_basis: Literal["full_text", "abstract", "summary", "metadata_only"]


class EvidenceItem(StrictModel):
    evidence_id: str
    family: Literal["literature", "company_industry"]
    citation: Citation
    claim: str = Field(description="What the source claims (model extraction)")
    passage: str | None = Field(description="Verbatim supporting passage")
    passage_verified: bool
    evidence_type: Literal["causal", "predictive_correlation", "descriptive", "unsupported_commentary"]
    identification: str
    direction: Literal["supports", "opposes", "neutral", "unclear"]
    grade: Literal["A", "B", "C", "D"]
    log_likelihood_ratio: float = Field(description="Applied log LR after grade table and verification")
    sample: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    interpretation: str | None = Field(default=None, description="Model interpretation, kept separate from evidence")
    caveat: str | None = Field(default=None, description="Deterministic check that limited this item's weight")
    provenance: Provenance
    inference_source: InferenceSource


class Equation(StrictModel):
    equation_id: str
    expression: str
    meaning: str
    kind: Literal["model", "extracted"]
    citation_id: str | None = None
    passage_verified: bool | None = None


class Assumption(StrictModel):
    assumption_id: str
    text: str
    kind: Literal["model", "data", "extracted"]
    source_id: str | None = None


class WalkForwardSummary(StrictModel):
    family: str
    n_cases: int
    window: str
    brier: float
    log_loss: float
    baseline: str
    baseline_brier: float
    baseline_log_loss: float
    brier_skill: float = Field(description="1 - brier / baseline_brier")
    positives: int
    effective_cases: float = Field(description="cases / horizon steps (overlapping forecasts are correlated)")
    brier_difference: float = Field(description="model Brier minus baseline Brier (negative is better)")
    brier_difference_se: float | None = Field(description="overlap-adjusted standard error of the difference")
    skill_significant: bool = Field(description="difference + 1.645·SE < 0 (one-sided Diebold–Mariano style)")


class SignalFamilyResult(StrictModel):
    family: SignalFamily
    role: Literal["estimator", "adjustment"]
    status: Literal["used", "unavailable", "not_applicable", "disabled"]
    probability: ProbabilityRange | None = None
    log_likelihood_ratio: float | None = None
    log_lr_range: tuple[float, float] | None = None
    weight: float = 0.0
    method: str
    inputs: list[ObservedInput] = Field(default_factory=list)
    rationale: str
    walk_forward: WalkForwardSummary | None = None
    reason: str | None = Field(default=None, description="Why the family is unavailable, not applicable or disabled")


class ScenarioNode(StrictModel):
    node_id: str
    label: str
    condition: str
    branch_probability: float
    event_probability: ProbabilityRange
    driver: str
    children: list[ScenarioNode] = Field(default_factory=list)


class AblationRow(StrictModel):
    removed_family: str
    median: float
    lower: float
    upper: float
    width: float
    width_change: float
    decision: str
    decision_changed: bool


class SensitivityRow(StrictModel):
    parameter: str
    change: str
    median: float
    lower: float
    upper: float


class MarketQuote(StrictModel):
    venue: str
    market_id: str
    title: str | None
    settlement_text: str | None
    same_event: bool
    same_event_reason: str
    yes_bid: float | None
    yes_ask: float | None
    mid: float | None
    last: float | None
    volume: float | None
    depth_at_ask: float | None = Field(description="Contracts available at the best ask")
    close_time: datetime | None
    provenance: Provenance


class MarketComparison(StrictModel):
    market: MarketQuote
    model_lower: float
    model_median: float
    model_upper: float
    fee_per_contract_yes: float
    fee_per_contract_no: float
    slippage: float
    cost_yes: float | None = Field(description="All-in cost of one YES contract")
    cost_no: float | None = Field(description="All-in cost of one NO contract")
    edge_yes_conservative: float | None = Field(description="model_lower - cost_yes")
    edge_no_conservative: float | None = Field(description="(1 - model_upper) - cost_no")


class ConstraintCheck(StrictModel):
    name: str
    passed: bool
    detail: str


class PaperDecision(StrictModel):
    action: Literal["buy_yes", "buy_no", "no_position"]
    execution: Literal["paper"] = "paper"
    venue: str | None = None
    market_id: str | None = None
    contracts: int = 0
    limit_price: float | None = None
    cost: float = 0.0
    max_loss: float = 0.0
    expected_value: float = 0.0
    expected_value_per_contract: float | None = None
    certainty_equivalent_gain: float | None = None
    kelly_fraction_full: float | None = None
    kelly_fraction_applied: float | None = None
    probability_used: float | None = Field(default=None, description="Conservative bound used for sizing")
    reasons: list[str]
    checks: list[ConstraintCheck] = Field(default_factory=list)


class InvalidationCondition(StrictModel):
    condition_id: str
    description: str
    metric: str
    comparator: Comparator
    threshold: float
    current_value: float | None


class MonitoringTrigger(StrictModel):
    trigger_id: str
    description: str
    source: str
    metric: str
    condition: str
    action: str


class ForecastRecord(StrictModel):
    forecast_id: str
    issued_at: datetime
    question: str
    resolution_definition: str
    resolution_time: datetime
    resolution_source: str
    lower: float
    median: float
    upper: float
    level: float
    scoring_probability: float = Field(description="Probability scored by Brier/log loss (the posterior median)")
    market_probability_at_issue: float | None
    model_version: str
    evidence_sha256: str
    status: Literal["open", "resolved"] = "open"


class Scorecard(StrictModel):
    forecast_id: str
    outcome: int
    brier: float
    log_loss: float
    market_brier: float | None
    resolved_at: datetime


class ThesisResponse(StrictModel):
    schema_version: Literal["thesislab.v1"] = SCHEMA_VERSION
    status: ResultStatus
    metadata: RunMetadata
    question: str
    hypothesis: str | None
    target: ResolvedTarget
    competing_hypotheses: list[str]
    probability: ProbabilityRange | None = Field(description="None only when evidence is insufficient")
    combination_method: str
    model_averaging_alternative: ProbabilityRange | None
    market_context: list[ObservedInput] = Field(
        default_factory=list, description="Price, options and filing cross-checks excluded from probability pooling"
    )
    signal_families: list[SignalFamilyResult]
    evidence: list[EvidenceItem]
    strongest_opposing_evidence: list[str] = Field(description="Evidence ids or family names, strongest first")
    assumptions: list[Assumption]
    equations: list[Equation]
    scenario_tree: list[ScenarioNode]
    ablation: list[AblationRow]
    sensitivity: list[SensitivityRow]
    walk_forward: list[WalkForwardSummary]
    market_comparison: MarketComparison | None
    decision: PaperDecision
    limitations: list[str]
    invalidation_conditions: list[InvalidationCondition]
    monitoring_triggers: list[MonitoringTrigger]
    forecast_record: ForecastRecord | None
    narrative: Narrative
    sources: list[SourceReport]
    notices: list[Notice]


ScenarioNode.model_rebuild()
