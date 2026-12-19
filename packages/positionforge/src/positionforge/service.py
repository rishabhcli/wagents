"""PositionForge product service (CLI, local HTTP API and uAgent all route through here)."""

from __future__ import annotations

import threading
from collections import OrderedDict
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any, ClassVar

from snowbank_core.chat.types import ChatSummary, ConsultRequest, ConsultResult, FormFieldSpec, WatchSpec
from snowbank_core.errors import RequestValidationError
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ValidationIssue
from snowbank_core.service import ProductService, extract_json_object
from snowbank_core.timeutil import parse_timestamp
from snowbank_core.validation import issue

from positionforge import __version__, chat, consult, riskguard
from positionforge.adapters import infer_kind
from positionforge.adapters.public import REFERENCE_VENUES
from positionforge.execution.safety import check_mode
from positionforge.ledger import find_by_request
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
    plan_sha256,
    request_sha256,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
PERP_VENUES = {Venue.RIVERBIT_TESTNET, Venue.HYPERLIQUID}


class PositionForgeService(ProductService[PositionForgeRequest, PositionForgeResponse]):
    product: ClassVar[str] = "positionforge"
    version: ClassVar[str] = __version__
    schema_version: ClassVar[str] = SCHEMA_VERSION
    request_model = PositionForgeRequest
    response_model = PositionForgeResponse
    package_root: ClassVar[Path] = PACKAGE_ROOT
    external_agent: ClassVar[str | None] = "riskguard"
    discovery_example: ClassVar[str] = (
        "CrashTest paper example. A 25% cap on $5,000 limits an unleveraged ETH long to $1,250. "
        "A 10% price drop costs $125 before fees, using half of a $250 drawdown budget. No order placed."
    )
    description: ClassVar[str] = (
        "PositionForge builds and paper-executes a constrained portfolio across perpetuals and binary event "
        "contracts from your own views: joint scenarios, hedge validation, capped Kelly / CVaR sizing, exact "
        "orders, fill and settlement ledger. Paper or testnet only."
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._recent: OrderedDict[str, PositionForgeRequest] = OrderedDict()
        self._recent_lock = threading.Lock()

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
            return infer_kind(ref)

        for i, ref in enumerate(request.instruments):
            k = kind_of(ref.id)
            if ref.venue in REFERENCE_VENUES and k is not InstrumentKind.REFERENCE:
                issues.append(
                    issue(
                        f"instruments[{i}].kind",
                        f"{ref.venue.value.title()} is a reference source and cannot be traded",
                    )
                )
            if ref.venue in PERP_VENUES and k is not InstrumentKind.PERPETUAL:
                issues.append(issue(f"instruments[{i}].kind", f"{ref.venue.value} lists perpetuals only"))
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
                if ref.venue not in request.allowed_venues and ref.venue not in REFERENCE_VENUES and ref.tradable:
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
            elif k is InstrumentKind.REFERENCE:
                issues.append(issue(f"fixed_positions[{i}].instrument_id", "Reference instruments cannot be traded"))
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

    def render_markdown(self, response: PositionForgeResponse) -> str:
        return render_markdown(response)

    # ------------------------------------------------------------------------------------------
    # chat entry and chat hooks (snowbank_core.chat); see positionforge.chat / positionforge.consult
    # ------------------------------------------------------------------------------------------
    starter_prompts: ClassVar[tuple[str, ...]] = chat.STARTER_PROMPTS

    def draft_from_text(self, text: str) -> dict[str, Any]:
        """Chat text -> unvalidated request payload (the model parses; missing facts stay missing).

        The draft may carry ``missing_information`` (the model's list of facts the message lacks);
        ``parse_request`` consumes it and names those facts next to any validation issue so a form
        card can ask for them. Pasted Kalshi/Polymarket links always become instruments.
        """
        payload = extract_json_object(text)
        if payload is not None:
            return payload
        ctx = self.new_context()
        try:
            now = ctx.clock.now()
            res = ctx.engine.run(request_task(text=text, as_of_iso=now.isoformat()))
        finally:
            ctx.close()
        if res.output is None:
            raise chat.inference_unavailable(res.record.error)
        draft = draft_to_request(res.output, now, text, mark_missing_in_name=False)
        missing = list(res.output.missing_information)
        chat.apply_market_links(draft, text, missing)
        chat.settle_execution_mode(draft)
        if missing:
            draft[chat.MISSING_KEY] = missing
        return draft

    def parse_request(self, payload: Any) -> PositionForgeRequest:
        payload, missing = chat.split_draft_extras(payload, datetime.now(UTC))
        try:
            return super().parse_request(payload)
        except RequestValidationError as exc:
            extra = chat.missing_issues(missing, exc.issues)
            if extra:
                raise RequestValidationError([*exc.issues, *extra]) from exc
            raise

    def execute(self, request: PositionForgeRequest, ctx: RunContext) -> PositionForgeResponse:
        self._remember(request)
        return Pipeline(request, ctx, transport=self.transport).run()

    def _remember(self, request: PositionForgeRequest) -> None:
        with self._recent_lock:
            self._recent[request_sha256(request)] = request
            while len(self._recent) > 128:
                self._recent.popitem(last=False)

    def request_for(self, response: PositionForgeResponse) -> PositionForgeRequest | None:
        """The request behind a response: this process's recent runs, else the audit record."""
        with self._recent_lock:
            hit = self._recent.get(response.metadata.input_sha256)
        if hit is not None:
            return hit
        record = self.audit.load(response.metadata.request_id) if self.audit is not None else None
        if not record or not isinstance(record.get("request"), dict):
            return None
        try:
            req = PositionForgeRequest.model_validate(record["request"])
        except ValueError:
            return None
        return req if request_sha256(req) == response.metadata.input_sha256 else None

    def form_fields(self) -> list[FormFieldSpec]:
        return list(chat.FORM_FIELDS)

    def chat_defaults(self, request: PositionForgeRequest) -> PositionForgeRequest:
        """Chat requests run plan-only (review first), except the one approved re-run of a reviewed plan.

        A request executes from chat only if ``execution.approved_plan`` names exactly this plan and no
        ledger exists for it yet; the pipeline enforces the same rule, so this is a convenience, not
        the safety check.
        """
        ex = request.execution
        if ex.submit and ex.approved_plan and ex.approved_plan == plan_sha256(request):
            root = self.settings.home / "positionforge" / "ledgers"
            if find_by_request(root, request_sha256(request)) is None:
                return request
        if not ex.submit and ex.approved_plan is None:
            return request
        plan = ex.model_copy(update={"submit": False, "approved_plan": None})
        return request.model_copy(update={"execution": plan})

    def estimate_seconds(self, request: PositionForgeRequest) -> int:
        return chat.estimate_seconds(request, self.settings.inference_mode)

    def estimate_chat_seconds(self, request: PositionForgeRequest) -> int:
        return chat.estimate_seconds(request, self.settings.inference_mode, chat=True)

    def chat_summary(self, response: PositionForgeResponse) -> ChatSummary:
        return chat.chat_summary(response, watchable=bool(chat.watch_conditions(response)))

    def watch_spec(self, response: PositionForgeResponse) -> WatchSpec | None:
        return chat.watch_spec(self.request_for(response), response)

    def plan_consultations(self, request: PositionForgeRequest) -> list[ConsultRequest]:
        return consult.plan_consultations(request)

    def apply_consultations(
        self, request: PositionForgeRequest, results: list[ConsultResult]
    ) -> tuple[PositionForgeRequest, list[str]]:
        return consult.apply_consultations(request, results)

    def external_check_prompt(self, request: PositionForgeRequest, response: PositionForgeResponse) -> str | None:
        return riskguard.audit_prompt(request, response)


def _fraction(value: float) -> float:
    return value / 100.0 if 1.0 < value <= 100.0 else value


_NON_BINARY_VENUES = {"riverbit_testnet", "hyperliquid", "coinbase", "kraken", "yahoo", "deribit", "binance"}


def _view_targets_binary(draft: RequestDraft, instrument_id: str) -> bool:
    """Keep a parsed probability view unless it clearly targets a non-binary instrument (model slip)."""
    from positionforge.schemas import _norm_instrument_id

    target = _norm_instrument_id(instrument_id)
    for inst in draft.instruments:
        if _norm_instrument_id(inst.id) == target:
            kind = getattr(inst, "kind", None)
            if kind is not None:
                return str(getattr(kind, "value", kind)).lower() == "binary"
            venue = str(getattr(inst.venue, "value", inst.venue)).lower()
            return venue not in _NON_BINARY_VENUES
    return True


def draft_to_request(
    draft: RequestDraft, now: datetime, text: str, *, mark_missing_in_name: bool = True
) -> dict[str, Any]:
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
            if _view_targets_binary(draft, v.instrument_id)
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
    _fill_stated_facts(payload, text, now)
    if missing and mark_missing_in_name and not payload.get("instruments"):
        payload["portfolio_name"] = f"{payload['portfolio_name']} (missing: {', '.join(missing)[:60]})"
    return payload


def _fill_stated_facts(payload: dict[str, Any], text: str, now: datetime) -> None:
    """Fill essentials the model left out but the message states verbatim (capital, one perp, limits).

    Only values written in the message are used; nothing is inferred or defaulted.
    """
    import re
    from datetime import timedelta

    t = text or ""
    if payload.get("capital") is None:
        m = re.search(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(k\b)?", t, re.I)
        if m:
            payload["capital"] = float(m.group(1).replace(",", "")) * (1000 if m.group(2) else 1)
    if not payload.get("instruments"):
        asset = re.search(r"\b(BTC|ETH|SOL)\b", t, re.I)
        venue = (
            "riverbit_testnet"
            if re.search(r"riverbit", t, re.I)
            else ("1024ex_testnet" if re.search(r"1024\s?ex", t, re.I) else None)
        )
        side = re.search(r"\b(long|short)\b", t, re.I)
        if asset and venue:
            coin = asset.group(1).upper()
            inst: dict[str, Any] = {
                "id": f"{coin.lower()}_perp",
                "venue": venue,
                "symbol": coin if venue == "riverbit_testnet" else f"{coin}-USDC",
                "kind": "perpetual",
            }
            if side:
                inst["allowed_sides"] = [side.group(1).lower()]
            payload["instruments"] = [inst]
    limits = payload.setdefault("limits", {})
    if "max_drawdown_pct" not in limits:
        m = re.search(
            r"(\d+(?:\.\d+)?)\s*%\s*(?:max(?:imum)?\s+)?drawdown|drawdown\D{0,12}(\d+(?:\.\d+)?)\s*%", t, re.I
        )
        if m:
            limits["max_drawdown_pct"] = float(m.group(1) or m.group(2)) / 100
    if "max_position_pct" not in limits:
        m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*position\s+cap|position\s+cap\D{0,12}(\d+(?:\.\d+)?)\s*%", t, re.I)
        if m:
            limits["max_position_pct"] = float(m.group(1) or m.group(2)) / 100
    if not limits:
        payload.pop("limits")
    if "horizon" not in payload:
        m = re.search(r"next\s+(\d{1,3})\s*(hours?|h|days?)\b", t, re.I)
        if m:
            n = int(m.group(1)) * (24 if m.group(2).lower().startswith("d") else 1)
            payload["horizon"] = {"horizon_end": (now + timedelta(hours=n)).isoformat()}
