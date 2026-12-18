"""ProductService, HTTP API, CLI and agent helpers with a minimal in-test product."""

from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import ClassVar

import pytest
from fastapi.testclient import TestClient
from pydantic import Field
from snowbank_core.agent import load_or_create_seed, publish_local_address, read_address_book
from snowbank_core.cli import build_cli
from snowbank_core.compat import ensure_event_loop
from snowbank_core.http_api import create_app
from snowbank_core.runtime import RunContext
from snowbank_core.schemas import ResultStatus, RunMetadata, StrictModel, ValidationIssue
from snowbank_core.service import ProductService, extract_json_object
from snowbank_core.testing import make_settings
from snowbank_core.validation import issue

pytestmark = pytest.mark.integration


class EchoRequest(StrictModel):
    schema_version: str = "echo.v1"
    value: float = Field(ge=0)
    limit: float = 10


class EchoResponse(StrictModel):
    status: ResultStatus
    doubled: float
    metadata: RunMetadata


class EchoService(ProductService[EchoRequest, EchoResponse]):
    product: ClassVar[str] = "echo"
    version: ClassVar[str] = "0.0.1"
    schema_version: ClassVar[str] = "echo.v1"
    request_model = EchoRequest
    response_model = EchoResponse
    package_root: ClassVar[Path] = Path(__file__).parent

    def validate_semantics(self, request: EchoRequest) -> list[ValidationIssue]:
        if request.value > request.limit:
            return [issue("value", f"must not exceed limit ({request.limit})", value=request.value)]
        return []

    def execute(self, request: EchoRequest, ctx: RunContext) -> EchoResponse:
        return EchoResponse(
            status=ResultStatus.COMPLETE,
            doubled=request.value * 2,
            metadata=ctx.metadata(as_of=ctx.clock.now(), input_sha256=self.request_hash(request)),
        )

    def render_markdown(self, response: EchoResponse) -> str:
        return f"# Echo\n\ndoubled = {response.doubled}"


def test_service_run_validates_and_audits(tmp_path: Path) -> None:
    svc = EchoService(make_settings(tmp_path))
    resp = svc.run({"value": 2})
    assert resp.doubled == 4 and resp.metadata.product == "echo"
    assert svc.audit is not None and svc.audit.load(resp.metadata.request_id)["status"] == "complete"
    with pytest.raises(Exception) as exc:
        svc.run({"value": 50})
    assert "limit" in str(exc.value)


def test_http_api_routes(tmp_path: Path) -> None:
    client = TestClient(create_app(EchoService(make_settings(tmp_path))))
    assert client.get("/health").json()["product"] == "echo"
    assert "properties" in client.get("/v1/schema/request").json()
    ok = client.post("/v1/run", content=json.dumps({"value": 3}))
    assert ok.status_code == 200 and ok.json()["doubled"] == 6
    md = client.post("/v1/run?format=markdown", content=json.dumps({"value": 3}))
    assert md.text.startswith("# Echo")
    bad = client.post("/v1/run", content=json.dumps({"value": -1, "extra": 1}))
    assert bad.status_code == 422
    fields = {i["field"] for i in bad.json()["issues"]}
    assert fields == {"value", "extra"}
    rid = ok.json()["metadata"]["request_id"]
    assert client.get(f"/v1/runs/{rid}").json()["request_id"] == rid
    ask = client.post("/v1/ask", json={"text": '```json\n{"value": 1}\n```'})
    assert ask.status_code == 200 and ask.json()["response"]["doubled"] == 2


def test_cli_run_and_invalid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    main = build_cli(EchoService, default_http_port=8199, default_agent_port=8099)
    req = tmp_path / "r.json"
    req.write_text(json.dumps({"value": 1.5}))
    assert (
        main(
            [
                "--data-mode",
                "fixture",
                "--inference-mode",
                "off",
                "run",
                "--request",
                str(req),
                "--format",
                "json",
                "--out",
                str(tmp_path / "out"),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["doubled"] == 3
    assert list((tmp_path / "out").glob("*.md"))
    req.write_text(json.dumps({"value": "x"}))
    assert main(["run", "--request", str(req)]) == 2
    assert "value" in capsys.readouterr().err


def test_extract_json_object() -> None:
    assert extract_json_object('please run ```json\n{"a": 1}\n``` thanks') == {"a": 1}
    assert extract_json_object('{"a": 2}') == {"a": 2}
    assert extract_json_object("what is the BTC basis?") is None


def test_seed_file_is_private_and_stable(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    seed = load_or_create_seed(settings, "echo")
    path = settings.agents_dir / "echo.seed"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert load_or_create_seed(settings, "echo") == seed
    publish_local_address(settings, "echo", "agent1qtest", "http://127.0.0.1:1/submit")
    assert read_address_book(settings)["echo"]["address"] == "agent1qtest"


def test_event_loop_shim() -> None:
    loop = ensure_event_loop()
    assert not loop.is_closed()


def test_build_agent_constructs_without_running_loop(tmp_path: Path) -> None:
    """Regression: Python 3.14 removed implicit loop creation; uAgents construction must still work."""
    from snowbank_core.agent import build_agent

    agent = build_agent(EchoService(make_settings(tmp_path)), port=8189)
    assert agent.address.startswith("agent1")
    book = read_address_book(make_settings(tmp_path))
    assert book["echo"]["endpoint"] == "http://127.0.0.1:8189/submit"
    digests = set(agent.protocols.keys())
    from uagents_core.contrib.protocols.chat import chat_protocol_spec

    assert any(d == chat_protocol_spec.digest for d in digests)
