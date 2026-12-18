"""The advisory question PositionForge sends RiskGuard (by clai74, acquired on Crewbase). Offline."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest
from positionforge.riskguard import audit_prompt
from positionforge.schemas import PositionForgeRequest, PositionForgeResponse
from positionforge.service import PositionForgeService
from snowbank_core.service import ProductService
from snowbank_core.testing import fixed_clock, make_settings

pytestmark = pytest.mark.contract

REQUESTS = Path(__file__).resolve().parents[1] / "examples" / "requests"


@pytest.fixture
def service(tmp_path: Path) -> PositionForgeService:
    return PositionForgeService(make_settings(tmp_path), clock=fixed_clock("2026-12-18T15:00:00Z"), audit=False)


def plan(service: PositionForgeService, stem: str) -> tuple[PositionForgeRequest, PositionForgeResponse]:
    payload: dict[str, Any] = json.loads((REQUESTS / f"{stem}.json").read_text(encoding="utf-8"))
    req = service.chat_defaults(service.parse_request(payload))
    return req, service.run(req)


def test_prompt_describes_the_perp_leg_with_numbers_from_the_plan(service: PositionForgeService) -> None:
    req, resp = plan(service, "btc_perp_hedged_kalshi")
    prompt = service.external_check_prompt(req, resp)
    assert prompt is not None
    assert prompt.startswith("Audit this trade (a PositionForge paper plan, not executed): Long ")
    assert "BTC perpetual on Riverbit testnet at about $" in prompt
    assert f"{req.execution.leverage}x leverage" in prompt
    assert "stop loss at $" in prompt
    assert "The plan also has 1 event-contract leg, not part of this check." in prompt
    assert prompt.endswith("Reply with your verdict.")
    perp = next(a for a in resp.allocation if a.instrument_id == "btc_perp")
    stop = next(t.level for t in resp.triggers if t.kind == "stop_loss" and t.instrument_id == "btc_perp")
    assert stop is not None and perp.entry_price_estimate is not None
    for value in (perp.size, perp.entry_price_estimate, perp.notional, resp.capital, stop):
        shown = f"{value:,.2f}" if value >= 1 else f"{value:,.6g}"
        assert shown in prompt or f"{value:,.6g}" in prompt, value
    assert not math.isnan(perp.notional)


def test_no_prompt_without_a_perpetual_position(service: PositionForgeService) -> None:
    for stem in ("event_contracts_only", "excessive_drawdown_rejected"):
        req, resp = plan(service, stem)
        assert audit_prompt(req, resp) is None, stem


def test_position_forge_overrides_the_hook() -> None:
    assert PositionForgeService.external_check_prompt is not ProductService.external_check_prompt
