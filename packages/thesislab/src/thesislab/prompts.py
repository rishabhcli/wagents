"""ThesisLab inference tasks. Language work only; every number in a decision comes from code.

Inputs are mode-invariant (no data-status labels, fixture ids, latencies or request ids) so
recorded model outputs replay exactly in fixture mode.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field
from snowbank_core.inference import InferenceTask

FRAME_VERSION = "thesislab.frame.2026-12-18.1"
EXTRACT_VERSION = "thesislab.extract.2026-12-18.3"
NARRATIVE_VERSION = "thesislab.narrative.2026-12-18.2"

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
