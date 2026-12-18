"""ThesisLab on the chat protocol: natural-language parsing (recorded real model outputs), form fields, chat
summaries, the PositionForge hand-off, watches, MarketGrid consultations, estimates and chat defaults.

Sibling products are imported here only to check payload structure; ThesisLab's source never imports them.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import pytest
from snowbank_core.chat.types import ChatSummary, ConsultResult, FormFieldSpec
from snowbank_core.config import DataMode, InferenceMode
from snowbank_core.errors import RequestValidationError
from snowbank_core.inference.grounding import ungrounded_numbers
from snowbank_core.testing import fixed_clock, make_settings
from thesislab import chat as tchat
from thesislab.prompts import MarketDraft, ObservableDraft, TargetDraft, ThesisDraft, parse_request_task
from thesislab.schemas import ThesisRequest, ThesisResponse
from thesislab.service import ThesisLabService
from tl_helpers import PKG, load_output, load_request

CHAT = json.loads((PKG / "examples" / "chat" / "parse_messages.json").read_text(encoding="utf-8"))
MESSAGES: dict[str, str] = CHAT["messages"]
FORECASTS = ["btc_threshold_kalshi", "btc_threshold_ablation", "macro_cpi_kalshi", "energy_natgas_weather"]
MARKETGRID_04 = PKG.parent / "marketgrid" / "examples" / "outputs" / "04_prediction_cross_venue.json"


@pytest.fixture
def chat_service(tmp_path: Path) -> ThesisLabService:
    """Fixture data and fixture inference, clock pinned to the as_of the parse fixtures were recorded at."""
    return ThesisLabService(make_settings(tmp_path), clock=fixed_clock(CHAT["as_of"]), audit=False)


def _issues(service: ThesisLabService, payload: dict[str, Any]) -> list[tuple[str, str]]:
    with pytest.raises(RequestValidationError) as exc:
        service.parse_request(payload)
    return [(i.field, i.code) for i in exc.value.issues]


def _response(stem: str) -> ThesisResponse:
    return ThesisResponse.model_validate(load_output(stem))


def _set_path(payload: dict[str, Any], path: str, value: Any) -> None:
    node = payload
    parts = path.split(".")
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value


def _matching_fields(service: ThesisLabService, fields: list[str]) -> dict[str, FormFieldSpec]:
    specs = service.form_fields()
    out: dict[str, FormFieldSpec] = {}
    for f in fields:
        match = [s for s in specs if any(f == p or f.startswith(p + ".") or f.startswith(p) for p in s.issue_fields)]
        assert match, f"no form field answers validation issue {f}"
        out[f] = match[0]
    return out


# --------------------------------------------------------------------------- parsing (recorded model outputs)
def test_starter_prompts_are_the_recorded_messages() -> None:
    assert len(ThesisLabService.starter_prompts) == 4
    assert list(ThesisLabService.starter_prompts) == [
        MESSAGES[k] for k in ("btc_threshold", "kalshi_cpi_link", "cpi_print", "natgas_henry_hub")
    ]


def test_parse_fixtures_cover_every_recorded_message() -> None:
    recorded = list((PKG / "fixtures" / "inference" / "thesislab.parse_request").glob("*.json"))
    assert len(recorded) == len(MESSAGES)
    for path in recorded:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["task"] == "thesislab.parse_request" and data["model_id"].startswith("us.anthropic.claude")


def test_btc_starter_parses_into_a_valid_request(chat_service: ThesisLabService) -> None:
    draft = chat_service.draft_from_text(MESSAGES["btc_threshold"])
    req = chat_service.parse_request(draft)
    t = req.target
    assert t.observable is not None and (t.observable.source, t.observable.series) == ("binance", "BTCUSDT")
    assert (t.comparator, t.threshold) == (">", 50000)
    assert t.resolution_time.isoformat() == "2027-01-31T16:00:00+00:00"
    assert req.decision_deadline == t.resolution_time  # defaulted: decide by the resolution at the latest
    assert {"exchange", "historical_analogues"} <= set(req.sources.families)
    assert "prediction_markets" not in req.sources.families  # no market in the message
    venues = {s.venue for s in req.sources.exchange_symbols}
    assert {"riverbit", "ex1024"} <= venues  # sponsor funding venues
    assert req.as_of is None  # chat runs at "now"


def test_kalshi_link_reads_strike_from_ticker_and_close_time_from_market_data(chat_service: ThesisLabService) -> None:
    draft = chat_service.draft_from_text(MESSAGES["kalshi_cpi_link"])
    req = chat_service.parse_request(draft)
    t = req.target
    assert t.observable is not None and (t.observable.series, t.observable.transform) == (
        "CUSR0000SA0",
        "pct_change_mom",
    )
    assert t.observable.reference_period == "2026-12"
    assert (t.comparator, t.threshold, t.rounding_decimals) == (">", -0.1, 1)
    assert [(m.venue, m.market_id) for m in req.sources.markets] == [("kalshi", "KXCPI-26DEC-T-0.1")]
    assert "prediction_markets" in req.sources.families
    # the message has no release date; the contract's close time (recorded Kalshi payload) fills it
    assert t.resolution_time.isoformat() == "2027-01-13T13:29:00+00:00"
    assert "From Kalshi market data" in (req.context.notes or "")
    assert req.sources.fred_series == ["GASREGW"]  # the CPI nowcast driver


def test_cpi_print_and_natural_gas_starters(chat_service: ThesisLabService) -> None:
    cpi = chat_service.parse_request(chat_service.draft_from_text(MESSAGES["cpi_print"]))
    assert cpi.target.observable is not None
    assert (cpi.target.observable.series, cpi.target.observable.transform) == ("CUUR0000SA0", "pct_change_yoy")
    assert (cpi.target.threshold, cpi.target.resolution_time.isoformat()) == (3.3, "2027-01-13T13:30:00+00:00")
    gas = chat_service.parse_request(chat_service.draft_from_text(MESSAGES["natgas_henry_hub"]))
    assert gas.target.observable is not None and gas.target.observable.series == "NG.RNGWHHD.D"
    assert (gas.target.comparator, gas.target.threshold) == (">", 3.5)
    assert gas.sources.eia_storage and len(gas.sources.noaa_points) == 4 and "physical" in gas.sources.families


def test_incomplete_message_gives_a_form_ready_draft(chat_service: ThesisLabService) -> None:
    draft = chat_service.draft_from_text(MESSAGES["incomplete_btc"])
    assert "resolution_time" not in draft["target"]  # never guessed
    issues = _issues(chat_service, draft)
    assert issues == [("target.resolution_time", "missing")]  # the deadline follows once the time is given
    spec = _matching_fields(chat_service, [f for f, _ in issues])["target.resolution_time"]
    _set_path(draft, spec.path, "2027-03-31 21:00")  # what the form card returns
    req = chat_service.parse_request(draft)
    assert req.target.resolution_time.isoformat() == "2027-03-31T21:00:00+00:00"
    assert (req.target.comparator, req.target.threshold) == ("<", 40000)


def test_vague_message_is_refused_with_guidance(chat_service: ThesisLabService) -> None:
    with pytest.raises(RequestValidationError) as exc:
        chat_service.draft_from_text(MESSAGES["vague_btc"])
    assert exc.value.issues[0].code == "unsupported_text"
    assert "Will BTC be above" in exc.value.issues[0].problem


def test_regex_fallback_when_inference_is_off(tmp_path: Path) -> None:
    service = ThesisLabService(make_settings(tmp_path, inference_mode=InferenceMode.OFF), audit=False)
    req = service.request_from_text("Will BTC be above $45k by 2027-01-31 16:00? KXBTCD-27JAN3116-T44999.99")
    assert (req.target.comparator, req.target.threshold) == (">", 45000)
    assert [m.market_id for m in req.sources.markets] == ["KXBTCD-27JAN3116-T44999.99"]
    with pytest.raises(RequestValidationError) as exc:
        service.request_from_text(MESSAGES["cpi_print"])
    assert exc.value.issues[0].code == "unsupported_text"


def _draft(**target: Any) -> ThesisDraft:
    base: dict[str, Any] = {
        "kind": "threshold",
        "description": "Bitcoin above the stated level at the stated time.",
        "observable": ObservableDraft(
            source="binance", series="BTCUSDT", transform="level", frequency="daily", reference_period=None
        ),
        "comparator": ">",
        "threshold": 60000.0,
        "threshold_quote": "$60k",
        "unit": "USD",
        "rounding_decimals": None,
        "resolution_time_utc": "2027-02-01T00:00:00Z",
        "resolution_time_quote": "2027-02-01",
        "resolution_source": None,
    }
    base.update(target)
    return ThesisDraft(
        forecastable=True,
        not_forecastable_reason=None,
        question="Will BTC be above $60k on 2027-02-01?",
        hypothesis=None,
        target=TargetDraft(**base),
        decision_deadline_utc=None,
        decision_market=MarketDraft(venue="kalshi", market_id="KXBTCD-27FEB0100-T59999.99"),
        capital=5000.0,
        asset="BTC",
        search_terms=["bitcoin volatility"],
        families=["exchange", "company"],
        news_query="bitcoin price",
        competing_hypotheses=[],
        missing_information=[],
        notes="",
    )


def test_numbers_and_tickers_the_message_does_not_state_are_dropped() -> None:
    message = "Will BTC be above $60k on 2027-02-01?"
    payload, notes = tchat.draft_to_request(_draft(threshold=65000.0), message, [], glasser_allowed=False)
    assert "threshold" not in payload["target"]  # 65000 is not what "$60k" says
    assert "markets" not in payload["sources"]  # the ticker is not written in the message
    assert "decision" not in payload  # capital without a market (and not stated)
    assert "company" not in payload["sources"]["families"]  # paid news only when Glasser runs are allowed
    assert any("threshold" in n for n in notes) and any("market id" in n for n in notes)
    ok, _ = tchat.draft_to_request(_draft(), message, [], glasser_allowed=True)
    assert ok["target"]["threshold"] == 60000.0 and ok["sources"]["glasser_queries"] == ["bitcoin price"]


@pytest.mark.parametrize(
    "date,time,label",
    [("2026-12-24", "18:00", "early close at 13:00 ET"), ("2026-12-23", "21:00", "close at 16:00 ET")],
)
def test_stock_chat_uses_exchange_hours_over_parser_commentary(
    chat_service: ThesisLabService, date: str, time: str, label: str
) -> None:
    message = f"Will NVDA close above $140 by {date} at {time} UTC?"
    task = parse_request_task(message=message, as_of_iso=CHAT["as_of"], as_of_weekday="Friday", market_links=[])
    data = _draft(
        threshold=140,
        threshold_quote="$140",
        resolution_time_utc=f"{date}T{time}:00Z",
        resolution_time_quote=f"{date} at {time} UTC",
        description=message,
    ).model_dump()
    data.update(question=message, decision_market=None, asset="NVDA", notes="This is intraday, not the close.")
    data["target"]["observable"].update(source="yahoo", series="NVDA")
    draft = task.output_model.model_validate(data)
    payload, _ = tchat.draft_to_request(draft, message, [], glasser_allowed=False)
    req = chat_service.parse_request(payload)
    response = chat_service.run(req)
    assert f"{label} / {time} UTC" in response.target.resolution_source
    assert "intraday" not in (req.context.notes or "")
    assert "Earlier touches" in (req.context.notes or "")


def test_missing_threshold_and_series_are_asked_together(tmp_path: Path) -> None:
    service = ThesisLabService(make_settings(tmp_path), clock=fixed_clock(CHAT["as_of"]), audit=False)
    draft = _draft(threshold=None, threshold_quote=None, observable=None, resolution_time_utc=None)
    payload, _ = tchat.draft_to_request(
        draft.model_copy(update={"decision_market": None}), "BTC?", [], glasser_allowed=False
    )
    fields = {f for f, _ in _issues(service, payload)}
    assert {"target.resolution_time", "target.threshold"} <= fields
    assert any(f.startswith("target.observable") for f in fields)
    specs = _matching_fields(service, sorted(fields))
    answers = {
        "target.threshold": 60000,
        "target.resolution_time": "2027-02-01",
        "target.observable": "binance:BTCUSDT",
    }
    for spec in {s.name: s for s in specs.values()}.values():
        _set_path(payload, spec.path, answers[spec.path])
    req = service.parse_request(payload)
    assert req.target.observable is not None and req.target.observable.series == "BTCUSDT"
    assert req.target.threshold == 60000 and req.decision_deadline == req.target.resolution_time


def test_form_shorthand_for_series_and_market(chat_service: ThesisLabService) -> None:
    payload = load_request("macro_cpi_kalshi")
    payload["target"]["observable"] = "bls:CUSR0000SA0:pct_change_mom"
    payload["sources"]["markets"] = "compare with https://kalshi.com/markets/kxcpi/cpi/KXCPI-26DEC-T0.2"
    req = chat_service.parse_request(payload)
    assert req.target.observable is not None and req.target.observable.transform == "pct_change_mom"
    assert [m.market_id for m in req.sources.markets] == ["KXCPI-26DEC-T0.2"]
    values = {v for spec in chat_service.form_fields() for v, _ in spec.options}
    assert "bls:CUSR0000SA0:pct_change_mom" in values and "none" in values


def test_valid_json_requests_are_unchanged_by_normalisation() -> None:
    for stem in ("btc_threshold_kalshi", "macro_cpi_kalshi", "energy_natgas_weather"):
        payload = load_request(stem)
        assert tchat.normalize_payload(copy.deepcopy(payload)) == payload


# --------------------------------------------------------------------------- chat summary
def _summary_text(s: ChatSummary) -> str:
    parts = [s.headline, s.verification or "", *s.caveats, *s.credits]
    parts += [f"{r.label}: {r.value}" for r in s.rows]
    return "\n".join(parts)


def _facts(obj: Any) -> list[float]:
    out: list[float] = []
    if isinstance(obj, dict):
        for v in obj.values():
            out += _facts(v)
    elif isinstance(obj, list):
        out.append(float(len(obj)))
        for v in obj:
            out += _facts(v)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, int | float):
        out.append(float(obj))
    elif isinstance(obj, str):
        out += [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", obj) if x.strip("-,.")]
    return out


@pytest.mark.parametrize("stem", [*FORECASTS, "insufficient_evidence_testnet_token"])
def test_chat_summary_numbers_come_from_the_response(stem: str, chat_service: ThesisLabService) -> None:
    resp = _response(stem)
    s = chat_service.chat_summary(resp)
    text = _summary_text(s)
    raw = load_output(stem)
    facts = [*_facts(raw), len([e for e in resp.evidence if e.passage_verified])]
    assert ungrounded_numbers(text, facts) == [], text
    assert "{" not in text and "schema_version" not in text  # no JSON in chat
    assert s.status == raw["status"]
    assert s.next_steps[-1].action == "full_report"


def test_chat_summary_content_for_the_btc_dossier(chat_service: ThesisLabService) -> None:
    resp = _response("btc_threshold_kalshi")
    s = chat_service.chat_summary(resp)
    first, second = s.headline.splitlines()
    assert first.startswith("P(YES) 48.9%–57.7% (90% range) vs Kalshi KXBTCD-26DEC1817-T44499.99 mid 56.5%")
    assert "59.7¢" in first and "46.7¢" in first
    assert second.startswith("Paper call: no position")
    labels = [r.label for r in s.rows]
    assert labels[:5] == ["Probability range", "Market", "Market after fees", "Edge after costs", "Paper decision"]
    assert "First invalidation" in labels and "Walk-forward" in labels
    assert "verified verbatim" in (s.verification or "")
    assert any("BRTI" in c for c in s.caveats)
    assert any(c.startswith("Riverbit") for c in s.credits)
    assert [n.action for n in s.next_steps] == ["handoff", "watch", "full_report"]


def test_glasser_is_credited_when_its_news_contributed(chat_service: ThesisLabService) -> None:
    s = chat_service.chat_summary(_response("energy_natgas_weather"))
    assert any(c.startswith("Glasser") for c in s.credits)
    impact = next(r.value for r in s.rows if r.label == "Glasser news impact")
    assert "with news 27.30%" in impact and "without 28.66%" in impact
    assert "paper call unchanged" in impact
    neutral = _response("energy_natgas_weather")
    for e in neutral.evidence:
        if e.family == "company_industry":
            e.log_likelihood_ratio = 0
    assert not any("Glasser" in r.label for r in chat_service.chat_summary(neutral).rows)
    assert any("judgmental coefficients" in c for c in s.caveats)  # the physical adjustment binds
    assert not any(n.action == "handoff" for n in s.next_steps)  # the Kalshi market is a different event
    assert "context only" in s.headline


# --------------------------------------------------------------------------- PositionForge hand-off
def test_positionforge_handoff_payload_is_structurally_valid(tmp_path: Path) -> None:
    from positionforge.schemas import PositionForgeRequest
    from positionforge.service import PositionForgeService

    resp = _response("btc_threshold_kalshi")
    payload = tchat.positionforge_handoff(resp)
    assert payload is not None
    p, mc = resp.probability, resp.market_comparison
    assert p is not None and mc is not None and resp.forecast_record is not None
    view = payload["probability_views"][0]
    # the NO side has the better conservative edge, so the view is the upper bound and only NO may be bought
    assert payload["instruments"][0]["allowed_sides"] == ["no"] and view["probability"] == p.upper
    assert view["source"] == f"ThesisLab forecast {resp.forecast_record.forecast_id}"
    assert payload["instruments"][0]["symbol"] == mc.market.market_id
    # capital and limits are left for PositionForge's form card
    pf = PositionForgeService(make_settings(tmp_path), clock=fixed_clock("2026-12-18T11:10:00Z"), audit=False)
    with pytest.raises(RequestValidationError) as exc:
        pf.parse_request(copy.deepcopy(payload))
    assert {i.field for i in exc.value.issues} == {"capital", "limits"}
    full = {**payload, "capital": 5000, "limits": {"max_drawdown_pct": 0.1}, "as_of": "2026-12-18T11:10:00Z"}
    PositionForgeRequest.model_validate(full)
    pf.parse_request(full)  # semantic checks pass too
    # matches the structure of PositionForge's own example
    example = json.loads(
        (PKG.parent / "positionforge" / "examples" / "requests" / "event_contracts_only.json").read_text()
    )
    assert set(payload) <= set(example) | {"execution"}


# --------------------------------------------------------------------------- watches
def test_watch_spec_is_stable_across_two_runs(tmp_path: Path) -> None:
    specs = []
    for n in range(2):
        service = ThesisLabService(make_settings(tmp_path / str(n)), audit=False)
        resp = service.run(load_request("btc_threshold_kalshi"))
        spec = service.watch_spec(resp)
        assert spec is not None
        specs.append(spec)
    a, b = specs
    assert [c.model_dump() for c in a.conditions] == [c.model_dump() for c in b.conditions]
    assert a.period_seconds == 300 and a.recheck_request == b.recheck_request
    ids = [c.id for c in a.conditions]
    assert len(ids) == len(set(ids)) and "inv:btcusdt-price:gt" in ids
    assert "trig:decision-deadline:hours" not in ids  # already within 24 h of the deadline at as_of


def test_watch_conditions_map_the_dossier_rules(tmp_path: Path) -> None:
    resp = _response("btc_threshold_kalshi")
    request = load_request("btc_threshold_kalshi")
    spec = tchat.watch_spec(resp, request)
    assert spec is not None
    by_id = {c.id: c for c in spec.conditions}
    inv = {c.condition_id: c for c in resp.invalidation_conditions}
    ask = by_id["inv:kalshi-kxbtcd-26dec1817-t44499-99-yes-ask:lt"]
    assert (ask.comparator, ask.threshold, ask.current) == ("<", inv["I2"].threshold, inv["I2"].current_value)
    for c in spec.conditions:  # nothing has fired at issue time
        assert c.current is not None
        assert not {
            "<": c.current < c.threshold,
            ">": c.current > c.threshold,
            ">=": c.current >= c.threshold,
            "<=": c.current <= c.threshold,
        }[c.comparator]
    up, down = (
        by_id["trig:kalshi-kxbtcd-26dec1817-t44499-99:mid:up"],
        by_id["trig:kalshi-kxbtcd-26dec1817-t44499-99:mid:down"],
    )
    assert (up.threshold, down.threshold) == (0.615, 0.515)
    recheck = spec.recheck_request
    assert "as_of" not in recheck and "papers" not in recheck["sources"]["families"]
    assert "glasser_queries" not in recheck["sources"]
    service = ThesisLabService(make_settings(tmp_path), clock=fixed_clock("2026-12-18T12:00:00Z"), audit=False)
    service.parse_request(recheck)
    # the deadline trigger appears when the deadline is more than 24 h away
    far = {**request, "decision_deadline": "2026-12-20T00:00:00Z"}
    far_spec = tchat.watch_spec(resp, far)
    assert far_spec is not None and "trig:decision-deadline:hours" in {c.id for c in far_spec.conditions}
    # without the original request on record the dossier rebuilds a valid one
    rebuilt = tchat.watch_spec(resp, None)
    assert rebuilt is not None
    service.parse_request(rebuilt.recheck_request)


def test_no_watch_without_conditions(chat_service: ThesisLabService) -> None:
    assert chat_service.watch_spec(_response("insufficient_evidence_testnet_token")) is None


# --------------------------------------------------------------------------- consultations
def _with_market(market_id: str) -> ThesisRequest:
    payload = load_request("btc_threshold_kalshi")
    payload["sources"]["markets"] = [{"venue": "kalshi", "market_id": market_id}]
    payload["decision"]["market"]["market_id"] = market_id
    return ThesisRequest.model_validate(payload)


def test_plan_consultations_asks_marketgrid_with_a_valid_request(
    chat_service: ThesisLabService, tmp_path: Path
) -> None:
    from marketgrid.schemas import MarketGridRequest
    from marketgrid.service import MarketGridService

    req = ThesisRequest.model_validate(load_request("btc_threshold_kalshi"))
    plans = chat_service.plan_consultations(req)
    assert len(plans) == 1 and plans[0].target == "marketgrid"
    payload = plans[0].payload
    mg = MarketGridRequest.model_validate(payload)
    assert mg.instruments[0].symbol == "KXBTCD-26DEC1817-T44499.99" and mg.assets == ["BTC"]
    assert {i.venue.value for i in mg.instruments if i.venue} == {"kalshi", "polymarket"}
    MarketGridService(make_settings(tmp_path), audit=False).parse_request(payload)
    no_market = ThesisRequest.model_validate(load_request("insufficient_evidence_testnet_token"))
    assert chat_service.plan_consultations(no_market) == []


def test_apply_consultations_with_an_answer(chat_service: ThesisLabService) -> None:
    req = _with_market("KXBTCD-26DEC1817-T44999.99")
    answer = json.loads(MARKETGRID_04.read_text(encoding="utf-8"))
    ok = ConsultResult(id="mg", target="marketgrid", ok=True, status="complete", payload=answer)
    new, lines = chat_service.apply_consultations(req, [ok])
    assert lines[0].startswith("MarketGrid: Kalshi KXBTCD-26DEC1817-T44999.99 mid 29.5%")
    assert any("settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT" in line for line in lines)
    assert "MarketGrid consultation" in (new.context.notes or "")
    # nothing that enters the arithmetic changes; the seed is pinned to the original request's
    assert new.rng_seed == int(chat_service.request_hash(req)[:8], 16)
    assert new.model_dump(exclude={"context", "rng_seed"}) == req.model_dump(exclude={"context", "rng_seed"})


def test_apply_consultations_without_an_answer(chat_service: ThesisLabService) -> None:
    req = _with_market("KXBTCD-26DEC1817-T44999.99")
    timeout = ConsultResult(id="mg", target="marketgrid", ok=False, status="timeout", error="no reply in 150 s")
    same, lines = chat_service.apply_consultations(req, [timeout])
    assert same is req and len(lines) == 1 and "went ahead without" in lines[0]
    same, lines = chat_service.apply_consultations(req, [])
    assert same is req and "went ahead without" in lines[0]


def test_context_notes_are_shown_in_the_dossier(tmp_path: Path) -> None:
    payload = load_request("insufficient_evidence_testnet_token")
    payload["context"] = {"notes": "MarketGrid consultation: example note"}
    resp = ThesisLabService(make_settings(tmp_path), audit=False).run(payload)
    assert any(n.code == "request_context" and "example note" in n.message for n in resp.notices)


# --------------------------------------------------------------------------- estimates and chat defaults
def test_estimate_seconds_follows_the_requested_work(tmp_path: Path) -> None:
    live = ThesisLabService(
        make_settings(tmp_path, data_mode=DataMode.LIVE, inference_mode=InferenceMode.LIVE), audit=False
    )
    btc = ThesisRequest.model_validate(load_request("btc_threshold_kalshi"))
    gas = ThesisRequest.model_validate(load_request("energy_natgas_weather"))
    papers_only = ThesisRequest.model_validate(load_request("insufficient_evidence_testnet_token"))
    assert 80 <= live.estimate_seconds(btc) <= 110  # live BTC dossiers took 88–96 s
    assert live.estimate_seconds(gas) > live.estimate_seconds(btc)
    offline = ThesisLabService(make_settings(tmp_path), audit=False)
    assert offline.estimate_seconds(btc) <= 5 < live.estimate_seconds(papers_only)


def test_chat_defaults_trim_only_defaulted_document_count(chat_service: ThesisLabService) -> None:
    drafted = chat_service.parse_request(chat_service.draft_from_text(MESSAGES["btc_threshold"]))
    assert drafted.options.max_documents == 6
    trimmed = chat_service.chat_defaults(drafted)
    assert trimmed.options.max_documents == 4
    assert trimmed.model_dump(exclude={"options"}) == drafted.model_dump(exclude={"options"})
    assert trimmed.options.n_simulations == drafted.options.n_simulations
    explicit = ThesisRequest.model_validate(load_request("btc_threshold_kalshi"))
    assert chat_service.chat_defaults(explicit) is explicit


def test_stock_month_name_date_and_early_close_and_holiday(chat_service: ThesisLabService, tmp_path: Path) -> None:
    from datetime import date

    from snowbank_core.marketdata import calendar

    msg_early = "Will NVDA close above $140 on December 24, 2026?"
    task = parse_request_task(message=msg_early, as_of_iso=CHAT["as_of"], as_of_weekday="Friday", market_links=[])
    # Simulate parser assuming normal 21:00 UTC close when December 24 is actually an early close (18:00 UTC).
    data = _draft(
        threshold=140,
        threshold_quote="$140",
        resolution_time_utc="2026-12-24T21:00:00Z",
        resolution_time_quote="December 24, 2026",
        description=msg_early,
    ).model_dump()
    data.update(question=msg_early, decision_market=None, asset="NVDA", notes="")
    data["target"]["observable"].update(source="yahoo", series="NVDA")
    draft = task.output_model.model_validate(data)
    payload, _ = tchat.draft_to_request(draft, msg_early, [], glasser_allowed=False)
    req = chat_service.parse_request(payload)
    assert req.target.resolution_time == calendar.session(date(2026, 12, 24)).close  # 18:00 UTC

    # Offline template fallback handles month-name dates for stocks too.
    offline = ThesisLabService(
        make_settings(tmp_path, inference_mode=InferenceMode.OFF), clock=fixed_clock(CHAT["as_of"]), audit=False
    )
    off_req = offline.request_from_text(msg_early)
    assert off_req.target.resolution_time == req.target.resolution_time

    # Christmas Day 2026 gives a clear exchange-holiday error (not a generic prompt).
    holiday_msg = "Will NVDA close above $140 on December 25, 2026?"
    h_data = _draft(
        threshold=140,
        threshold_quote="$140",
        resolution_time_utc="2026-12-25T21:00:00Z",
        resolution_time_quote="December 25, 2026",
        description=holiday_msg,
    ).model_dump()
    h_data.update(question=holiday_msg, decision_market=None, asset="NVDA", notes="")
    h_data["target"]["observable"].update(source="yahoo", series="NVDA")
    h_payload, _ = tchat.draft_to_request(
        task.output_model.model_validate(h_data), holiday_msg, [], glasser_allowed=False
    )
    with pytest.raises(RequestValidationError) as exc:
        chat_service.parse_request(h_payload)
    assert "closed on 2026-12-25" in exc.value.issues[0].problem


def test_chat_keyless_semantic_scholar_429_does_not_degrade_status_and_cools_down(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import datetime

    import httpx
    from snowbank_core.schemas import ResultStatus
    from snowbank_core.testing import ScriptedProvider, mock_transport
    from thesislab.adapters import papers as papers_mod

    monkeypatch.delenv("SEMANTIC_SCHOLAR_API_KEY", raising=False)
    with papers_mod._S2_LOCK:
        papers_mod._S2_COOLDOWN_UNTIL[0] = 0.0

    s2_calls = {"n": 0}
    end_ms = int(datetime.fromisoformat("2026-12-18T00:00:00+00:00").timestamp() * 1000)
    klines = [
        [
            end_ms - (39 - i) * 86_400_000,
            "40000",
            "41000",
            "39000",
            str(40500 + i * 100),
            "10",
            end_ms - (38 - i) * 86_400_000 - 1,
        ]
        for i in range(40)
    ]
    atom = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">'
        "<entry><id>http://arxiv.org/abs/2501.00001</id><title>BTC Volatility</title>"
        "<summary>Empirical study of realized volatility for BTC forecasting across cycles and regimes.</summary>"
        "<published>2025-01-01T00:00:00Z</published></entry></feed>"
    )
    provider = ScriptedProvider(
        {
            "FrameOutput": {
                "target_variable": "BTC price",
                "comparator": ">",
                "threshold": 45000.0,
                "threshold_quote": "$45,000",
                "unit": "USDT",
                "ambiguities": [],
                "search_terms": ["bitcoin volatility"],
                "relevant_signal_families": ["market_model", "literature"],
                "physical_mechanism": {
                    "applies": False,
                    "mechanism_chain": [],
                    "required_data": [],
                    "rationale": "none",
                },
                "market_alignment": [],
                "competing_hypotheses": [],
                "notes": "",
            },
            "ExtractionOutput": {"document_relevant": False, "claims": [], "equations": [], "notes": "none"},
        }
    )

    class CountingTransport(httpx.BaseTransport):
        def __init__(self) -> None:
            self.inner = mock_transport(
                {
                    "https://data-api.binance.vision/api/v3/klines": klines,
                    "https://export.arxiv.org/api/query": atom,
                    "https://api.crossref.org/works": {"message": {"items": []}},
                }
            )

        def handle_request(self, request: httpx.Request) -> httpx.Response:
            if request.url.host == "api.semanticscholar.org":
                s2_calls["n"] += 1
                return httpx.Response(429, json={"error": "rate limit"})
            if request.url.host == "export.arxiv.org":
                return httpx.Response(200, text=atom)
            return self.inner.handle_request(request)

    try:
        monkeypatch.setattr(papers_mod, "_arxiv_polite_wait", lambda: None)
        service = ThesisLabService(
            make_settings(tmp_path, data_mode=DataMode.LIVE, inference_mode=InferenceMode.LIVE),
            clock=fixed_clock("2026-12-18T10:00:00Z"),
            transport=CountingTransport(),
            provider_factory=lambda _model: provider,
            audit=False,
        )
        payload = {
            "question": "Will BTC be above $45,000 by 2027-01-31?",
            "target": {
                "kind": "threshold",
                "description": "BTC > $45k",
                "observable": {"source": "binance", "series": "BTCUSDT", "transform": "level", "frequency": "daily"},
                "comparator": ">",
                "threshold": 45000,
                "unit": "USDT",
                "resolution_time": "2027-01-31T00:00:00Z",
                "resolution_source": "Binance BTCUSDT",
            },
            "decision_deadline": "2027-01-31T00:00:00Z",
            "sources": {
                "families": ["exchange", "historical_analogues", "papers"],
                "search_terms": ["bitcoin volatility"],
            },
        }
        resp = service.run(payload, chat=True)
        assert resp.status is ResultStatus.COMPLETE
        assert s2_calls["n"] == 1  # max_retries=0 when keyless
        service.run(payload, chat=True)
        assert s2_calls["n"] == 1  # second run skipped via 429 cooldown
        summary = service.chat_summary(resp)
        assert summary.references and any("binance" in ref.lower() for ref in summary.references)
        assert service.estimate_chat_seconds(service.parse_request(payload)) <= service.estimate_seconds(
            service.parse_request(payload)
        )
    finally:
        with papers_mod._S2_LOCK:
            papers_mod._S2_COOLDOWN_UNTIL[0] = 0.0
