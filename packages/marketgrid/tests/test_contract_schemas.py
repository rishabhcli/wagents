"""The marketgrid.v1 request/response contract: examples, validation errors, JSON Schema, outputs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from marketgrid.schemas import (
    DEFAULT_FIELDS,
    SCHEMA_VERSION,
    FreshnessPolicy,
    MarketField,
    MarketGridRequest,
    MarketGridResponse,
)
from marketgrid.service import MarketGridService
from pydantic import ValidationError
from snowbank_core.errors import RequestValidationError
from snowbank_core.schemas import model_schema
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.contract

PKG = Path(__file__).resolve().parents[1]
REQUESTS = PKG / "examples" / "requests"
OUTPUTS = PKG / "examples" / "outputs"
VALID = sorted(p for p in REQUESTS.glob("*.json") if not p.stem.startswith("invalid"))


@pytest.fixture
def service(tmp_path: Path) -> MarketGridService:
    return MarketGridService(make_settings(tmp_path), audit=False)


def problems(exc: RequestValidationError) -> dict[str, str]:
    return {i.field: i.problem for i in exc.issues}


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.stem)
def test_every_example_request_is_valid(service: MarketGridService, path: Path) -> None:
    request = service.parse_request(path.read_text(encoding="utf-8"))
    assert request.schema_version == SCHEMA_VERSION
    assert request.as_of is not None, "recorded examples carry an explicit as_of for determinism"


def test_invalid_fields_and_window_report_every_problem(service: MarketGridService) -> None:
    with pytest.raises(RequestValidationError) as err:
        service.parse_request((REQUESTS / "invalid_bad_fields_and_window.json").read_text(encoding="utf-8"))
    found = problems(err.value)
    for field in ("fields[0]", "window", "detail", "reference_notional_usd"):
        assert any(k.startswith(field) for k in found), (field, found)
    assert any(k.startswith("freshness.per_field") for k in found)


def test_invalid_instruments_are_rejected_semantically(service: MarketGridService) -> None:
    with pytest.raises(RequestValidationError) as err:
        service.parse_request((REQUESTS / "invalid_bad_instruments.json").read_text(encoding="utf-8"))
    found = problems(err.value)
    assert set(found) >= {
        "instruments[0].symbol",
        "instruments[1].venue",
        "instruments[2].symbol",
        "instruments[3].network",
        "decision_deadline",
        "compare_to",
    }
    assert "Kalshi" in found["instruments[0].symbol"]


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"assets": ["DOGEZ"]}, "assets[0]"),
        ({"question": "x", "schema_version": "marketgrid.v0"}, "schema_version"),
        ({"question": "x", "unexpected": 1}, "unexpected"),
        ({"instruments": [{}]}, "instruments[0]"),
        ({"question": "x", "max_event_contracts_per_venue": 0}, "max_event_contracts_per_venue"),
        ({"instruments": [{"venue": "binance", "symbol": "BTCUSDT", "kind": "perpetual"}]}, "instruments[0].kind"),
        ({}, "<root>"),
    ],
)
def test_field_level_errors(service: MarketGridService, payload: dict[str, object], field: str) -> None:
    with pytest.raises(RequestValidationError) as err:
        service.parse_request(payload)
    assert any(k.startswith(field) for k in problems(err.value)), problems(err.value)


def test_request_from_text_accepts_prose_and_embedded_json(service: MarketGridService) -> None:
    prose = service.request_from_text("what's BTC funding on riverbit vs okx?")
    assert prose.question == "what's BTC funding on riverbit vs okx?"
    fenced = service.request_from_text('please run\n```json\n{"assets": ["eth"], "fields": ["funding"]}\n```')
    assert fenced.assets == ["ETH"] and fenced.fields == [MarketField.FUNDING]
    whole = service.request_from_text('{"question": "ETH funding?", "detail": "full"}')
    assert whole.detail == "full"


def test_defaults_and_freshness_policy() -> None:
    req = MarketGridRequest(question="btc")
    assert req.selected_fields() == list(DEFAULT_FIELDS)
    policy = FreshnessPolicy(default_seconds=30, per_field={MarketField.ORACLE: 600})
    assert policy.tolerance(MarketField.ORACLE) == 600
    assert policy.tolerance(MarketField.PRICE) == 30
    assert FreshnessPolicy().tolerance(MarketField.FUNDING) == 3600
    with pytest.raises(ValidationError):
        FreshnessPolicy(per_field={MarketField.PRICE: -1})


def test_json_schemas_are_published() -> None:
    req = model_schema(MarketGridRequest)
    resp = model_schema(MarketGridResponse)
    assert "question" in req["properties"] and "freshness" in req["properties"]
    for key in ("snapshot", "comparisons", "derived", "flags", "settlement", "invalidation", "evidence", "sources"):
        assert key in resp["properties"], key


@pytest.mark.parametrize("path", sorted(OUTPUTS.rglob("*.json")), ids=lambda p: p.stem)
def test_committed_outputs_match_the_response_contract(path: Path) -> None:
    response = MarketGridResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
    assert response.schema_version == SCHEMA_VERSION
    assert response.metadata.data_mode == "fixture"
