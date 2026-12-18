"""ThesisLab inference tasks. Language work only; every number in a decision comes from code.

Inputs are mode-invariant (no data-status labels, fixture ids, latencies or request ids) so
recorded model outputs replay exactly in fixture mode.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model
from snowbank_core.inference import InferenceTask
from snowbank_core.marketdata import yahoo

FRAME_VERSION = "thesislab.frame.2026-12-18.1"
EXTRACT_VERSION = "thesislab.extract.2026-12-18.3"
NARRATIVE_VERSION = "thesislab.narrative.2026-12-18.2"
PARSE_VERSION = "thesislab.parse.2026-12-18.1"

SYSTEM = (
    "You are ThesisLab's research analyst. You work only from the material in the user's <input>. "
    "You never invent data, prices, probabilities, citations or quotations. Quotations must be copied "
    "verbatim from the supplied text. When the material does not support an answer, say so in the "
    "designated field. Distinguish causal evidence (an identified effect), predictive correlation "
    "(association that forecasts), descriptive statistics and unsupported commentary. Output JSON only."
)

PHYSICAL_DATA_VOCAB = [
    "noaa_temperature_forecast",
    "ncei_hdd_normals",
    "eia_gas_storage",
    "natural_gas_price",
]


class PhysicalMechanism(BaseModel):
    applies: bool = Field(description="True only if a physical mechanism plausibly drives the target over the horizon")
    mechanism_chain: list[str] = Field(
        default_factory=list, description="Ordered causal steps, e.g. cold weather → heating demand"
    )
    required_data: list[
        Literal["noaa_temperature_forecast", "ncei_hdd_normals", "eia_gas_storage", "natural_gas_price"]
    ] = Field(default_factory=list)
    rationale: str


class MarketAlignment(BaseModel):
    market_id: str
    same_variable: bool
    same_resolution_source: bool | None = Field(description="None when the rules text does not say")
    same_time: bool | None
    rule_quote: str | None = Field(description="Verbatim sentence from the market rules that defines resolution")
    mismatch_notes: list[str] = Field(default_factory=list)


class FrameOutput(BaseModel):
    target_variable: str
    comparator: Literal[">", ">=", "<", "<="] | None
    threshold: float | None
    threshold_quote: str | None = Field(description="Exact text from the question or target that states the threshold")
    unit: str | None
    ambiguities: list[str] = Field(default_factory=list, description="Anything that makes resolution ambiguous")
    search_terms: list[str] = Field(default_factory=list, description="2-5 short literature search phrases")
    relevant_signal_families: list[str] = Field(default_factory=list)
    physical_mechanism: PhysicalMechanism
    market_alignment: list[MarketAlignment] = Field(default_factory=list)
    competing_hypotheses: list[str] = Field(default_factory=list, description="At most 4 alternative explanations")
    notes: str


class ExtractedClaim(BaseModel):
    claim: str
    passage: str = Field(description="Verbatim passage from the document text supporting the claim")
    evidence_type: Literal["causal", "predictive_correlation", "descriptive", "unsupported_commentary"]
    identification: Literal[
        "experimental",
        "quasi_experimental",
        "structural_model",
        "time_series_econometric",
        "machine_learning",
        "descriptive_statistics",
        "theory",
        "none",
    ]
    out_of_sample: bool | None = Field(description="True only if the text reports out-of-sample validation")
    direction: Literal["supports", "opposes", "neutral", "unclear"] = Field(
        description="Effect on the probability that the TARGET resolves YES"
    )
    relevance: Literal["high", "medium", "low"]
    sample: str | None = Field(description="Sample definition (period, market, frequency) if stated")
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    interpretation: str = Field(description="How the claim bears on the target; this is interpretation, not evidence")


class ExtractedEquation(BaseModel):
    expression: str = Field(description="Equation as written (plain text or LaTeX)")
    meaning: str
    passage: str = Field(description="Verbatim text containing or introducing the equation")


class ExtractionOutput(BaseModel):
    document_relevant: bool
    claims: list[ExtractedClaim] = Field(default_factory=list, max_length=4)
    equations: list[ExtractedEquation] = Field(default_factory=list, max_length=3)
    sample_definition: str | None = None
    notes: str


class ScenarioExplanation(BaseModel):
    node_id: str
    explanation: str


class NarrativeOutput(BaseModel):
    executive_summary: str
    scenario_explanations: list[ScenarioExplanation] = Field(default_factory=list)
    opposing_evidence_summary: str
    what_would_change_the_view: str


def frame_task(payload: dict[str, Any]) -> InferenceTask[FrameOutput]:
    return InferenceTask(
        name="thesislab.frame_question",
        prompt_version=FRAME_VERSION,
        system=SYSTEM,
        instructions=(
            "Frame the research question as a falsifiable target. Restate the target variable; give the "
            "comparator and threshold only if they are stated in the question or target (quote the exact text "
            "in threshold_quote). List ambiguities that could change how the target resolves. Propose short "
            "literature search phrases. Decide whether a PHYSICAL mechanism genuinely drives this target over "
            "the horizon (for example weather → heating demand → natural gas storage → price). If it does not, "
            "set applies=false; never force physics onto a question. For every market in markets[], compare its "
            "rules_text with the target: same variable, same resolution source, same time; quote the defining "
            "sentence verbatim. Suggest at most four competing hypotheses."
        ),
        input=payload,
        output_model=FrameOutput,
        max_tokens=3000,
    )


def extraction_task(document: dict[str, Any], target: dict[str, Any]) -> InferenceTask[ExtractionOutput]:
    return InferenceTask(
        name="thesislab.extract_evidence",
        prompt_version=EXTRACT_VERSION,
        system=SYSTEM,
        instructions=(
            "Extract research evidence from the document that bears on the target. For each claim (max 4) copy "
            "a verbatim supporting passage (one or two sentences, exactly as written), classify the evidence "
            "type and identification strategy, say whether out-of-sample validation is reported, state the "
            "direction of the effect on the probability that the target resolves YES, and list stated "
            "assumptions, sample definitions and limitations. Extract up to 3 equations only if they appear "
            "in the text, with the verbatim passage around them. A document is relevant if it informs the target "
            "variable, its drivers or mechanism, or how to model its distribution (volatility, tails, seasonality), "
            "even when it implies no direction for this specific target; use direction=neutral for such claims. "
            "Only if it informs none of these set document_relevant=false and return no claims. Never cite anything "
            "outside this document. Dates: read month names and relative dates ('December', 'last quarter') "
            "relative to the document's publication date, and never give a claim a year the passage does not "
            "state; findings about a period other than the target's are context (usually neutral), not a "
            "measurement of the target period."
        ),
        input={"target": target, "document": document},
        output_model=ExtractionOutput,
        max_tokens=4000,
    )


def narrative_task(facts: dict[str, Any], feedback: list[str]) -> InferenceTask[NarrativeOutput]:
    extra = ""
    if feedback:
        extra = (
            " A previous draft used numbers that are not in the facts: "
            + ", ".join(feedback)
            + ". Remove them; use only numbers that appear in the facts."
        )
    return InferenceTask(
        name="thesislab.dossier_narrative",
        prompt_version=NARRATIVE_VERSION,
        system=SYSTEM,
        instructions=(
            "Write the narrative sections of a research dossier for an investment committee from the computed "
            "facts. Every number you write must appear in the facts (you may round, never compute new numbers). "
            "Present the probability as a range, never as a single confident point. Explain only with "
            "relationships the facts state (family outputs, weights, rationales, checks); do not add causal "
            "claims of your own. Keep evidence and "
            "interpretation separate: refer to evidence by its evidence_id. Explain each scenario node by id. "
            "Summarise the strongest evidence against the forecast's lean (facts.forecast_lean; the computed list is "
            "facts.strongest_evidence_against_the_lean) and what observation would change the view; cite only "
            "evidence, scenario and invalidation ids that appear in the facts, and only where the cited item says "
            "what you attribute to it. Horizons: facts.horizon_hours runs from as_of to resolution; "
            "model_horizon_hours_from_last_print runs from the last observed print. Be specific and brief "
            "(executive summary ≤ 120 words)." + extra
        ),
        input={"facts": facts},
        output_model=NarrativeOutput,
        max_tokens=2500,
    )


# ----------------------------------------------------------------------------------------------
# chat request parsing (natural-language entry point)
# ----------------------------------------------------------------------------------------------
PARSE_SYSTEM = (
    "You are the request parser of ThesisLab, a research engine that forecasts falsifiable targets. You turn a "
    "chat message into a structured request draft. You never invent thresholds, dates, series, tickers, capital "
    "or probabilities: a field is filled only when the message states it or clearly implies it, otherwise it is "
    "null and named in missing_information. Quotes are copied verbatim from the message. Output JSON only."
)

# Well-known mappings the parser may apply without the message naming the series id. Kept here (not in the
# prompt text only) so code and tests can check the model against the same table.
SERIES_GUIDE: tuple[tuple[str, str], ...] = (
    ("bitcoin / BTC price", "binance BTCUSDT, transform level (hourly if resolution is within 10 days, else daily)"),
    ("ether / ETH price", "binance ETHUSDT, transform level (hourly if resolution is within 10 days, else daily)"),
    (
        "US CPI headline month over month",
        "bls CUSR0000SA0 (seasonally adjusted), pct_change_mom, monthly, rounding_decimals 1",
    ),
    (
        "US CPI headline year over year",
        "bls CUUR0000SA0 (not seasonally adjusted), pct_change_yoy, monthly, rounding_decimals 1",
    ),
    ("US core CPI month over month", "bls CUSR0000SA0L1E, pct_change_mom, monthly, rounding_decimals 1"),
    ("US core CPI year over year", "bls CUUR0000SA0L1E, pct_change_yoy, monthly, rounding_decimals 1"),
    ("US unemployment rate (U-3)", "bls LNS14000000, level, monthly, rounding_decimals 1, unit percent"),
    ("Henry Hub natural gas spot price", "eia NG.RNGWHHD.D, level, daily, unit USD/MMBtu"),
    ("WTI crude oil spot price", "eia PET.RWTC.D, level, daily, unit USD/bbl"),
    ("US 10-year Treasury yield", "fred DGS10, level, daily, unit percent"),
    ("effective federal funds rate", "fred DFF, level, daily, unit percent"),
    ("US regular gasoline retail price", "fred GASREGW, level, weekly, unit USD/gal"),
)

KALSHI_TICKER_GUIDE = (
    "Kalshi tickers encode the contract: KXBTCD-26DEC1817-T44499.99 is 'Bitcoin above 44,499.99 at 17:00 ET on "
    "2026-12-18' (ET in winter is UTC-5, so 22:00 UTC); KXETHD is the same for ether; KXCPI-26DEC-T0.2 is 'CPI-U "
    "month over month above 0.2% for December 2026'; KXCPIYOY-26DEC-T3.3 is 'CPI year over year above 3.3% for "
    "December 2026'; KXU3-26DEC-T4.0 is 'unemployment rate above 4.0% for December 2026'; KXNATGASW settles on Pyth "
    "NATGAS, not EIA. A ticker's strike and data month are clearly implied, so you may decode them (quote the ticker "
    "as threshold_quote). A monthly print's release date is NOT in its ticker: leave resolution_time_utc null "
    "unless the message states it (the code reads the market's close time)."
)


class _ParseOut(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ObservableDraft(_ParseOut):
    source: Literal["binance", "fred", "bls", "eia"]
    series: str = Field(description="Exact series id from the mapping list or the message, e.g. BTCUSDT, CUSR0000SA0")
    transform: Literal["level", "pct_change_mom", "pct_change_yoy", "change"]
    frequency: Literal["hourly", "daily", "weekly", "monthly"]
    reference_period: str | None = Field(
        description="YYYY-MM of the month a monthly print measures, when stated or clearly implied; else null"
    )


class MarketDraft(_ParseOut):
    venue: Literal["kalshi", "polymarket", "1024ex"]
    market_id: str = Field(
        description="Kalshi market ticker, Polymarket market slug or 1024EX market id, copied exactly from the message"
    )


class TargetDraft(_ParseOut):
    kind: Literal["threshold", "binary_event"] = Field(
        description="threshold: a series compared with a number at one instant; binary_event: a yes/no event "
        "that only a prediction market can price"
    )
    description: str | None = Field(
        description="One-sentence resolution definition built only from stated or clearly implied facts"
    )
    observable: ObservableDraft | None
    comparator: Literal[">", ">=", "<", "<="] | None
    threshold: float | None = Field(description="The number exactly as stated (percent targets in percent units)")
    threshold_quote: str | None = Field(description="The exact words of the message that state the threshold")
    unit: str | None
    rounding_decimals: int | None = Field(description="Decimals the resolution source reports, if known")
    resolution_time_utc: str | None = Field(description="ISO-8601 UTC instant at which the target is observed")
    resolution_time_quote: str | None = Field(description="The exact words of the message that state the time")
    resolution_source: str | None


class ThesisDraft(_ParseOut):
    forecastable: bool = Field(
        description="False when the message asks no question with a resolvable outcome (greetings, opinions)"
    )
    not_forecastable_reason: str | None
    question: str = Field(description="The research question restated in one plain sentence")
    hypothesis: str | None = Field(description="The user's thesis, only if the message states one")
    target: TargetDraft
    decision_deadline_utc: str | None = Field(description="ISO-8601 UTC, only if the message states when to decide")
    decision_market: MarketDraft | None = Field(description="The contract to compare against, from a link or ticker")
    capital: float | None = Field(description="Paper capital in USD, only if the message states an amount")
    asset: str | None = Field(description="Underlying asset ticker if any, e.g. BTC")
    search_terms: list[str] = Field(description="2-4 short literature search phrases about the target's drivers")
    families: list[
        Literal[
            "papers",
            "central_bank_research",
            "official_data",
            "physical",
            "prediction_markets",
            "exchange",
            "company",
            "historical_analogues",
        ]
    ] = Field(description="Source families relevant to this target")
    news_query: str | None = Field(description="One short news search query about the target's drivers")
    competing_hypotheses: list[str] = Field(description="At most 3 alternative explanations, if any")
    missing_information: list[str] = Field(
        description="Essential facts the message does not state, as short phrases such as 'threshold', "
        "'resolution date and time (UTC)', 'which price series', 'which market'"
    )
    notes: str = Field(description="Ambiguities and how the message was read, one or two sentences")


# A focused schema for US listings and perpetual-price targets. The macro and prediction
# market parser retains its original input vocabulary and recorded calls.
type PriceSource = Literal["binance", "hyperliquid", "yahoo", "fred", "bls", "eia"]
_PriceObservable = create_model("PriceObservable", __base__=ObservableDraft, source=(PriceSource, ...))
_PriceTarget = create_model("PriceTarget", __base__=TargetDraft, observable=(_PriceObservable | None, ...))
_PriceDraft = create_model("PriceDraft", __base__=ThesisDraft, target=(_PriceTarget, ...))


def parse_request_task(
    *, message: str, as_of_iso: str, as_of_weekday: str, market_links: list[dict[str, Any]]
) -> InferenceTask[ThesisDraft]:
    expanded = bool(
        re.search(r"\b(stock|shares?|equity|etf|yahoo|hyperliquid|hype|s&p 500)\b", message, re.I)
        or set(re.findall(r"[A-Z]+", message.upper())) & yahoo.US_SYMBOLS.keys()
        or any(n.lower() in message.lower() for n in yahoo.US_SYMBOLS.values())
    )
    guide = (
        "Use yahoo for a US stock or ETF ticker with daily frequency and its regular session close. "
        "Keep explicit times as stated. Code checks the exchange calendar including early closes. "
        "Do not assume or comment on session hours. "
        "Use hyperliquid for a perpetual price, coin only, hourly or daily UTC candle close. Use binance for crypto spot. "
        if expanded
        else "Observables come only from binance, fred, bls or eia. "
    )
    mappings = "; ".join(f"{k} -> {v}" for k, v in SERIES_GUIDE)
    return InferenceTask(
        name="thesislab.parse_request",
        prompt_version=PARSE_VERSION,
        system=PARSE_SYSTEM,
        instructions=(
            "Turn the message into a ThesisLab request draft. A threshold target compares one observable series "
            "with a number at one instant (the resolution time); a binary_event target is a yes/no event priced by a "
            "prediction market. " + guide + "Well-known mappings you may "
            f"apply without the message naming the series id: {mappings}. Any other series only if the message "
            "names its id. "
            + KALSHI_TICKER_GUIDE
            + " market_links lists links and tickers that code found in the message; pick the decision_market from "
            "them or from a ticker written in the message, copying the id exactly. Never construct a ticker. "
            "Resolve relative dates ('tonight', 'Friday', 'end of the year') against as_of"
            + (
                ". "
                if expanded
                else "; 'tonight' or 'today's close' for US markets means 16:00 ET, which is 21:00 UTC in winter. "
            )
            + "When a date has no time: daily "
            "official series (EIA, FRED) use 23:59 UTC of that date; for crypto leave resolution_time_utc null and "
            "list 'resolution time of day (UTC)' in missing_information. ThesisLab observes the level at one instant: "
            "if the message says 'by'/'before' a date, use that date and say in notes that touching earlier is not "
            "modelled. Put thresholds in the units the source reports (percent changes in percent, prices in "
            "dollars; '$50k' is 50000). Never fill a threshold, date, series, ticker or capital by assumption; "
            "leave it null and list it in missing_information. Set forecastable=false only when nothing in the "
            "message could be resolved as yes or no."
        ),
        input={
            "message": message,
            "as_of": as_of_iso,
            "as_of_weekday": as_of_weekday,
            "market_links": market_links,
        },
        output_model=_PriceDraft if expanded else ThesisDraft,
        max_tokens=2500,
    )
