"""Inference tasks used by PositionForge (language work only).

The model reads venue rule text, the buyer's free-text constraints and chat requests, and writes
explanations. It never sets sizes, prices, probabilities, fills or P&L: every number it returns is
either quote-verified against the input text or checked against computed facts before use.

Inputs are mode-invariant (no data-status labels, fixture ids, request ids or wall-clock times
other than ``as_of``) so recorded outputs replay deterministically.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model
from snowbank_core.inference import InferenceTask
from snowbank_core.marketdata import yahoo

from positionforge.schemas import Venue

PROMPT_VERSION = "2026-12-18.3"

SYSTEM = (
    "You are the language component of PositionForge, a paper-trading portfolio construction engine. "
    "You read contract rule text, trading constraints and requests, and you explain computed results. "
    "You never invent prices, probabilities, sizes, fills, fees or P&L. You use only what is in <input>. "
    "When the input does not support a field, return null and record the gap; never guess. Quotes must be "
    "copied verbatim (character for character) from the input text."
)


class _Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------------------------
# settlement terms
# ---------------------------------------------------------------------------------------------
class QuoteDraft(_Out):
    field: str = Field(description="Which output field the quote supports, e.g. 'strike'")
    quote: str = Field(description="Verbatim excerpt from the rule text")


class TermsDraft(_Out):
    underlying: str | None = Field(description="Asset ticker the contract references (e.g. BTC), or null")
    reference_index: str | None = Field(description="Exact price series used for settlement, as named in the text")
    settlement_source: str | None = Field(description="Organisation or venue publishing that series")
    comparator: Literal["above", "above_or_equal", "below", "below_or_equal", "between", "event", "other"] | None
    strike: float | None = Field(description="Threshold price for price contracts, exactly as written")
    strike_upper: float | None = None
    settlement_time_utc: str | None = Field(
        description="ISO-8601 UTC instant at which the settlement value is observed (convert ET/EST using the date)"
    )
    averaging_window_seconds: int | None = Field(description="Length of any averaging window, in seconds")
    early_close_possible: bool | None = None
    ambiguities: list[str] = Field(description="Anything unclear or missing that could change the outcome")
    quotes: list[QuoteDraft]


def terms_task(*, venue: str, symbol: str, rule_text: str, structured: dict[str, Any]) -> InferenceTask[TermsDraft]:
    return InferenceTask(
        name="positionforge.extract_terms",
        prompt_version=PROMPT_VERSION,
        system=SYSTEM,
        instructions=(
            "Extract the settlement terms of this binary contract. Identify: the underlying asset; the exact "
            "reference index or price series; who publishes it; the comparator; the strike(s); the UTC instant "
            "when the settlement value is observed; any averaging window; whether the market can close early. "
            "Support every non-null field with at least one verbatim quote whose 'field' names it. Eastern time: "
            "EST is UTC-5 and ET in December is UTC-5. If the event is not about a price threshold, use "
            "comparator 'event' and leave strike null. List real ambiguities (e.g. no named source, conflicting "
            "times, index vs exchange price) instead of resolving them by assumption."
        ),
        input={"venue": venue, "symbol": symbol, "rule_text": rule_text, "structured_fields": structured},
        output_model=TermsDraft,
        max_tokens=2500,
    )


# ---------------------------------------------------------------------------------------------
# free-text constraints
# ---------------------------------------------------------------------------------------------
class ConstraintDraft(_Out):
    max_loss_per_position_pct: float | None = Field(description="Max loss per position/idea as a fraction (0.05 = 5%)")
    max_position_pct: float | None = Field(description="Max size per position as a fraction of capital")
    max_drawdown_pct: float | None = Field(description="Max portfolio drawdown as a fraction of capital")
    max_gross_leverage: float | None = None
    close_all_by_utc: str | None = Field(description="ISO-8601 UTC deadline to close everything, resolved from as_of")
    stop_loss_pct: float | None = Field(description="Per-position stop distance as a fraction of notional")
    take_profit_pct: float | None = None
    max_slippage_bps: float | None = None
    excluded_venues: list[str] = Field(description="Venues the buyer refuses, as written")
    unparsed: list[str] = Field(description="Constraints that do not map to a field, quoted")
    quotes: list[QuoteDraft]


def constraints_task(*, text: str, as_of_iso: str, as_of_weekday: str, timezone: str) -> InferenceTask[ConstraintDraft]:
    return InferenceTask(
        name="positionforge.parse_constraints",
        prompt_version=PROMPT_VERSION,
        system=SYSTEM,
        instructions=(
            "Map the buyer's trading constraints to fields. Percentages become fractions (5% -> 0.05). "
            "'Risk no more than X per idea/trade' is max_loss_per_position_pct. 'Close everything by <day>' is "
            "close_all_by_utc: resolve the day relative to as_of in the given timezone at 16:00 local time unless "
            "a time is stated, then convert to UTC. Support every non-null field with a verbatim quote. Put anything "
            "you cannot map in 'unparsed'. Do not invent constraints that are not in the text."
        ),
        input={"constraints_text": text, "as_of": as_of_iso, "as_of_weekday": as_of_weekday, "timezone": timezone},
        output_model=ConstraintDraft,
        max_tokens=1500,
    )


# ---------------------------------------------------------------------------------------------
# chat request parsing
# ---------------------------------------------------------------------------------------------
class InstrumentDraft(_Out):
    id: str = Field(description="short lowercase label, e.g. btc_perp")
    venue: Literal["riverbit_testnet", "1024ex_testnet", "1024ex_mainnet", "kalshi", "polymarket", "binance"]
    symbol: str = Field(description="Venue symbol exactly as the buyer wrote it")
    kind: Literal["perpetual", "binary", "reference"] | None = None
    allowed_sides: list[Literal["long", "short", "yes", "no"]] | None = None


class ProbabilityDraft(_Out):
    instrument_id: str
    probability: float = Field(description="Probability as a fraction between 0 and 1, e.g. 0.62")
    source: str


class PriceViewDraft(_Out):
    underlying: str
    expected_return: float | None = Field(description="Simple return as a fraction, e.g. 0.01 for +1%")
    volatility_annualized: float | None = Field(description="Annualised volatility as a fraction, e.g. 0.55")
    source: str


class HedgeDraft(_Out):
    primary: str
    hedge: str
    relation: Literal["protective", "offset_same_event"]


class RequestDraft(_Out):
    portfolio_name: str
    capital: float | None
    currency: Literal["USD", "USDC", "USDT"] | None
    instruments: list[InstrumentDraft]
    probability_views: list[ProbabilityDraft]
    price_views: list[PriceViewDraft]
    max_drawdown_pct: float | None = Field(description="Fraction of capital, e.g. 0.05 for 5%")
    max_position_pct: float | None = Field(description="Fraction of capital per position, e.g. 0.4 for 40%")
    horizon_end_utc: str | None
    decision_deadline_utc: str | None
    execution_mode: str | None
    hedges: list[HedgeDraft]
    constraints_text: str | None = Field(description="Any remaining free-text constraints, verbatim")
    missing_information: list[str] = Field(description="Required facts the message does not provide")


_PublicInstrument = create_model("PublicInstrument", __base__=InstrumentDraft, venue=(Venue, ...))
_PublicDraft = create_model("PublicDraft", __base__=RequestDraft, instruments=(list[_PublicInstrument], ...))


def request_task(*, text: str, as_of_iso: str) -> InferenceTask[RequestDraft]:
    extended = bool(
        re.search(
            r"\b(hyperliquid|coinbase|kraken|deribit|yahoo|stocks?|equity|shares?|etf|hype|nvda|aapl|amd)\b", text, re.I
        )
        or set(re.findall(r"[A-Z]+", text.upper())) & yahoo.US_SYMBOLS.keys()
    )
    extra = (
        "Hyperliquid perpetuals use ETH or an equity contract like xyz:NVDA and are paper only. Coinbase and Kraken spot, Deribit USD indices "
        "and Yahoo stock tickers are reference only. Use equity perpetuals only when explicitly requested. Never turn a stock into a perp. "
        if extended
        else ""
    )
    return InferenceTask(
        name="positionforge.parse_request",
        prompt_version=PROMPT_VERSION,
        system=SYSTEM,
        instructions=(
            extra + "Turn the buyer's message into a structured PositionForge request draft. Venues: riverbit_testnet "
            "(perps, symbol like BTC), 1024ex_testnet / 1024ex_mainnet (perps like BTC-USDC or numeric event "
            "market ids), kalshi (market tickers like KXBTCD-26DEC1817-T44999.99, or EVENT@STRIKE), polymarket "
            "(market slugs), binance (reference symbols like BTCUSDT). Copy symbols exactly; for a pasted Kalshi "
            "or Polymarket link use the ticker or slug in it. When the buyer names a Kalshi daily crypto contract "
            "in words, build EVENT@STRIKE: the event is the series (KXBTCD for BTC, KXETHD for ETH), a hyphen and "
            "YYMONDDHH for the contract's New York date and 24-hour New York hour (5pm ET on 2026-12-18 is "
            "KXBTCD-26DEC1817), and STRIKE is the stated price as a plain number (KXBTCD-26DEC1817@44500); 'the "
            "nearest contract' means the strike nearest the stated price. When the buyer names a Polymarket daily "
            "crypto market in words, build its slug the way Polymarket writes them, e.g. "
            "bitcoin-above-44k-on-december-19-2026. Put every hedge the buyer asks for in hedges (primary = the "
            "exposure being protected, hedge = the protecting instrument). Set allowed_sides only when the buyer "
            "states a direction. Set execution_mode only to 'paper' or 'testnet' and only when the buyer says so. "
            "Probabilities are fractions. Resolve relative dates and times against as_of; ET is UTC-5 in winter "
            "(EST) and UTC-4 in summer (EDT). Leave a field null when the message does not state it and list it in "
            "missing_information in a few words (e.g. 'capital', 'max drawdown', 'probability for kalshi_btc'); "
            "never fill capital, limits or probabilities by assumption."
        ),
        input={"message": text, "as_of": as_of_iso},
        output_model=_PublicDraft if extended else RequestDraft,
        max_tokens=3000,
    )


# ---------------------------------------------------------------------------------------------
# narrative
# ---------------------------------------------------------------------------------------------
class PortfolioNarrative(_Out):
    summary: str = Field(description="3-5 sentences: what the portfolio does and why, citing only provided numbers")
    hedge_reasoning: str = Field(description="Why each hedge is valid, proxy or rejected, citing the stated reasons")
    key_risks: list[str] = Field(description="2-5 concrete risks drawn from the facts")
    plan_changes_if: str = Field(description="Which trigger levels or term changes would change the plan")


def narrative_task(facts: dict[str, Any], feedback: list[str]) -> InferenceTask[PortfolioNarrative]:
    extra = ""
    if feedback:
        extra = (
            " Your previous draft used numbers that are not in the facts: "
            + ", ".join(feedback)
            + ". Remove them or replace them with numbers that appear in the facts."
        )
    return InferenceTask(
        name="positionforge.narrative",
        prompt_version=PROMPT_VERSION,
        system=SYSTEM,
        instructions=(
            "Write the portfolio explanation for a trader. Use only numbers that appear in the facts, written the "
            "same way or as a percentage of the same value; do not compute new numbers (no sums, differences or "
            "ratios). Say plainly when the decision is no position or a rejection, and give the stated reason first. "
            "Name the execution mode. Describe each leg by its stated role: hedge legs are protection bought at an "
            "expected cost, not bets on their own. Write plain trading prose: never mention field names, arrays, "
            "JSON or 'the facts'. When no hedge was requested, say so in one sentence. Keep each key risk distinct "
            "and do not repeat the summary." + extra
        ),
        input={"facts": facts},
        output_model=PortfolioNarrative,
        max_tokens=1800,
    )
