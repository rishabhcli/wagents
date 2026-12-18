"""Contract tests: the thesislab.v1 request/response contract, semantic validation and the text entry point."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest
from pydantic import ValidationError
from snowbank_core.errors import RequestValidationError
from thesislab.schemas import SCHEMA_VERSION, ThesisRequest, ThesisResponse
from thesislab.service import ThesisLabService
from tl_helpers import INVALID_EXAMPLES, OUTPUTS, VALID_EXAMPLES, load_request

pytestmark = pytest.mark.contract


def issues_for(service: ThesisLabService, payload: dict[str, Any]) -> dict[str, str]:
    try:
        service.parse_request(payload)
    except RequestValidationError as exc:
        return {i.field: i.problem for i in exc.issues}
    return {}


# --------------------------------------------------------------------------- examples
@pytest.mark.parametrize("stem", VALID_EXAMPLES)
def test_valid_examples_parse_and_pass_semantic_checks(service: ThesisLabService, stem: str) -> None:
    request = service.parse_request(load_request(stem))
    assert request.schema_version == SCHEMA_VERSION
    assert service.validate_semantics(request) == []


def test_invalid_examples_report_every_problem(service: ThesisLabService) -> None:
    assert INVALID_EXAMPLES == ["invalid_inconsistent_dates", "invalid_prior_certainty"]
    dates = issues_for(service, load_request("invalid_inconsistent_dates"))
    assert set(dates) == {"decision_deadline", "sources.families", "decision.max_loss"}
    prior = issues_for(service, load_request("invalid_prior_certainty"))
    assert set(prior) == {"acceptable_uncertainty", "prior.probability"}


@pytest.mark.parametrize("stem", VALID_EXAMPLES)
def test_recorded_outputs_conform_to_the_response_contract(stem: str) -> None:
    data = json.loads((OUTPUTS / f"{stem}.json").read_text(encoding="utf-8"))
    response = ThesisResponse.model_validate(data)
    assert response.schema_version == SCHEMA_VERSION
    assert response.metadata.product == "thesislab"
    assert response.decision.execution == "paper"
    assert (OUTPUTS / f"{stem}.md").read_text(encoding="utf-8").startswith("# ThesisLab research dossier")


def test_schemas_export_json_schema() -> None:
    req = ThesisRequest.model_json_schema()
    resp = ThesisResponse.model_json_schema()
    assert {"question", "target", "decision_deadline"} <= set(req["required"])
    assert "sources" in req["properties"] and "decision" in req["properties"]
    assert "probability" in resp["properties"] and "forecast_record" in resp["properties"]


# --------------------------------------------------------------------------- field-level validation
def test_strict_models_reject_unknown_fields(service: ThesisLabService) -> None:
    payload = load_request("btc_threshold_kalshi")
    payload["sources"]["surprise"] = 1
    assert "sources.surprise" in issues_for(service, payload)


@pytest.mark.parametrize("level", [0.5, 0.99])
def test_interval_level_must_be_a_supported_value(service: ThesisLabService, level: float) -> None:
    payload = load_request("btc_threshold_kalshi")
    payload["options"]["interval_level"] = level
    assert "options.interval_level" in issues_for(service, payload)


@pytest.mark.parametrize("p", [0.0, 1.0, -0.2])
def test_prior_probability_is_open_interval(service: ThesisLabService, p: float) -> None:
    payload = load_request("btc_threshold_kalshi")
    payload["prior"] = {"probability": p, "source": "analyst", "timestamp": payload["as_of"]}
    assert "prior.probability" in issues_for(service, payload)


def test_reference_period_format(service: ThesisLabService) -> None:
    payload = load_request("macro_cpi_kalshi")
    payload["target"]["observable"]["reference_period"] = "Dec 2026"
    assert "target.observable.reference_period" in issues_for(service, payload)


def test_timestamps_are_normalised_to_utc(service: ThesisLabService) -> None:
    payload = load_request("btc_threshold_kalshi")
    payload["target"]["resolution_time"] = "2026-12-18T17:00:00-05:00"
    request = service.parse_request(payload)
    assert request.target.resolution_time.isoformat() == "2026-12-18T22:00:00+00:00"


# --------------------------------------------------------------------------- semantic validation
def _semantic(service: ThesisLabService, payload: dict[str, Any]) -> dict[str, str]:
    try:
        request = ThesisRequest.model_validate(payload)
    except ValidationError as exc:  # pragma: no cover - the helper is only used with structurally valid payloads
        raise AssertionError(exc) from exc
    return {i.field: i.problem for i in service.validate_semantics(request)}


def test_semantic_rules(service: ThesisLabService) -> None:
    base = load_request("btc_threshold_kalshi")

    p = copy.deepcopy(base)
    p["target"]["threshold"] = None
    assert "target.threshold" in _semantic(service, p)

    p = copy.deepcopy(base)
    p["target"]["observable"]["transform"] = "pct_change_mom"
    assert "target.observable.transform" in _semantic(service, p)

    p = copy.deepcopy(base)
    p["target"]["resolution_time"] = "2020-01-01T00:00:00Z"
    p["decision_deadline"] = "2020-01-01T00:00:00Z"
    assert "target.resolution_time" in _semantic(service, p)

    p = copy.deepcopy(base)
    p["target"]["resolution_time"] = "2031-01-01T00:00:00Z"
    assert "horizon longer" in _semantic(service, p)["target.resolution_time"]

    p = copy.deepcopy(base)
    p["decision_deadline"] = "2026-01-01T00:00:00Z"
    assert "already passed" in _semantic(service, p)["decision_deadline"]

    p = copy.deepcopy(base)
    p["disabled_families"] = ["prediction_market", "prediction_market"]
    assert "disabled_families" in _semantic(service, p)

    p = copy.deepcopy(base)
    p["target"]["kind"] = "binary_event"
    p["sources"]["markets"] = []
    p["decision"] = None
    assert "target.kind" in _semantic(service, p)


# --------------------------------------------------------------------------- text entry point
def test_request_from_text_accepts_json(service: ThesisLabService) -> None:
    payload = load_request("btc_threshold_kalshi")
    for text in (json.dumps(payload), "please run this:\n```json\n" + json.dumps(payload, indent=1) + "\n```"):
        request = service.request_from_text(text)
        assert request.target.threshold == pytest.approx(payload["target"]["threshold"])


def test_request_from_text_accepts_the_narrow_btc_pattern(service: ThesisLabService) -> None:
    request = service.request_from_text("Will BTC be above $45k by 2027-01-31 16:00?")
    assert request.target.comparator == ">" and request.target.threshold == 45000
    assert request.target.resolution_time.isoformat() == "2027-01-31T16:00:00+00:00"
    assert request.target.observable is not None and request.target.observable.source == "binance"
    below = service.request_from_text("will bitcoin be under 38,500 on 2027-02-01")
    assert below.target.comparator == "<" and below.target.threshold == 38500


def test_request_from_text_refuses_vague_questions(service: ThesisLabService) -> None:
    with pytest.raises(RequestValidationError) as exc:
        service.request_from_text("Is the economy going to be fine?")
    assert exc.value.issues[0].code == "unsupported_text"
