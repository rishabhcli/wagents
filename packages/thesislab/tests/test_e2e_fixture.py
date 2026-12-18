"""End-to-end tests: every example request replayed offline from recorded real payloads and recorded real
model outputs, through the service, the CLI, the HTTP API and forecast scoring."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from snowbank_core.http_api import create_app
from snowbank_core.schemas import InferenceSource, ResultStatus
from snowbank_core.sources import DataStatus
from snowbank_core.testing import make_settings
from thesislab.cli import main
from thesislab.forecasts import ForecastStore
from thesislab.schemas import ThesisResponse
from thesislab.service import ThesisLabService
from tl_helpers import REQUESTS, VALID_EXAMPLES, load_output, load_request

pytestmark = pytest.mark.e2e
FORECAST_EXAMPLES = [s for s in VALID_EXAMPLES if load_output(s)["probability"] is not None]
STABLE_KEYS = (
    "status",
    "target",
    "probability",
    "model_averaging_alternative",
    "signal_families",
    "evidence",
    "strongest_opposing_evidence",
    "equations",
    "scenario_tree",
    "ablation",
    "sensitivity",
    "walk_forward",
    "market_comparison",
    "decision",
    "limitations",
    "invalidation_conditions",
    "monitoring_triggers",
    "forecast_record",
    "narrative",
)


@pytest.fixture(scope="module")
def replays(tmp_path_factory: pytest.TempPathFactory) -> dict[str, ThesisResponse]:
    out = {}
    for stem in VALID_EXAMPLES:
        service = ThesisLabService(make_settings(tmp_path_factory.mktemp(stem)), audit=False)
        out[stem] = service.run(load_request(stem))
    return out


@pytest.mark.parametrize("stem", VALID_EXAMPLES)
def test_replay_reproduces_the_recorded_dossier(replays: dict[str, ThesisResponse], stem: str) -> None:
    got = replays[stem].model_dump(mode="json")
    recorded = load_output(stem)
    for key in STABLE_KEYS:
        assert got[key] == recorded[key], key
    assert {c["source"] for c in got["metadata"]["inference"]["calls"]} <= {"fixture"}


@pytest.mark.parametrize("stem", VALID_EXAMPLES)
def test_every_model_output_replays_from_a_recording(replays: dict[str, ThesisResponse], stem: str) -> None:
    calls = replays[stem].metadata.inference.calls
    assert calls, "each example makes at least one model call"
    for call in calls:
        assert call.source is InferenceSource.FIXTURE, (call.task, call.error)
        assert call.model_id.startswith("us.anthropic.claude") and call.recorded_at is not None


@pytest.mark.parametrize("stem", FORECAST_EXAMPLES)
def test_dossier_invariants(replays: dict[str, ThesisResponse], stem: str) -> None:
    r = replays[stem]
    assert r.probability is not None
    assert 0 < r.probability.lower < r.probability.median < r.probability.upper < 1  # a range, never a point
    assert r.decision.execution == "paper"
    # evidence: a passage is shown only when it was found verbatim in the source; unverified items carry no weight
    for e in r.evidence:
        assert (e.passage is not None) == e.passage_verified
        if not e.passage_verified or e.caveat:
            assert e.grade == "D" and e.log_likelihood_ratio == 0
    # every observed input carries fixture provenance with a fixture id and retrieval time
    for f in r.signal_families:
        for i in f.inputs:
            assert i.provenance.data_status is DataStatus.FIXTURE and i.provenance.fixture_id
            assert i.provenance.retrieved_at is not None
    # the narrative is either verified against the computed facts or withheld
    assert r.narrative.grounding in ("verified", "withheld")
    if r.narrative.text:
        assert r.narrative.grounding == "verified" and not r.narrative.ungrounded_numbers
    # equations quoted from sources are flagged when their passage could not be verified
    assert all(q.kind == "model" or q.passage_verified is not None for q in r.equations)
    assert r.forecast_record is not None and r.forecast_record.scoring_probability == r.probability.median


def test_insufficient_evidence_example_is_explicit(replays: dict[str, ThesisResponse]) -> None:
    r = replays["insufficient_evidence_testnet_token"]
    assert r.status is ResultStatus.INSUFFICIENT_EVIDENCE and r.probability is None
    assert r.limitations


def test_forecasts_are_recorded_and_scorable(tmp_path: Path) -> None:
    service = ThesisLabService(make_settings(tmp_path), audit=False)
    resp = service.run(load_request("macro_cpi_kalshi"))
    store = ForecastStore(service.settings)
    records = {r.forecast_id: r for r, _ in store.records()}
    assert resp.forecast_record is not None and resp.forecast_record.forecast_id in records
    card = store.score(records[resp.forecast_record.forecast_id], 1)
    p = resp.forecast_record.scoring_probability
    assert card.brier == pytest.approx((1 - p) ** 2, abs=1e-6)
    assert card.market_brier is not None


def test_cli_run_demo_and_score(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    home = tmp_path / "home"
    base = ["--home", str(home), "--data-mode", "fixture", "--inference-mode", "fixture"]
    request = REQUESTS / "macro_cpi_kalshi.json"
    assert main([*base, "run", "--request", str(request), "--format", "markdown"]) == 0
    md = capsys.readouterr().out
    assert md.startswith("# ThesisLab research dossier") and "## Forecast record" in md
    assert main([*base, "run", "--request", str(REQUESTS / "invalid_prior_certainty.json")]) != 0
    err = capsys.readouterr().err
    assert "prior.probability" in err
    assert main(["score", "--home", str(home)]) == 0
    listing = json.loads(capsys.readouterr().out)
    assert listing["records"] == 1 and len(listing["open"]) == 1
    fid = listing["open"][0]
    assert main(["score", "--home", str(home), "--forecast-id", fid, "--outcome", "0"]) == 0
    out = capsys.readouterr().out
    assert f"scored {fid}: outcome=0" in out and '"n": 1' in out
    assert main(["score", "--home", str(home), "--forecast-id", "tl-unknown", "--outcome", "1"]) == 2


def test_http_api_runs_a_request(tmp_path: Path) -> None:
    client = TestClient(create_app(ThesisLabService(make_settings(tmp_path), audit=False)))
    health = client.get("/health").json()
    assert health["product"] == "thesislab" and "paper" in health["execution"]
    payload: dict[str, Any] = load_request("btc_threshold_kalshi")
    ok = client.post("/v1/run", content=json.dumps(payload))
    assert ok.status_code == 200
    body = ok.json()
    assert body["schema_version"] == "thesislab.v1" and body["decision"]["execution"] == "paper"
    md = client.post("/v1/run?format=markdown", content=json.dumps(payload))
    assert md.status_code == 200 and md.text.startswith("# ThesisLab research dossier")
    bad = client.post("/v1/run", content=json.dumps(load_request("invalid_inconsistent_dates")))
    assert bad.status_code == 422
