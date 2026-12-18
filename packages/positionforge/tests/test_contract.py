"""Request/response contract: schema, invalid examples, semantic checks and forbidden execution modes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from positionforge.schemas import PositionForgeRequest, PositionForgeResponse
from positionforge.service import PositionForgeService, draft_to_request
from snowbank_core.errors import ExecutionForbidden, RequestValidationError
from snowbank_core.http_api import create_app
from snowbank_core.schemas import model_schema
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.contract

PKG = Path(__file__).resolve().parents[1]
REQUESTS = PKG / "examples" / "requests"


@pytest.fixture
def service(tmp_path: Path) -> PositionForgeService:
    return PositionForgeService(make_settings(tmp_path), audit=False)


def issues_of(service: PositionForgeService, payload: Any) -> list[str]:
    with pytest.raises(RequestValidationError) as exc:
        service.parse_request(payload)
    return [f"{i.field}: {i.problem}" for i in exc.value.issues]


def test_schemas_are_published_and_versioned() -> None:
    req = model_schema(PositionForgeRequest)
    resp = model_schema(PositionForgeResponse)
    assert req["properties"]["schema_version"]["const"] == "positionforge.v1" or "positionforge.v1" in json.dumps(req)
    for field in (
        "allocation",
        "orders",
        "fills",
        "settlements",
        "hedges",
        "metrics",
        "attribution",
        "triggers",
        "assumptions",
        "execution_mode",
        "ledger",
        "narrative",
        "sources",
        "metadata",
    ):
        assert field in resp["properties"], field


@pytest.mark.parametrize(
    "path", sorted(p for p in REQUESTS.glob("*.json") if not p.stem.startswith("invalid")), ids=lambda p: p.stem
)
def test_every_example_request_is_valid(service: PositionForgeService, path: Path) -> None:
    request = service.parse_request(path.read_text(encoding="utf-8"))
    assert request.as_of is not None and request.execution.mode in ("paper", "testnet")


@pytest.mark.failure
def test_invalid_examples_fail_with_named_fields(service: PositionForgeService) -> None:
    prob = issues_of(service, (REQUESTS / "invalid_probability.json").read_text())
    assert any("probability" in i for i in prob)
    limits = issues_of(service, (REQUESTS / "invalid_conflicting_limits.json").read_text())
    assert any("max_loss_per_position_pct" in i for i in limits)
    assert any("max_position_pct" in i and "conflicting" in i for i in limits)
    venue = issues_of(service, (REQUESTS / "invalid_unknown_venue.json").read_text())
    assert any("venue" in i for i in venue)


@pytest.mark.failure
@pytest.mark.parametrize(
    ("patch", "needle"),
    [
        (
            {
                "probability_views": [
                    {"instrument_id": "btc_perp", "probability": 0.6, "source": "x", "as_of": "2026-12-18T11:00:00Z"}
                ]
            },
            "binary contracts only",
        ),
        (
            {
                "probability_views": [
                    {"instrument_id": "nope", "probability": 0.6, "source": "x", "as_of": "2026-12-18T11:00:00Z"}
                ]
            },
            "unknown instrument",
        ),
        ({"horizon": {"horizon_end": "2026-12-18T11:00:00Z"}}, "must be after as_of"),
        ({"horizon": {"horizon_end": "2028-01-01T00:00:00Z"}}, "longer than one year"),
        ({"rules": {"hedges": [{"primary": "btc_perp", "hedge": "btc_perp"}]}}, "cannot hedge itself"),
        ({"fixed_positions": [{"instrument_id": "btc_perp", "side": "yes", "size": 1}]}, "invalid for a perpetual"),
        ({"allowed_venues": ["kalshi"]}, "not in allowed_venues"),
        (
            {"instruments": [{"id": "ref", "venue": "binance", "symbol": "BTCUSDT", "tradable": False}]},
            "at least one tradable",
        ),
    ],
)
def test_semantic_checks(service: PositionForgeService, mk: Any, patch: dict[str, Any], needle: str) -> None:
    assert any(needle in i for i in issues_of(service, mk.request(**patch)))


@pytest.mark.failure
def test_certain_probabilities_are_refused(service: PositionForgeService, mk: Any) -> None:
    payload = mk.request(
        instruments=[{"id": "k", "venue": "kalshi", "symbol": "KXBTCD-26DEC1817-T44999.99"}],
        probability_views=[{"instrument_id": "k", "probability": 1.0, "source": "x", "as_of": "2026-12-18T11:00:00Z"}],
    )
    assert any("certainty" in i for i in issues_of(service, payload))


@pytest.mark.failure
@pytest.mark.parametrize("mode", ["live", "mainnet", "real"])
def test_non_paper_execution_is_forbidden_everywhere(service: PositionForgeService, mk: Any, mode: str) -> None:
    payload = mk.request(execution={"mode": mode})
    with pytest.raises(ExecutionForbidden):
        service.parse_request(payload)
    client = TestClient(create_app(service))
    resp = client.post("/v1/run", content=json.dumps(payload))
    assert resp.status_code == 403 and resp.json()["code"] == "execution_forbidden"


def test_chat_draft_assembly_keeps_missing_fields_missing() -> None:
    from datetime import UTC, datetime

    from positionforge.prompts import RequestDraft

    draft = RequestDraft.model_validate(
        {
            "portfolio_name": "btc idea",
            "capital": 5000,
            "currency": "USD",
            "instruments": [{"id": "btc_perp", "venue": "riverbit_testnet", "symbol": "BTC"}],
            "probability_views": [],
            "price_views": [
                {"underlying": "BTC", "expected_return": 0.01, "volatility_annualized": None, "source": "chat"}
            ],
            "hedges": [],
            "max_drawdown_pct": None,
            "max_position_pct": None,
            "execution_mode": None,
            "horizon_end_utc": "2026-12-18T22:00:00Z",
            "decision_deadline_utc": None,
            "constraints_text": None,
            "missing_information": ["max drawdown"],
        }
    )
    payload = draft_to_request(draft, datetime(2026, 12, 18, 12, tzinfo=UTC), "text")
    assert payload["execution"] == {"mode": "paper"} and "limits" not in payload
    assert "missing: max drawdown" in payload["portfolio_name"]


def test_chat_limits_written_as_percentages_become_fractions() -> None:
    from datetime import UTC, datetime

    from positionforge.prompts import RequestDraft

    draft = RequestDraft.model_validate(
        {
            "portfolio_name": "chat",
            "capital": 5000,
            "currency": "USD",
            "instruments": [{"id": "btc_perp", "venue": "riverbit_testnet", "symbol": "BTC"}],
            "probability_views": [],
            "price_views": [],
            "hedges": [],
            "max_drawdown_pct": 5,
            "max_position_pct": 40,
            "execution_mode": "paper",
            "horizon_end_utc": "2026-12-18T22:00:00Z",
            "decision_deadline_utc": None,
            "constraints_text": None,
            "missing_information": [],
        }
    )
    payload = draft_to_request(draft, datetime(2026, 12, 18, 12, tzinfo=UTC), "text")
    assert payload["limits"] == {"max_drawdown_pct": 0.05, "max_position_pct": 0.4}
