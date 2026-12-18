"""MarketGrid inference tasks (language work only).

Inputs are mode-invariant: substantive content only, never data-status labels, cache ages,
request ids or wall-clock times other than ``as_of``.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field
from snowbank_core.inference import InferenceTask

PROMPT_VERSION = "2026-12-18.1"
NARRATIVE_PROMPT_VERSION = "2026-12-18.2"  # funding as apr_pct, ISO times, agent metrics

SYSTEM = (
    "You are MarketGrid's language layer inside a market-data terminal used by trading agents. "
    "You only interpret language: requests, contract names and settlement rules, and you explain "
    "numbers that deterministic code has already computed. You never invent prices, probabilities, "
    "timestamps, venues or contract identifiers. When the input does not contain something, say so in the "
    "designated field instead of guessing. Output strictly valid JSON for the schema."
)


# -- 1. request parsing ------------------------------------------------------------------------
class ParsedInstrumentHint(BaseModel):
    phrase: str = Field(description="The words in the question that describe this instrument")
    asset: str | None = Field(default=None, description="Ticker from known_assets, or null")
    venue: str | None = Field(default=None, description="Venue id from known_venues, or null")
    kind: Literal["perpetual", "spot", "event_contract", "oracle", "index", "agent", "any"] | None = None
    network: Literal["mainnet", "testnet"] | None = None


class ParsedRequest(BaseModel):
    assets: list[str] = Field(description="Tickers from known_assets mentioned or clearly implied")
    venues: list[str] = Field(description="Venue ids from known_venues the user names; empty if none named")
    fields: list[str] = Field(description="Field ids from allowed_fields the question asks about")
    instruments: list[ParsedInstrumentHint]
    comparison: Literal["none", "cross_venue", "reference"] | None = None
    decision_deadline_iso: str | None = Field(
        default=None,
        description="UTC ISO-8601 deadline only if the question states one; resolve relative phrases "
        "against as_of and the stated timezone (ET means America/New_York)",
    )
    deadline_phrase: str | None = Field(default=None, description="The exact words that state the deadline")
    window_hours: float | None = Field(default=None, description="Look-back window in hours if stated")
    strike_hints: list[float] = Field(default_factory=list, description="Price thresholds written in the question")
    unsupported: list[str] = Field(
        default_factory=list,
        description="Parts of the question a market-data terminal cannot answer (e.g. trade advice)",
    )
    notes: str | None = None


def parse_request_task(question: str, as_of: str, context: dict[str, Any]) -> InferenceTask[ParsedRequest]:
    return InferenceTask(
        name="marketgrid.parse_request",
        prompt_version=PROMPT_VERSION,
        system=SYSTEM,
        instructions=(
            "Parse the buyer's market question into a structured market-data query.\n"
            "- assets: tickers from known_assets only (map 'bitcoin' to BTC, 'ether' to ETH).\n"
            "- venues: ids from known_venues that the question names. Do not add venues it does not name.\n"
            "- fields: ids from allowed_fields. 'odds', 'chance', 'probability', 'kalshi', 'polymarket' imply "
            "odds and settlement_rules; 'funding' implies funding; 'book', 'depth', 'slippage' imply order_book "
            "and liquidity; 'vol' implies volatility; 'oracle', 'index', 'chainlink' imply oracle.\n"
            "- instruments: one entry per instrument phrase.\n"
            "- decision_deadline_iso: only when the question gives a deadline; convert to UTC using as_of for "
            "relative days. Leave null otherwise.\n"
            "- strike_hints: numbers the question uses as price thresholds (e.g. '45k' -> 45000).\n"
            "- unsupported: requests for trading advice or anything that is not market data."
        ),
        input={"question": question, "as_of": as_of, **context},
        output_model=ParsedRequest,
        max_tokens=2000,
    )


# -- 2. contract matching ------------------------------------------------------------------------
class ContractMatch(BaseModel):
    candidate_id: str = Field(description="Exactly one of the candidate ids")
    relevance: Literal["direct", "related"]
    reason: str


class ContractMatches(BaseModel):
    matches: list[ContractMatch]
    unmatched_needs: list[str] = Field(default_factory=list, description="Parts of the request no candidate satisfies")


def match_contracts_task(
    need: dict[str, Any], candidates: list[dict[str, Any]], limit: int
) -> InferenceTask[ContractMatches]:
    return InferenceTask(
        name="marketgrid.match_contracts",
        prompt_version=PROMPT_VERSION,
        system=SYSTEM,
        instructions=(
            f"Select at most {limit} candidate event contracts that answer the need. Use only candidate_id values "
            "that appear in candidates. 'direct' means the contract's outcome is about the requested asset's price "
            "or event in the requested window; 'related' means it concerns the asset but a different question. "
            "Prefer direct matches. If none fit, return an empty list and explain in unmatched_needs."
        ),
        input={"need": need, "candidates": candidates},
        output_model=ContractMatches,
        max_tokens=1500,
    )


# -- 3. settlement extraction ------------------------------------------------------------------------
class RuleQuote(BaseModel):
    field: Literal["settlement_source", "settlement_time", "averaging_window", "strike", "outcome_condition"]
    text: str = Field(description="A verbatim passage copied from rules_text")


class SettlementExtraction(BaseModel):
    underlying: str | None = Field(default=None, description="Asset ticker the outcome depends on, if any")
    comparison: Literal["above", "below", "between", "up_or_down", "event", "other"]
    strike: float | None = None
    strike_upper: float | None = None
    outcome_condition: str = Field(description="One plain sentence: what makes the contract pay YES")
    settlement_source: str | None = Field(default=None, description="Named data source that decides the outcome")
    settlement_time_text: str | None = Field(default=None, description="The time as written in the rules")
    settlement_time_iso: str | None = Field(
        default=None, description="UTC ISO-8601 instant of the observation, only if determinable from the input"
    )
    averaging_window_seconds: int | None = Field(
        default=None, description="Length of any averaging window in seconds; null if the price is a single print"
    )
    quotes: list[RuleQuote] = Field(description="Verbatim supporting passages for each extracted field")
    ambiguities: list[str] = Field(default_factory=list, description="Unclear or missing settlement terms")


def extract_settlement_task(contract: dict[str, Any]) -> InferenceTask[SettlementExtraction]:
    return InferenceTask(
        name="marketgrid.extract_settlement",
        prompt_version=PROMPT_VERSION,
        system=SYSTEM,
        instructions=(
            "Extract the settlement terms of this event contract from rules_text, using structured_fields only to "
            "resolve dates and timezones. Copy every supporting passage verbatim from rules_text into quotes "
            "(exact characters, no paraphrase). EST/ET means America/New_York. If the rules do not state a source, "
            "time, window or strike, return null for it and add an ambiguity. Note edge cases such as early close, "
            "data-source outages or revisions as ambiguities."
        ),
        input={"contract": contract},
        output_model=SettlementExtraction,
        max_tokens=2500,
    )


# -- 4. narrative ------------------------------------------------------------------------------------
class SnapshotNarrative(BaseModel):
    headline: str = Field(description="One line, at most 20 words")
    summary: str = Field(description="3 to 6 sentences on what the snapshot shows")
    what_changed: str | None = Field(default=None, description="Only when 'changes' are present in the facts")
    caveats: list[str] = Field(default_factory=list, description="Up to 4 limitations a trader must know")


def narrative_task(facts: dict[str, Any], feedback: list[str]) -> InferenceTask[SnapshotNarrative]:
    extra = ""
    if feedback:
        extra = (
            "\nA previous draft used numbers that are not in the facts: "
            + ", ".join(feedback)
            + ". Remove them or replace them with numbers that appear in the facts."
        )
    return InferenceTask(
        name="marketgrid.narrative",
        prompt_version=NARRATIVE_PROMPT_VERSION,
        system=SYSTEM,
        instructions=(
            "Explain this market snapshot to a trader. Use only numbers that appear in facts, written with the same "
            "or fewer decimals; do not compute new numbers, differences or percentages. Write funding with the "
            "apr_pct values (percent per year). Write times exactly as they appear in facts (ISO 8601, UTC). "
            "Mention stale or conflicting feeds, settlement-term differences between event contracts, agent "
            "reliability metrics when present, and whether the evidence is sufficient. "
            "Do not give trading advice." + extra
        ),
        input={"facts": facts},
        output_model=SnapshotNarrative,
        max_tokens=1800,
    )
