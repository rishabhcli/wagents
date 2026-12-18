"""MarketGrid product service."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar

from snowbank_core.chat.types import ChatSummary, FormFieldSpec, WatchSpec
from snowbank_core.errors import RequestValidationError
from snowbank_core.logging import get_logger, log_event
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ValidationIssue
from snowbank_core.service import ProductService, extract_json_object
from snowbank_core.validation import issue

from marketgrid import __version__, chat
from marketgrid.pipeline import Pipeline
from marketgrid.registry import ASSETS, VENUE_KINDS, canonical_asset, parse_explicit_symbol
from marketgrid.render import render
from marketgrid.schemas import SCHEMA_VERSION, InstrumentKind, MarketGridRequest, MarketGridResponse, Venue

_KALSHI_TICKER = re.compile(r"^[A-Z0-9]+(-[A-Z0-9.]+){0,3}$")
_LOG = get_logger("marketgrid.service")


class MarketGridService(ProductService[MarketGridRequest, MarketGridResponse]):
    product: ClassVar[str] = "marketgrid"
    version: ClassVar[str] = __version__
    schema_version: ClassVar[str] = SCHEMA_VERSION
    request_model = MarketGridRequest
    response_model = MarketGridResponse
    package_root: ClassVar[Path] = Path(__file__).resolve().parents[2]
    discovery_example: ClassVar[str] = (
        "SpreadHawk example with simulated ETH quotes. Coinbase $3,000, Kraken $3,003, both 2 seconds old. "
        "The gap is $3 or 10 basis points relative to Coinbase, before fees. If Kraken is 90 seconds old "
        "and your freshness limit is 30 seconds, discard the comparison."
    )
    description: ClassVar[str] = (
        "MarketGrid compares crypto spot, perpetuals, options, US stocks, issuer filings, oracles and event "
        "contracts. Each snapshot reports sources, data age, price conflicts, settlement terms and conditions "
        "that would invalidate the comparison."
    )

    def validate_semantics(self, request: MarketGridRequest) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if not (request.question or request.instruments or request.assets):
            issues.append(issue("<root>", "provide a question, at least one instrument, or at least one asset"))
        for i, a in enumerate(request.assets):
            if a not in ASSETS and canonical_asset(a) is None:
                issues.append(
                    issue(f"assets[{i}]", f"unknown asset '{a}'; supported: {', '.join(sorted(ASSETS))}", value=a)
                )
        for i, spec in enumerate(request.instruments):
            if spec.symbol and not spec.venue:
                issues.append(
                    issue(f"instruments[{i}].venue", "a venue is required when symbol is given", value=spec.symbol)
                )
                continue
            if spec.venue and spec.symbol:
                kind, _ = parse_explicit_symbol(spec.venue, spec.symbol)
                if (
                    spec.kind
                    and spec.kind is not kind
                    and not (spec.kind is InstrumentKind.PERPETUAL and kind is InstrumentKind.INDEX)
                ):
                    issues.append(
                        issue(
                            f"instruments[{i}].kind",
                            f"symbol '{spec.symbol}' on {spec.venue.value} is a {kind.value}, not {spec.kind.value}",
                            value=spec.kind.value,
                        )
                    )
                if spec.venue is Venue.KALSHI and not _KALSHI_TICKER.match(spec.symbol.upper()):
                    issues.append(
                        issue(f"instruments[{i}].symbol", "not a Kalshi series or market ticker", value=spec.symbol)
                    )
                if spec.venue is Venue.AGENTVERSE and not spec.symbol.startswith("agent1"):
                    issues.append(
                        issue(
                            f"instruments[{i}].symbol",
                            "Agentverse symbols are agent addresses (agent1...)",
                            value=spec.symbol,
                        )
                    )
                nets = VENUE_KINDS.get(spec.venue, {}).get(kind, ())
                if spec.network and nets and spec.network not in nets:
                    issues.append(
                        issue(
                            f"instruments[{i}].network",
                            f"{spec.venue.value} {kind.value} is available on {[n.value for n in nets if n]}",
                            value=spec.network.value,
                        )
                    )
        if request.decision_deadline and request.as_of and request.decision_deadline <= request.as_of:
            issues.append(issue("decision_deadline", "must be after as_of", value=str(request.decision_deadline)))
        if (
            request.compare_to
            and request.compare_to != "last"
            and not re.fullmatch(r"[a-z]{3}-[0-9a-f]{20}", request.compare_to)
        ):
            issues.append(
                issue(
                    "compare_to",
                    "use 'last' or an earlier request_id such as mar-0123456789abcdef0123",
                    value=request.compare_to,
                )
            )
        return issues

    def execute(self, request: MarketGridRequest, ctx: RunContext) -> MarketGridResponse:
        return Pipeline(request, ctx, self.audit, self.request_hash(request)).run()

    def render_markdown(self, response: MarketGridResponse) -> str:
        return render(response)

    # -- chat (Agent Chat Protocol / ASI:One); see marketgrid.chat -----------------------------------------------
    starter_prompts: ClassVar[tuple[str, ...]] = chat.STARTER_PROMPTS

    def draft_from_text(self, text: str) -> dict[str, Any]:
        """JSON (raw or fenced) as is; otherwise the question plus instruments from market links, an Agentverse
        agent check for ``agent1q…`` addresses, or a settlement-only request for "normalize this contract: …"."""
        payload = extract_json_object(text)
        if payload is not None:
            return payload
        return chat.draft_from_text(text)

    def chat_summary(self, response: MarketGridResponse) -> ChatSummary:
        return chat.chat_summary(response, self.watch_spec(response))

    def form_fields(self) -> list[FormFieldSpec]:
        return list(chat.FORM_FIELDS)

    def estimate_seconds(self, request: MarketGridRequest) -> int:
        return chat.estimate_seconds(request)

    def estimate_chat_seconds(self, request: MarketGridRequest) -> int:
        return chat.estimate_seconds(request, chat=True)

    def chat_defaults(self, request: MarketGridRequest) -> MarketGridRequest:
        return chat.chat_defaults(request)

    def watch_spec(self, response: MarketGridResponse) -> WatchSpec | None:
        """Watch conditions from the response; the re-check request starts from the audited original request when
        it is on record (exact freshness, notional and allowlist settings), else from the response itself."""
        original = None
        if self.audit is not None:
            record = self.audit.load(response.metadata.request_id)
            if record and isinstance(record.get("request"), dict):
                original = record["request"]
        spec = chat.watch_spec(response, original)
        if spec is None:
            return None
        try:
            self.parse_request(spec.recheck_request)
        except RequestValidationError as exc:
            log_event(
                _LOG, 30, "watch recheck request invalid", request_id=response.metadata.request_id, error=str(exc)
            )
            return None
        return spec
