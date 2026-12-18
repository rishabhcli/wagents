"""End to end in fixture mode: CLI demo vs committed outputs, ledger replay and verbs, HTTP API, agent.

Every committed output must be reproducible from the recorded fixtures; replays are never labelled
live, and the replayed testnet order is reported as replayed with nothing sent.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from positionforge.cli import main
from positionforge.ledger import Ledger, replay
from positionforge.schemas import PositionForgeResponse
from positionforge.service import PositionForgeService
from snowbank_core.http_api import create_app
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.e2e

PKG = Path(__file__).resolve().parents[1]
REQUESTS = PKG / "examples" / "requests"
OUTPUTS = PKG / "examples" / "outputs"
VOLATILE = ("request_id", "started_at", "finished_at", "duration_ms", "code_version", "config_fingerprint")


def _ids(doc: dict[str, Any]) -> list[tuple[str, str]]:
    pid, rid = doc["portfolio_id"], doc["metadata"]["request_id"]
    return [(f"pf-{pid[-10:]}-", "pf-<order>-"), (pid, "<portfolio>"), (rid, "<request>")]


def assert_close(fresh: Any, old: Any, path: str = "$") -> None:
    """Structural equality with floats compared to 1e-6 relative.

    macOS and Linux math libraries differ in the last bits of the same computation, and the
    view-reweighting solver can stop at slightly different points inside its tolerance
    (observed up to ~1e-8 relative on CI). Everything that is not a float must match exactly.
    """
    if isinstance(old, float) or isinstance(fresh, float):
        assert isinstance(old, int | float) and isinstance(fresh, int | float), f"{path}: {fresh!r} vs {old!r}"
        assert math.isclose(fresh, old, rel_tol=1e-6, abs_tol=1e-9), f"{path}: {fresh!r} vs {old!r}"
        return
    if isinstance(old, dict):
        assert isinstance(fresh, dict) and fresh.keys() == old.keys(), f"{path}: keys differ"
        for key in old:
            assert_close(fresh[key], old[key], f"{path}.{key}")
        return
    if isinstance(old, list):
        assert isinstance(fresh, list) and len(fresh) == len(old), f"{path}: length differs"
        for i, (a, b) in enumerate(zip(fresh, old, strict=True)):
            assert_close(a, b, f"{path}[{i}]")
        return
    assert fresh == old, f"{path}: {fresh!r} vs {old!r}"


def normalise(doc: dict[str, Any]) -> dict[str, Any]:
    text = json.dumps(doc, sort_keys=True)
    for old, new in _ids(doc):
        text = text.replace(old, new)
    out = json.loads(text)
    for key in VOLATILE:
        out["metadata"].pop(key, None)
    if out.get("ledger"):
        out["ledger"].pop("head_hash", None)
    return out


def stable_markdown(text: str, doc: dict[str, Any]) -> str:
    body = text.split("\n## Run record")[0]
    for old, new in _ids(doc):
        body = body.replace(old, new)
    return re.sub(r"head `[0-9a-f]{16}…`", "head <hash>", body)


@pytest.fixture(scope="module")
def isolated_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("pf-e2e")


@pytest.fixture(scope="module")
def demo(isolated_home: Path) -> Path:
    mp = pytest.MonkeyPatch()
    mp.setenv("HOME", str(isolated_home / "user"))  # never read the developer's ~/.snowbank/secrets.env
    mp.delenv("EX1024_TESTNET_API_KEY", raising=False)
    mp.delenv("EX1024_TESTNET_API_SECRET", raising=False)
    try:
        code = main(
            [
                "--home",
                str(isolated_home / "home"),
                "--data-mode",
                "fixture",
                "--inference-mode",
                "fixture",
                "demo",
                "--out",
                str(isolated_home / "out"),
            ]
        )
    finally:
        mp.undo()
    assert code == 0
    return isolated_home / "out"


def test_demo_reproduces_every_committed_output(demo: Path) -> None:
    committed = sorted(OUTPUTS.glob("*.json"))
    assert len(committed) == len([p for p in REQUESTS.glob("*.json") if not p.stem.startswith("invalid")])
    for path in committed:
        old = json.loads(path.read_text(encoding="utf-8"))
        fresh = json.loads((demo / path.name).read_text(encoding="utf-8"))
        assert_close(normalise(fresh), normalise(old), path.name)
        md_old = path.with_suffix(".md").read_text(encoding="utf-8")
        md_new = (demo / path.with_suffix(".md").name).read_text(encoding="utf-8")
        assert stable_markdown(md_new, fresh) == stable_markdown(md_old, old), path.name


@pytest.mark.parametrize("path", sorted(OUTPUTS.glob("*.json")), ids=lambda p: p.stem)
def test_outputs_are_labelled_and_never_live(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    r = PositionForgeResponse.model_validate_json(text)
    assert '"data_status": "live"' not in text and '"source": "live"' not in text
    assert r.narrative.source.value == "fixture" and r.narrative.grounding == "verified"
    for s in r.instruments:
        assert s.data_status.value in ("fixture", "unavailable"), s.id
        for b in s.books:
            assert b.provenance.fixture_id and b.provenance.retrieved_at, s.id
    for o in r.orders:
        assert o.execution_mode.value in ("paper", "testnet", "plan_only")
        assert o.execution_mode.value == "testnet" or o.submission in (None, "simulated")
        if o.execution_mode.value == "testnet":
            assert o.venue.value == "1024ex_testnet" and o.submission == "replayed"
    for f in r.fills:
        assert f.execution_mode.value in ("paper", "testnet")
    if r.decision != "positions":
        assert r.execution_notice.startswith("NO ORDERS")


def test_ledger_replay_reproduces_the_reported_pnl(demo: Path, isolated_home: Path) -> None:
    checked = 0
    for path in sorted(demo.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not doc.get("ledger") or not doc.get("results"):
            continue
        ledger = Ledger(isolated_home / "home" / "positionforge" / "ledgers", doc["portfolio_id"])
        assert ledger.verify() == [], path.name
        state = replay(ledger.events())
        assert state.equity == pytest.approx(doc["results"]["equity"], abs=1e-6), path.name
        assert state.fees == pytest.approx(doc["results"]["fees_paid"], abs=1e-6), path.name
        assert state.equity == pytest.approx(state.cash + state.open_value, abs=1e-6)
        checked += 1
    assert checked >= 3


def test_ledger_cli_verbs(demo: Path, isolated_home: Path, capsys: pytest.CaptureFixture[str]) -> None:
    home = ["--home", str(isolated_home / "home"), "--data-mode", "fixture"]
    assert main([*home, "ledger", "list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    pid = next(p["portfolio_id"] for p in listed if "error" not in p)
    assert main([*home, "ledger", "show", pid]) == 0
    assert pid in capsys.readouterr().out
    assert main([*home, "ledger", "replay", pid]) == 0
    assert json.loads(capsys.readouterr().out)["hash_chain_ok"] is True
    assert main([*home, "ledger", "mark", pid]) == 0
    marked = json.loads(capsys.readouterr().out)
    assert "equity" in json.dumps(marked)
    assert main([*home, "ledger", "replay", pid]) == 0  # the mark appended to a still-valid chain
    assert main([*home, "ledger", "show", "pf-does-not-exist"]) == 1


def test_http_api_runs_an_example(tmp_path: Path) -> None:
    service = PositionForgeService(make_settings(tmp_path), audit=False)
    client = TestClient(create_app(service))
    assert client.get("/health").status_code == 200
    body = (REQUESTS / "low_liquidity_cap.json").read_text(encoding="utf-8")
    resp = client.post("/v1/run", content=body)
    assert resp.status_code == 200 and resp.json()["decision"] == "positions"
    md = client.post("/v1/run?format=markdown", content=body)
    assert md.status_code == 200 and "## Exact orders" in md.text
    bad = client.post("/v1/run", content=(REQUESTS / "invalid_probability.json").read_text(encoding="utf-8"))
    assert bad.status_code == 422


def test_local_agent_builds_on_its_port(tmp_path: Path) -> None:
    from snowbank_core.agent import build_agent

    agent = build_agent(PositionForgeService(make_settings(tmp_path), audit=False), port=8003)
    assert agent.address.startswith("agent1")
