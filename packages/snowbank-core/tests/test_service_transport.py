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


def test_html_report_escapes_raw_html_and_badges_status() -> None:
    from snowbank_core.html import markdown_to_html, report_page

    md = "# Report\n\n| source | status |\n| --- | --- |\n| kalshi | LIVE |\n\nRule text: <script>alert(1)</script>\n\n`LIVE in code`"
    out = markdown_to_html(md)
    assert "<script>" not in out
    assert "&lt;script&gt;" in out
    assert '<span class="badge badge-live">LIVE</span>' in out
    assert "<code>LIVE in code</code>" in out
    page = report_page(md, title="t", product="echo")
    assert page.startswith("<!doctype html>") and "SNOWBANK · ECHO" in page


def test_http_console_examples_and_html_format(tmp_path: Path) -> None:
    examples = tmp_path / "examples" / "requests"
    examples.mkdir(parents=True)
    (examples / "double.json").write_text(json.dumps({"value": 2}))

    class LocalEcho(EchoService):
        package_root: ClassVar[Path] = tmp_path

    client = TestClient(create_app(LocalEcho(make_settings(tmp_path))))
    page = client.get("/")
    assert page.status_code == 200 and "double.json" in page.text
    assert client.get("/v1/examples/double.json").json() == {"value": 2}
    assert client.get("/v1/examples/..%2F..%2Fetc%2Fpasswd").status_code == 404
    html = client.post("/v1/run?format=html", content=json.dumps({"value": 2}))
    assert html.status_code == 200 and "text/html" in html.headers["content-type"]
    assert "doubled = 4" in html.text


def test_http_unhandled_error_returns_clean_500(tmp_path: Path) -> None:
    class Broken(EchoService):
        def execute(self, request: EchoRequest, ctx: RunContext) -> EchoResponse:
            raise ValueError("boom api_key=supersecret123")

    client = TestClient(create_app(Broken(make_settings(tmp_path))))
    resp = client.post("/v1/run", content=json.dumps({"value": 1}))
    assert resp.status_code == 500
    assert resp.json()["code"] == "internal_error"
    assert "supersecret123" not in resp.text


def test_cli_unhandled_error_exit_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broken(EchoService):
        def execute(self, request: EchoRequest, ctx: RunContext) -> EchoResponse:
            raise RuntimeError("kaboom")

    monkeypatch.chdir(tmp_path)
    main = build_cli(Broken, default_http_port=8199, default_agent_port=8099)
    assert main(["--home", str(tmp_path / "h"), "run", "--json", '{"value": 1}']) == 1
    assert "internal error: RuntimeError: kaboom" in capsys.readouterr().err


def test_html_tables_without_blank_line_and_cell_badges() -> None:
    """Regression: a table directly under a caption line must render as a table; status cells get badges."""
    from snowbank_core.html import markdown_to_html

    md = "**BTC price**: consensus 44,474\n| venue | data |\n| --- | --- |\n| okx | live |\n| riverbit | non_comparable (not counted) |"
    out = markdown_to_html(md)
    assert "<table>" in out
    assert '<span class="badge badge-live">LIVE</span>' in out
    assert "NON_COMPARABLE</span> (not counted)" in out
