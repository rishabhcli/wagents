"""MarketGrid product service."""

from __future__ import annotations

import re
from pathlib import Path
from typing import ClassVar

from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ValidationIssue
from snowbank_core.service import ProductService, extract_json_object
from snowbank_core.validation import issue

from marketgrid import __version__
from marketgrid.pipeline import Pipeline
from marketgrid.registry import ASSETS, VENUE_KINDS, canonical_asset, parse_explicit_symbol
from marketgrid.render import render
from marketgrid.schemas import SCHEMA_VERSION, InstrumentKind, MarketGridRequest, MarketGridResponse, Venue

_KALSHI_TICKER = re.compile(r"^[A-Z0-9]+(-[A-Z0-9.]+){0,3}$")


class MarketGridService(ProductService[MarketGridRequest, MarketGridResponse]):
    product: ClassVar[str] = "marketgrid"
    version: ClassVar[str] = __version__
    schema_version: ClassVar[str] = SCHEMA_VERSION
    request_model = MarketGridRequest
    response_model = MarketGridResponse
    package_root: ClassVar[Path] = Path(__file__).resolve().parents[2]
    description: ClassVar[str] = (
        "MarketGrid: a multi-source market terminal for agents. Normalizes perpetuals, spot, oracles and event "
        "contracts across Riverbit testnet, 1024EX, Kalshi, Polymarket, Binance, OKX and Chainlink into one "
        "timestamped, source-aware snapshot with staleness and conflict flags, settlement-rule interpretation and "
        "exact invalidation conditions."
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

    def request_from_text(self, text: str) -> MarketGridRequest:
        payload = extract_json_object(text)
        if payload is not None:
            return self.parse_request(payload)
        return self.parse_request({"question": text.strip()[:4000]})
