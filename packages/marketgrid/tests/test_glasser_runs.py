"""Exercise the paid path without creating a run or needing any secrets."""

import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from marketgrid.service import MarketGridService
from snowbank_core.config import DataMode
from snowbank_core.errors import SourceNotConfigured
from snowbank_core.glasser import SpendLedger
from snowbank_core.testing import make_settings

RECORDINGS = Path(__file__).resolve().parents[1] / "fixtures/sources/glasser"


def recorded(name):
    return json.loads((RECORDINGS / f"{name}.json").read_text())["data"]


@pytest.mark.parametrize("fault", ["none", "denied", "no_cap", "too_costly", "provider_error", "timeout"])
def test_glasser_charges_and_provider_status(tmp_path, monkeypatch, fault):
    monkeypatch.setenv("GLASSER_API_KEY", "offline-test")
    monkeypatch.setenv("SNOWBANK_GLASSER_ALLOW_RUNS", "0" if fault == "denied" else "1")
    monkeypatch.setenv("SNOWBANK_GLASSER_MAX_CHARGE_USD", "0.002")
    monkeypatch.setenv("SNOWBANK_GLASSER_BUDGET_USD", "0.003")
    attempts = []

    def route(request):
        path = request.url.path
        assert request.headers["Authorization"] == "Bearer offline-test"
        if path == "/v1/endpoints/search":
            data = recorded("endpoints_search_stock-quote")
            data["task_id"] = "test-task"
        elif path == "/v1/endpoints/inspect":
            assert json.loads(request.content)["task_id"] == "test-task"
            data = recorded("endpoints_inspect_anyapi_google_finance.quote")
            if fault == "no_cap":
                del data["price"]["rule"]["cap_usd"]
            if fault == "too_costly":
                data["price"]["rule"]["cap_usd"] = "0.0021"
        elif path == "/v1/balance":
            data = {"available_usd": "0.75"}
        else:
            assert path == "/v1/runs"
            attempts.append(request.headers["Idempotency-Key"])
            assert json.loads(request.content) == {
                "provider": "anyapi",
                "endpoint": "/google_finance.quote",
                "input": {"symbol": "NVDA:NASDAQ"},
                "max_charge_usd": "0.00126",
                "task_id": "test-task",
            }
            if fault == "timeout":
                raise httpx.ReadTimeout("ambiguous result")
            data = recorded("run_anyapi_google_finance.quote_NVDA_NASDAQ")
            if fault == "provider_error":
                data["provider_response"] = {"http_status": 503}
                data["charge_usd"] = "0.00"
        return httpx.Response(200, json=data)

    app = MarketGridService(
        make_settings(tmp_path, data_mode=DataMode.LIVE, http_max_retries=2),
        transport=httpx.MockTransport(route),
        audit=False,
    )
    report = app.run({"assets": ["NVDA"], "fields": ["price"], "source_allowlist": ["glasser"]}, chat=True)
    assert bool(report.snapshot) == (fault == "none")
    ledger = app.settings.home / "marketgrid/glasser_spend.json"
    if fault in {"denied", "no_cap", "too_costly"}:
        assert not attempts and not ledger.exists()
    else:
        (reservation,) = json.loads(ledger.read_text())
        assert attempts == [reservation["idempotency_key"]]
        expected = {"none": "0.0009", "timeout": "0.00126", "provider_error": "0.00"}
        assert reservation["charge_usd"] == expected[fault]


def test_concurrent_reservations_respect_exact_budget(tmp_path):
    app = MarketGridService(make_settings(tmp_path), audit=False)
    ctx = app.new_context()
    try:

        def reserve(i):
            try:
                SpendLedger(ctx).reserve(str(i), "quote", Decimal("0.0009"), Decimal("0.0027"))
            except SourceNotConfigured:
                return False
            return True

        with ThreadPoolExecutor(max_workers=6) as pool:
            assert sum(pool.map(reserve, range(6))) == 3
        path = SpendLedger(ctx).path
        assert len(json.loads(path.read_text())) == 3
        path.write_text("invalid journal")
        assert not reserve(7)
    finally:
        ctx.close()
