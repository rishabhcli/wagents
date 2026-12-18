"""ThesisLab product service."""

from __future__ import annotations

import re
from collections import OrderedDict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, ClassVar

from snowbank_core.chat.types import ChatSummary, ConsultRequest, ConsultResult, FormFieldSpec, WatchSpec
from snowbank_core.errors import RequestValidationError
from snowbank_core.glasser import run_policy
from snowbank_core.market_links import find_market_links
from snowbank_core.marketdata import calendar, yahoo
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ResultStatus, ValidationIssue
from snowbank_core.service import ProductService, extract_json_object
from snowbank_core.timeutil import utcnow
from snowbank_core.validation import issue

from thesislab import __version__, hunch
from thesislab import chat as tchat
from thesislab.adapters.markets import fetch_market
from thesislab.forecasts import ForecastStore
from thesislab.pipeline import Pipeline
from thesislab.prompts import parse_request_task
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
    external_agent: ClassVar[str | None] = "hunch"
    discovery_example: ClassVar[str] = (
        "BearCase example with fictional inputs. For BTC above $100,000 at year-end UTC, suppose the "
        "forecast is 52–60% and a YES contract costs 58¢. Expected profit ranges from −6¢ to +2¢ per "
        "contract before fees. The range crosses zero, so the paper decision is to pass."
    )
    description: ClassVar[str] = (
        "ThesisLab: research and decision engine. Turns a market question into a falsifiable, scored forecast: "
        "probability range, verified evidence, equations, scenarios, ablations, walk-forward scores, market edge "
        "after costs and a paper position or explicit no-position."
    )

    starter_prompts: ClassVar[tuple[str, ...]] = (
        "Will BTC be above $50,000 on 2027-01-31 16:00 UTC?",
        "Is Kalshi mispricing this CPI contract? https://kalshi.com/markets/kxcpi/cpi/KXCPI-26DEC-T-0.1",
        "Will US CPI inflation be above 3.3% year over year in the December 2026 report, released 2027-01-13 "
        "at 08:30 ET?",
        "Will the Henry Hub natural gas spot price be above $3.50/MMBtu on 2026-12-31, given the cold-weather "
        "outlook and storage?",
    )
    # Requests behind recent responses (by request id), so a watch can re-run exactly what was asked.
    _RECENT_LIMIT: ClassVar[int] = 64

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._recent_requests: OrderedDict[str, dict[str, Any]] = OrderedDict()

    def _now(self) -> datetime:
        return self.clock.now() if self.clock is not None else utcnow()

    def validate_semantics(self, request: ThesisRequest) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        t = request.target
        now = request.as_of or self._now()
        if t.kind == "threshold":
            if t.comparator is None and t.threshold is None and t.observable is None:
                issues.append(
                    issue(
                        "target",
                        "a threshold target needs an observable, comparator and threshold "
                        "(or use kind=binary_event with a market or prior)",
                    )
                )
            elif t.comparator is None and t.threshold is None:
                issues.append(issue("target.threshold", "a threshold target needs a comparator and a threshold"))
            if (t.comparator is None) != (t.threshold is None):
                issues.append(
                    issue(
                        "target.threshold" if t.threshold is None else "target.comparator",
                        "comparator and threshold must be given together",
                    )
                )
        if t.kind == "binary_event" and not (request.sources.markets or request.prior or request.decision):
            issues.append(issue("target.kind", "a binary_event target needs at least one market or a prior"))
        if (
            t.observable is not None
            and t.observable.transform != "level"
            and t.observable.source in ("binance", "yahoo", "hyperliquid")
        ):
            issues.append(
                issue(
                    "target.observable.transform",
                    f"{t.observable.source.title()} observables support transform=level only",
                    value=t.observable.transform,
                )
            )
        obs = t.observable
        if obs and obs.source in ("yahoo", "hyperliquid"):
            if not re.fullmatch(r"\^?[A-Z0-9][A-Z0-9.-]{0,14}", obs.series.upper()) or obs.series.upper().endswith(
                "-USD"
            ):
                issues.append(issue("target.observable.series", "Use a US listing ticker or a Hyperliquid coin name"))
            if t.threshold is not None and t.threshold <= 0:
                issues.append(issue("target.threshold", "A price threshold must be positive"))
            if obs.source == "yahoo":
                if obs.frequency != "daily":
                    issues.append(issue("target.observable.frequency", "Yahoo stock targets use daily closes"))
                try:
                    local_date = t.resolution_time.astimezone(calendar.NEW_YORK).date()
                    day = calendar.session(local_date)
                    if day is None:
                        issues.append(
                            issue(
                                "target.resolution_time",
                                f"US equity markets are closed on {local_date.isoformat()} (weekend or exchange "
                                "holiday); use a regular trading session close",
                            )
                        )
                    elif t.resolution_time != day.close:
                        close_et = day.close.astimezone(calendar.NEW_YORK).strftime("%H:%M ET")
                        close_utc = day.close.astimezone(UTC).strftime("%H:%M UTC")
                        kind = " (early close)" if day.early_close else ""
                        issues.append(
                            issue(
                                "target.resolution_time",
                                f"US equity target on {local_date.isoformat()} must resolve at session close "
                                f"{close_et} / {close_utc}{kind}",
                            )
                        )
                except calendar.CalendarRangeError as exc:
                    issues.append(issue("target.resolution_time", str(exc)))
            elif (
                obs.frequency not in ("daily", "hourly")
                or t.resolution_time.minute
                or t.resolution_time.second
                or t.resolution_time.microsecond
                or (obs.frequency == "daily" and t.resolution_time.hour)
            ):
                issues.append(
                    issue("target.resolution_time", "Hyperliquid targets resolve at a UTC hour or daily midnight close")
                )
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

    def parse_request(self, payload: Any) -> ThesisRequest:
        """Schema + semantic validation, after expanding chat shorthand (see ``chat.normalize_payload``).

        When an incomplete draft fails schema validation (required fields missing), draft-level gaps (a
        comparator without a threshold, a binary event without a market) are reported in the same error, so one
        form card can ask for everything that is missing.
        """
        if isinstance(payload, dict):
            payload = tchat.normalize_payload(payload)
        try:
            return super().parse_request(payload)
        except RequestValidationError as exc:
            if not any(i.code == "missing" for i in exc.issues):
                raise
            fields = {i.field for i in exc.issues}
            issues = list(exc.issues)
            if {"target.resolution_time", "decision_deadline"} <= fields:
                # the deadline defaults to the resolution time once that is given: ask once
                issues = [i for i in issues if not (i.field == "decision_deadline" and i.code == "missing")]
            extra = [i for i in tchat.draft_issues(payload) if i.field not in fields]
            if len(issues) == len(exc.issues) and not extra:
                raise
            raise RequestValidationError([*issues, *extra]) from exc

    def execute(self, request: ThesisRequest, ctx: RunContext) -> ThesisResponse:
        input_sha = self.request_hash(request)
        self._remember(ctx.request_id, request)
        response = Pipeline(request, ctx, input_sha=input_sha).run()
        if response.forecast_record is not None and response.status in (ResultStatus.COMPLETE, ResultStatus.PARTIAL):
            ForecastStore(self.settings).append(response.forecast_record, response.target.model_dump(mode="json"))
        return response

    def render_markdown(self, response: ThesisResponse) -> str:
        return render_dossier(response)

    # -- natural-language entry --------------------------------------------------------------------
    def draft_from_text(self, text: str) -> dict[str, Any]:
        """Chat text -> unvalidated request draft.

        JSON passes through. Otherwise the ``thesislab.parse_request`` task reads the message (with any market
        links code found in it); its draft keeps only thresholds, times and market ids the message actually
        states, and a Kalshi contract's own fields fill a missing strike or close time. Without inference the
        dated price threshold pattern still works.
        """
        payload = extract_json_object(text)
        if payload is not None:
            return payload
        links = find_market_links(text)
        ctx = self.new_context()
        try:
            now = ctx.clock.now().replace(second=0, microsecond=0)
            result = ctx.engine.run(
                parse_request_task(
                    message=text,
                    as_of_iso=now.isoformat(),
                    as_of_weekday=now.strftime("%A"),
                    market_links=tchat.links_payload(links),
                )
            )
            draft = result.output
            if draft is None:
                return _template_from_text(text)
            if not draft.forecastable:
                raise RequestValidationError(
                    [
                        ValidationIssue(
                            field="<root>",
                            problem=(
                                f"{draft.not_forecastable_reason or 'no resolvable question found'}. ThesisLab "
                                "forecasts falsifiable targets, e.g. 'Will BTC be above $50,000 on 2027-01-31 16:00 "
                                "UTC?', a Kalshi market link, or a CPI or natural-gas threshold with a date."
                            ),
                            code="unsupported_text",
                        )
                    ]
                )
            allowed, _cap, _budget = run_policy(ctx)
            draft_payload, _notes = tchat.draft_to_request(draft, text, links, glasser_allowed=allowed)
            target = draft_payload.get("target", {})
            markets = draft_payload.get("sources", {}).get("markets") or []
            if markets and ("resolution_time" not in target or "threshold" not in target):
                m = markets[0]
                tchat.fill_from_market(draft_payload, fetch_market(ctx, m["venue"], m["market_id"]))
            return draft_payload
        finally:
            ctx.close()

    # -- chat hooks ----------------------------------------------------------------------------
    def _remember(self, request_id: str, request: ThesisRequest) -> None:
        self._recent_requests[request_id] = request.model_dump(mode="json")
        while len(self._recent_requests) > self._RECENT_LIMIT:
            self._recent_requests.popitem(last=False)

    def request_for(self, response: ThesisResponse) -> dict[str, Any] | None:
        """The request behind a response: this process's memory, then the audit log; None if not on record."""
        rid = response.metadata.request_id
        if rid in self._recent_requests:
            return dict(self._recent_requests[rid])
        if self.audit is not None:
            record = self.audit.load(rid)
            if record is not None and isinstance(record.get("request"), dict):
                return dict(record["request"])
        return None

    def chat_summary(self, response: ThesisResponse) -> ChatSummary:
        return tchat.chat_summary(response, watchable=self.watch_spec(response) is not None)

    def form_fields(self) -> list[FormFieldSpec]:
        return tchat.form_fields()

    def estimate_seconds(self, request: ThesisRequest) -> int:
        return tchat.estimate_seconds(request, self.settings)

    def estimate_chat_seconds(self, request: ThesisRequest) -> int:
        return tchat.estimate_seconds(request, self.settings, chat=True)

    def chat_defaults(self, request: ThesisRequest) -> ThesisRequest:
        return tchat.chat_defaults(request)

    def watch_spec(self, response: ThesisResponse) -> WatchSpec | None:
        return tchat.watch_spec(response, self.request_for(response))

    def plan_consultations(self, request: ThesisRequest) -> list[ConsultRequest]:
        consult = tchat.marketgrid_consult(request)
        return [consult] if consult is not None else []

    def apply_consultations(
        self, request: ThesisRequest, results: list[ConsultResult]
    ) -> tuple[ThesisRequest, list[str]]:
        return tchat.apply_marketgrid(request, results, self.request_hash(request))

    def external_check_prompt(self, request: ThesisRequest, response: ThesisResponse) -> str | None:
        return hunch.check_prompt(response)

    def external_check_note(
        self, request: ThesisRequest, response: ThesisResponse, status: str, text: str | None, timeout_s: float
    ) -> str | None:
        return hunch.check_note(response, status, text, timeout_s)


_ASSETS = {
    "BTC": "BTC",
    "BITCOIN": "BTC",
    "ETH": "ETH",
    "ETHER": "ETH",
    "ETHEREUM": "ETH",
    "SOL": "SOL",
    "HYPE": "HYPE",
    **{a: a for a in yahoo.US_SYMBOLS},
    **{name.upper(): ticker for ticker, name in yahoo.US_SYMBOLS.items()},
}
_PRICE_RE = re.compile(
    r"\b(" + "|".join(map(re.escape, _ASSETS)) + r")\b.*?\b(above|below|over|under)\b\s*\$?([\d,]+(?:\.\d+)?)\s*(k)?",
    re.I,
)
_TIME_RE = re.compile(r"(?:\bt\s*|@|\bat\s+|\s)(\d{1,2}(?::\d{2})?)\s*(am|pm)?\b", re.I)


def _template_from_text(text: str) -> dict[str, Any]:
    """Offline fallback for a dated price threshold, e.g. 'Will BTC be above $X by YYYY-MM-DD[ HH:MM]?' Anything else needs a JSON request."""
    m = _PRICE_RE.search(text)
    dates = tchat.dates_in_text(text)
    if not m or not dates:
        raise RequestValidationError(
            [
                ValidationIssue(
                    field="<root>",
                    problem=(
                        "ThesisLab needs a falsifiable target. Natural-language parsing is unavailable right now, so "
                        "send a JSON request (GET /v1/schema/request), or ask "
                        "'Will BTC be above $<price> by <YYYY-MM-DD> [HH:MM UTC]?'"
                    ),
                    code="unsupported_text",
                )
            ]
        )
    level = float(m.group(3).replace(",", "")) * (1000 if m.group(4) else 1)
    comparator = ">" if m.group(2).lower() in ("above", "over") else "<"
    target_date = dates[0]
    time_match = _TIME_RE.search(text)
    hm: str | None = None
    if time_match and (":" in time_match.group(1) or time_match.group(2)):
        parts = time_match.group(1).split(":")
        hour = int(parts[0])
        minute = int(parts[1]) if len(parts) > 1 else 0
        mer = (time_match.group(2) or "").lower()
        if mer in ("am", "pm") and 1 <= hour <= 12:
            hour = hour % 12 + (12 if mer == "pm" else 0)
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            hm = f"{hour:02d}:{minute:02d}"
    when = f"{target_date.isoformat()}T{hm or '00:00'}:00Z"
    asset = _ASSETS[m.group(1).upper()]
    if asset in yahoo.US_SYMBOLS:
        if not hm:
            try:
                hours = calendar.session(target_date)
            except (ValueError, calendar.CalendarRangeError):
                hours = None
            if hours:
                when = hours.close.isoformat()
        source, series, frequency = "yahoo", asset, "daily"
    elif asset == "HYPE" or "hyperliquid" in text.lower():
        source, series, frequency = "hyperliquid", asset, "hourly"
    else:
        source, series, frequency = "binance", asset + "USDT", "daily"
    units = "USDT" if source == "binance" else "USD"
    label = tchat.RESOLUTION_SOURCES[source].format(series=series)
    markets = tchat.market_refs_from_text(text)
    families = ["exchange", "historical_analogues", "papers"] + (["prediction_markets"] if markets else [])
    if source == "yahoo":
        families.append("company")
    return {
        "question": text.strip()[:2000],
        "target": {
            "kind": "threshold",
            "description": f"{label} {comparator} {level:g} {units} at {when}",
            "observable": {"source": source, "series": series, "transform": "level", "frequency": frequency},
            "comparator": comparator,
            "threshold": level,
            "unit": units,
            "resolution_time": when,
            "resolution_source": label,
        },
        "decision_deadline": when,
        "sources": {
            "families": families,
            "search_terms": [f"{asset} volatility forecasting"],
            "exchange_symbols": []
            if source == "yahoo"
            else [*tchat.FUNDING_SYMBOLS.get(series, []), *tchat.crypto_checks(asset)][:6],
            "markets": markets,
        },
        "acceptable_uncertainty": 0.35,
    }
