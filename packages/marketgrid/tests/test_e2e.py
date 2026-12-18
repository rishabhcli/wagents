"""End to end in fixture mode: CLI demo, HTTP API and local agent build, replaying real recordings.

Every committed output must be reproducible from the recorded fixtures, every material value must carry
provenance, and nothing replayed may be labelled live.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from marketgrid.cli import main
from marketgrid.schemas import MarketGridResponse
from marketgrid.service import MarketGridService
from snowbank_core.http_api import create_app
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.e2e

PKG = Path(__file__).resolve().parents[1]
REQUESTS = PKG / "examples" / "requests"
OUTPUTS = PKG / "examples" / "outputs"
VOLATILE = ("request_id", "started_at", "finished_at", "duration_ms", "code_version", "config_fingerprint")


def normalise(doc: dict[str, Any]) -> dict[str, Any]:
    doc = json.loads(json.dumps(doc))
    for key in VOLATILE:
        doc["metadata"].pop(key, None)
    doc.pop("compared_to", None)  # a request id from the same demo run
    return doc


def stable_markdown(text: str) -> str:
    """The report without its run-metadata section and request ids, which differ on every run."""
    return re.sub(r"mar-[0-9a-f]{20}", "<id>", text.split("\n## Run metadata")[0])


@pytest.fixture(scope="module")
def demo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("demo")
    code = main(
        [
            "--home",
            str(root / "home"),
            "--data-mode",
            "fixture",
            "--inference-mode",
            "fixture",
            "demo",
            "--out",
            str(root / "out"),
        ]
    )
    assert code == 0
    return root / "out"


def test_demo_reproduces_every_committed_output(demo: Path) -> None:
    committed = sorted(OUTPUTS.glob("*.json"))
    assert len(committed) == len(sorted(p for p in REQUESTS.glob("*.json") if not p.stem.startswith("invalid")))
    for path in committed:
        fresh = json.loads((demo / path.name).read_text(encoding="utf-8"))
        assert normalise(fresh) == normalise(json.loads(path.read_text(encoding="utf-8"))), path.name
        md = (demo / path.with_suffix(".md").name).read_text(encoding="utf-8")
        expected = path.with_suffix(".md").read_text(encoding="utf-8")
        assert stable_markdown(md) == stable_markdown(expected), path.name


@pytest.mark.parametrize("path", sorted(OUTPUTS.rglob("*.json")), ids=lambda p: p.stem)
def test_every_material_value_has_provenance_and_nothing_is_live(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    response = MarketGridResponse.model_validate_json(text)
    assert '"live"' not in text, "replayed output must never be labelled live"
    assert response.snapshot
    for o in response.snapshot:
        p = o.provenance
        assert p.source and (p.endpoint or p.document) and p.retrieved_at is not None, o.id
        assert p.data_status.value == "fixture" and p.fixture_id, o.id
        assert o.units and o.symbol.venue_symbol and o.symbol.canonical_id, o.id
        if o.value is None:
            assert any(o.id in f.subject_ids for f in response.flags if f.kind == "missing_value"), o.id
    known = {o.id for o in response.snapshot} | {d.id for d in response.derived}
    for d in response.derived:
        assert d.formula and d.inputs, d.id
        assert all(i in known or i.startswith(("book:", "mid:")) for i in d.inputs), (d.id, d.inputs)
    for t in response.settlement:
        assert t.provenance.fixture_id and t.rules_sha256
        assert all(q.verified for q in t.quotes if q.field in ("settlement_source", "settlement_time")) or t.ambiguities
    assert all(s.status.value in ("fixture", "unavailable") for s in response.sources)
    assert all(c.source.value == "fixture" for c in response.metadata.inference.calls)
    if response.narrative.text:
        assert response.narrative.grounding == "verified"
    assert response.evidence.summary


def test_scenarios_are_labelled_synthetic() -> None:
    for name, flagged in (("stale-binance", "stale"), ("conflict-okx", "conflict")):
        response = MarketGridResponse.model_validate_json(
            (OUTPUTS / "scenarios" / f"{name}.json").read_text(encoding="utf-8")
        )
        synthetic = [o for o in response.snapshot if o.provenance.synthetic]
        assert synthetic and all(o.confidence <= 0.25 for o in synthetic)
        assert any(f.kind == "synthetic_data" for f in response.flags)
        assert any(f.kind == flagged for f in response.flags)


def test_settlement_window_change_reports_what_changed(demo: Path) -> None:
    base = json.loads((demo / "01_btc_stage_demo.json").read_text(encoding="utf-8"))
    changed = json.loads((demo / "02_btc_settlement_window_change.json").read_text(encoding="utf-8"))
    assert changed["compared_to"] == base["metadata"]["request_id"]
    kinds = {c["kind"] for c in changed["changes"]}
    assert {"instrument_added", "instrument_removed"} <= kinds


def test_cli_rejects_invalid_requests_with_field_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "--home",
            str(tmp_path),
            "--data-mode",
            "fixture",
            "--inference-mode",
            "off",
            "run",
            "--request",
            str(REQUESTS / "invalid_bad_instruments.json"),
        ]
    )
    assert code == 2
    err = capsys.readouterr().err
    assert "instruments[0].symbol" in err and "compare_to" in err


def test_cli_run_writes_json_and_markdown(tmp_path: Path) -> None:
    out = tmp_path / "out"
    code = main(
        [
            "--home",
            str(tmp_path / "home"),
            "--data-mode",
            "fixture",
            "--inference-mode",
            "fixture",
            "run",
            "--request",
            str(REQUESTS / "05_eth_funding_comparison.json"),
            "--format",
            "both",
            "--out",
            str(out),
            "--request-id",
            "mar-00000000000000000005",
        ]
    )
    assert code in (0, 3)  # complete or partial
    assert (out / "mar-00000000000000000005.json").exists()
    assert "# MarketGrid snapshot" in (out / "mar-00000000000000000005.md").read_text(encoding="utf-8")


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(MarketGridService(make_settings(tmp_path))))


def test_http_run_json_markdown_and_validation(client: TestClient) -> None:
    body = (REQUESTS / "04_prediction_cross_venue.json").read_text(encoding="utf-8")
    resp = client.post("/v1/run", content=body)
    assert resp.status_code == 200
    data = resp.json()
    assert data["schema_version"] == "marketgrid.v1" and data["settlement_comparisons"]
    assert client.get(f"/v1/runs/{data['metadata']['request_id']}").status_code == 200
    md = client.post("/v1/run?format=markdown", content=body)
    assert md.status_code == 200 and md.text.startswith("# MarketGrid snapshot")
    bad = client.post("/v1/run", content=(REQUESTS / "invalid_bad_fields_and_window.json").read_bytes())
    assert bad.status_code == 422
    assert any(i["field"].startswith("fields") for i in bad.json()["issues"])
    assert client.get("/v1/schema/response").json()["properties"]["snapshot"]


def test_http_ask_degrades_honestly_without_a_recording(client: TestClient) -> None:
    resp = client.post("/v1/ask", json={"text": "btc funding on okx vs 1024ex?"})
    assert resp.status_code == 200
    data = resp.json()["response"]
    assert data["intent"]["parsed_by"] == "deterministic_fallback"  # no recorded parse for this new question
    assert data["narrative"]["text"] is None
    assert "live" not in {s["status"] for s in data["sources"]}


def test_local_agent_builds_on_the_marketgrid_port(tmp_path: Path) -> None:
    pytest.importorskip("uagents")
    from snowbank_core.agent import build_agent

    agent = build_agent(MarketGridService(make_settings(tmp_path)), port=8001)
    assert agent.address.startswith("agent1")
    again = build_agent(MarketGridService(make_settings(tmp_path)), port=8001)
    assert again.address == agent.address, "the seed persists in the runtime home"
