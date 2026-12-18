"""ThesisLab product service."""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path
from typing import Any, ClassVar

from snowbank_core.errors import RequestValidationError
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ResultStatus, ValidationIssue
from snowbank_core.service import ProductService, extract_json_object
from snowbank_core.timeutil import utcnow
from snowbank_core.validation import issue

from thesislab import __version__
from thesislab.forecasts import ForecastStore
from thesislab.pipeline import Pipeline
from thesislab.render import render_dossier
from thesislab.schemas import SCHEMA_VERSION, ThesisRequest, ThesisResponse

PACKAGE_ROOT = Path(__file__).resolve().parents[2]


class ThesisLabService(ProductService[ThesisRequest, ThesisResponse]):
    product: ClassVar[str] = "thesislab"
    version: ClassVar[str] = __version__
    schema_version: ClassVar[str] = SCHEMA_VERSION
    request_model = ThesisRequest
    response_model = ThesisResponse
    package_root: ClassVar[Path] = PACKAGE_ROOT
    description: ClassVar[str] = (
        "ThesisLab: research and decision engine. Turns a market question into a falsifiable, scored forecast: "
        "probability range, verified evidence, equations, scenarios, ablations, walk-forward scores, market edge "
        "after costs and a paper position or explicit no-position."
    )

    def validate_semantics(self, request: ThesisRequest) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        t = request.target
        now = request.as_of or utcnow()
        if t.kind == "threshold":
            if t.comparator is None and t.threshold is None and t.observable is None:
                issues.append(
                    issue(
                        "target",
                        "a threshold target needs an observable, comparator and threshold "
                        "(or use kind=binary_event with a market or prior)",
                    )
                )
            if (t.comparator is None) != (t.threshold is None):
                issues.append(
                    issue(
                        "target.threshold" if t.threshold is None else "target.comparator",
                        "comparator and threshold must be given together",
                    )
                )
        if t.kind == "binary_event" and not (request.sources.markets or request.prior or request.decision):
            issues.append(issue("target.kind", "a binary_event target needs at least one market or a prior"))
        if t.observable is not None and t.observable.transform != "level" and t.observable.source == "binance":
            issues.append(
                issue(
                    "target.observable.transform",
                    "Binance observables support transform=level only",
                    value=t.observable.transform,
                )
            )
        if (
            t.observable is not None
            and t.observable.source == "bls"
            and t.observable.transform == "level"
            and t.threshold
        ):
            pass
        if t.resolution_time <= now:
            issues.append(
                issue(
                    "target.resolution_time",
                    f"must be after as_of ({now.isoformat()}); ThesisLab forecasts "
                    "unresolved events (score past forecasts with `thesislab score`)",
                    value=t.resolution_time.isoformat(),
                )
            )
        if t.resolution_time - now > timedelta(days=3 * 365):
            issues.append(issue("target.resolution_time", "horizon longer than 3 years is not supported"))
        if request.decision_deadline > t.resolution_time:
            issues.append(
                issue(
                    "decision_deadline",
                    "must not be after target.resolution_time",
                    value=request.decision_deadline.isoformat(),
                )
            )
        if request.decision_deadline < now:
            issues.append(
                issue(
                    "decision_deadline",
                    f"already passed at as_of ({now.isoformat()})",
                    value=request.decision_deadline.isoformat(),
                )
            )
        if request.event_window is not None and request.event_window.end > t.resolution_time + timedelta(days=1):
            issues.append(issue("event_window.end", "event window must end by the target resolution time"))
        if request.prior is not None and request.prior.timestamp > now + timedelta(minutes=5):
            issues.append(issue("prior.timestamp", "prior timestamp is in the future"))
        if request.decision is not None and "prediction_markets" not in request.sources.families:
            issues.append(
                issue("sources.families", "a paper decision needs the prediction_markets family to price the contract")
            )
        if (
            request.decision is not None
            and request.decision.max_loss is not None
            and request.decision.max_loss > request.decision.capital
        ):
            issues.append(
                issue("decision.max_loss", "must not exceed decision.capital", value=request.decision.max_loss)
            )
        if set(request.disabled_families) and len(set(request.disabled_families)) != len(request.disabled_families):
            issues.append(issue("disabled_families", "contains duplicates"))
        return issues

    def execute(self, request: ThesisRequest, ctx: RunContext) -> ThesisResponse:
        input_sha = self.request_hash(request)
        response = Pipeline(request, ctx, input_sha=input_sha).run()
        if response.forecast_record is not None and response.status in (ResultStatus.COMPLETE, ResultStatus.PARTIAL):
            ForecastStore(self.settings).append(response.forecast_record, response.target.model_dump(mode="json"))
        return response

    def render_markdown(self, response: ThesisResponse) -> str:
        return render_dossier(response)

    def request_from_text(self, text: str) -> ThesisRequest:
        payload = extract_json_object(text)
        if payload is not None:
            return self.parse_request(payload)
        return self.parse_request(_template_from_text(text))


_BTC_RE = re.compile(r"\b(btc|bitcoin)\b.*?\b(above|below|over|under)\b\s*\$?([\d,]+(?:\.\d+)?)\s*(k)?", re.I)
_DATE_RE = re.compile(r"\b(?:by|on|at)\s+(\d{4}-\d{2}-\d{2})(?:[ t](\d{2}:\d{2}))?", re.I)


def _template_from_text(text: str) -> dict[str, Any]:
    """Chat entry point for plain questions. Only a narrow, unambiguous pattern is accepted:
    'Will BTC be above $X by YYYY-MM-DD[ HH:MM]?' Anything else needs a JSON request."""
    m = _BTC_RE.search(text)
    d = _DATE_RE.search(text)
    if not m or not d:
        raise RequestValidationError(
            [
                ValidationIssue(
                    field="<root>",
                    problem=(
                        "ThesisLab needs a falsifiable target. Send a JSON request (GET /v1/schema/request), or ask "
                        "'Will BTC be above $<price> by <YYYY-MM-DD> [HH:MM UTC]?'"
                    ),
                    code="unsupported_text",
                )
            ]
        )
    level = float(m.group(3).replace(",", "")) * (1000 if m.group(4) else 1)
    comparator = ">" if m.group(2).lower() in ("above", "over") else "<"
    when = f"{d.group(1)}T{d.group(2) or '00:00'}:00Z"
    return {
        "question": text.strip()[:2000],
        "target": {
            "kind": "threshold",
            "description": f"Binance BTCUSDT last trade {comparator} {level:g} USDT at {when}",
            "observable": {"source": "binance", "series": "BTCUSDT", "transform": "level", "frequency": "daily"},
            "comparator": comparator,
            "threshold": level,
            "unit": "USDT",
            "resolution_time": when,
            "resolution_source": "Binance BTCUSDT spot (data-api.binance.vision)",
        },
        "decision_deadline": when,
        "sources": {
            "families": ["exchange", "historical_analogues", "papers"],
            "search_terms": ["bitcoin volatility forecasting"],
            "exchange_symbols": [{"venue": "okx", "symbol": "BTC-USDT-SWAP"}],
        },
        "acceptable_uncertainty": 0.35,
    }
