"""PositionForge product service (CLI, local HTTP API and uAgent all route through here)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any, ClassVar

from snowbank_core.errors import RequestValidationError
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ValidationIssue
from snowbank_core.service import ProductService, extract_json_object
from snowbank_core.timeutil import parse_timestamp
from snowbank_core.validation import issue

from positionforge import __version__
from positionforge.adapters.ex1024 import is_perp_symbol
from positionforge.execution.safety import check_mode
from positionforge.pipeline import Pipeline
from positionforge.prompts import RequestDraft, request_task
from positionforge.render import render_markdown
from positionforge.schemas import (
    SCHEMA_VERSION,
    InstrumentKind,
    PositionForgeRequest,
    PositionForgeResponse,
    Side,
    Venue,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
PERP_VENUES = {Venue.RIVERBIT_TESTNET}


class PositionForgeService(ProductService[PositionForgeRequest, PositionForgeResponse]):
    product: ClassVar[str] = "positionforge"
    version: ClassVar[str] = __version__
    schema_version: ClassVar[str] = SCHEMA_VERSION
    request_model = PositionForgeRequest
    response_model = PositionForgeResponse
    package_root: ClassVar[Path] = PACKAGE_ROOT
    description: ClassVar[str] = (
        "PositionForge builds and paper-executes a constrained portfolio across perpetuals and binary event "
        "contracts from your own views: joint scenarios, hedge validation, capped Kelly / CVaR sizing, exact "
        "orders, fill and settlement ledger. Paper or testnet only."
    )

    # ------------------------------------------------------------------------------------------
    def validate_semantics(self, request: PositionForgeRequest) -> list[ValidationIssue]:
        check_mode(request.execution.mode)  # raises ExecutionForbidden for anything but paper/testnet
        issues: list[ValidationIssue] = []
        ids = {i.id: i for i in request.instruments}
        as_of = request.as_of or datetime.now(UTC)

        def kind_of(iid: str) -> InstrumentKind | None:
            ref = ids.get(iid)
            if ref is None:
                return None
            if ref.kind is not None:
                return ref.kind
            if ref.venue in PERP_VENUES:
                return InstrumentKind.PERPETUAL
            if ref.venue is Venue.BINANCE:
                return InstrumentKind.REFERENCE
            if ref.venue in (Venue.EX1024_TESTNET, Venue.EX1024_MAINNET):
                return InstrumentKind.PERPETUAL if is_perp_symbol(ref.symbol) else InstrumentKind.BINARY
            return InstrumentKind.BINARY

        for i, ref in enumerate(request.instruments):
            k = kind_of(ref.id)
            if ref.venue is Venue.BINANCE and ref.tradable and ref.kind not in (None, InstrumentKind.REFERENCE):
                issues.append(issue(f"instruments[{i}].kind", "Binance is a reference source and cannot be traded"))
            if ref.venue is Venue.RIVERBIT_TESTNET and k is InstrumentKind.BINARY:
                issues.append(issue(f"instruments[{i}].kind", "Riverbit lists perpetuals only"))
            if ref.allowed_sides and k is not None:
                valid = {
                    InstrumentKind.PERPETUAL: {Side.LONG, Side.SHORT},
                    InstrumentKind.BINARY: {Side.YES, Side.NO},
                    InstrumentKind.REFERENCE: set(),
                }[k]
                bad = [s.value for s in ref.allowed_sides if s not in valid]
                if bad:
                    issues.append(
                        issue(f"instruments[{i}].allowed_sides", f"sides {bad} are invalid for a {k.value} instrument")
                    )
        for i, v in enumerate(request.probability_views):
            if v.instrument_id not in ids:
                issues.append(
                    issue(f"probability_views[{i}].instrument_id", f"unknown instrument id '{v.instrument_id}'")
                )
            elif kind_of(v.instrument_id) is not InstrumentKind.BINARY:
                issues.append(
                    issue(f"probability_views[{i}].instrument_id", "probability views apply to binary contracts only")
                )
            if v.probability in (0.0, 1.0):
                issues.append(
                    issue(
                        f"probability_views[{i}].probability",
                        "certainty (0 or 1) cannot be sized: use a probability strictly between 0 and 1",
                        value=v.probability,
                    )
                )
        seen = set()
        for i, v in enumerate(request.probability_views):
            if v.instrument_id in seen:
                issues.append(issue(f"probability_views[{i}].instrument_id", "duplicate view for the same instrument"))
            seen.add(v.instrument_id)
        for i, pv in enumerate(request.price_views):
            prices = [a.price for a in pv.anchors]
            probs = [a.probability_above for a in sorted(pv.anchors, key=lambda a: a.price)]
            if any(b > a + 1e-12 for a, b in pairwise(probs)):
                issues.append(
                    issue(f"price_views[{i}].anchors", "P(price >= K) must not increase as K increases", value=prices)
                )
        lim = request.limits
        if lim.max_loss_per_position_pct is not None and lim.max_loss_per_position_pct > lim.max_drawdown_pct:
            issues.append(
                issue(
                    "limits.max_loss_per_position_pct",
                    f"per-position loss budget {lim.max_loss_per_position_pct:g} exceeds max_drawdown_pct {lim.max_drawdown_pct:g}",
                )
            )
        if lim.max_position_pct > lim.max_concentration_pct:
            issues.append(
                issue(
                    "limits.max_position_pct",
                    f"max_position_pct {lim.max_position_pct:g} exceeds max_concentration_pct {lim.max_concentration_pct:g}: "
                    "conflicting limits",
                )
            )
        if request.allowed_venues is not None:
            for i, ref in enumerate(request.instruments):
                if ref.venue not in request.allowed_venues and ref.venue is not Venue.BINANCE and ref.tradable:
                    issues.append(issue(f"instruments[{i}].venue", f"venue {ref.venue.value} is not in allowed_venues"))
        if request.horizon.horizon_end <= as_of:
            issues.append(
                issue(
                    "horizon.horizon_end",
                    f"must be after as_of ({as_of.isoformat()})",
                    value=request.horizon.horizon_end.isoformat(),
                )
            )
        if request.horizon.horizon_end > as_of + timedelta(days=366):
            issues.append(issue("horizon.horizon_end", "horizons longer than one year are not supported"))
        if request.rules.time_stop is not None and request.rules.time_stop <= as_of:
            issues.append(issue("rules.time_stop", "must be after as_of"))
        for i, h in enumerate(request.rules.hedges):
            for field in ("primary", "hedge"):
                if getattr(h, field) not in ids:
                    issues.append(issue(f"rules.hedges[{i}].{field}", f"unknown instrument id '{getattr(h, field)}'"))
            if h.primary == h.hedge:
                issues.append(issue(f"rules.hedges[{i}]", "an instrument cannot hedge itself"))
        for i, fp in enumerate(request.fixed_positions or []):
            k = kind_of(fp.instrument_id)
            if k is None:
                issues.append(
                    issue(f"fixed_positions[{i}].instrument_id", f"unknown instrument id '{fp.instrument_id}'")
                )
            elif (k is InstrumentKind.PERPETUAL and fp.side not in (Side.LONG, Side.SHORT)) or (
                k is InstrumentKind.BINARY and fp.side not in (Side.YES, Side.NO)
            ):
                issues.append(
                    issue(f"fixed_positions[{i}].side", f"side {fp.side.value} is invalid for a {k.value} instrument")
                )
            elif k is InstrumentKind.BINARY and fp.size != int(fp.size):
                issues.append(issue(f"fixed_positions[{i}].size", "binary contracts trade in whole contracts"))
        tradable = [r for r in request.instruments if kind_of(r.id) is not InstrumentKind.REFERENCE and r.tradable]
        if not tradable:
            issues.append(issue("instruments", "at least one tradable (non-reference) instrument is required"))
        return issues

    def execute(self, request: PositionForgeRequest, ctx: RunContext) -> PositionForgeResponse:
        return Pipeline(request, ctx, transport=self.transport).run()

    def render_markdown(self, response: PositionForgeResponse) -> str:
        return render_markdown(response)

    # ------------------------------------------------------------------------------------------
    def request_from_text(self, text: str) -> PositionForgeRequest:
        payload = extract_json_object(text)
        if payload is not None:
            return self.parse_request(payload)
        ctx = self.new_context()
        try:
            now = ctx.clock.now()
            res = ctx.engine.run(request_task(text=text, as_of_iso=now.isoformat()))
        finally:
            ctx.close()
        if res.output is None:
            raise RequestValidationError(
                [
                    ValidationIssue(
                        field="<root>",
                        problem=f"could not parse the message without inference: {res.record.error}. "
                        "Send a JSON request (GET /v1/schema/request).",
                        code="inference_unavailable",
                    )
                ]
            )
        return self.parse_request(draft_to_request(res.output, now, text))


def _fraction(value: float) -> float:
    return value / 100.0 if 1.0 < value <= 100.0 else value


def draft_to_request(draft: RequestDraft, now: datetime, text: str) -> dict[str, Any]:
    """Assemble a request from a parsed chat draft. Missing essentials stay missing (validation names them)."""
    missing = list(draft.missing_information)
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "portfolio_name": draft.portfolio_name or "chat portfolio",
        "instruments": [i.model_dump(exclude_none=True) for i in draft.instruments],
        "probability_views": [
            {
                "instrument_id": v.instrument_id,
                "probability": v.probability,
                "source": v.source or "chat message",
                "as_of": now.isoformat(),
            }
            for v in draft.probability_views
        ],
        "price_views": [
            {
                "underlying": v.underlying,
                "expected_return": v.expected_return,
                "volatility_annualized": v.volatility_annualized,
                "source": v.source or "chat message",
                "as_of": now.isoformat(),
            }
            for v in draft.price_views
        ],
        "execution": {"mode": draft.execution_mode or "paper"},
        "rules": {
            "hedges": [h.model_dump() for h in draft.hedges],
            **({"constraints_text": draft.constraints_text} if draft.constraints_text else {}),
        },
        "as_of": now.isoformat(),
    }
    if draft.capital is not None:
        payload["capital"] = draft.capital
    if draft.currency:
        payload["currency"] = draft.currency
    limits: dict[str, Any] = {}
    # limits are fractions of capital (at most 1): a value in (1, 100] can only be a percentage
    if draft.max_drawdown_pct is not None:
        limits["max_drawdown_pct"] = _fraction(draft.max_drawdown_pct)
    if draft.max_position_pct is not None:
        limits["max_position_pct"] = _fraction(draft.max_position_pct)
    if limits:
        payload["limits"] = limits
    horizon_end = parse_timestamp(draft.horizon_end_utc)
    if horizon_end is not None:
        payload["horizon"] = {"horizon_end": horizon_end.isoformat()}
        deadline = parse_timestamp(draft.decision_deadline_utc)
        if deadline is not None:
            payload["horizon"]["decision_deadline"] = deadline.isoformat()
    if missing:
        payload["portfolio_name"] = f"{payload['portfolio_name']} (missing: {', '.join(missing)[:60]})"
    return payload
