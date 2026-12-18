"""Publish mode: Agent options per mode, the agents.toml listing and the Agentverse admin commands.

No network: Agentverse and the local agents are replaced by an httpx MockTransport, and the
mailbox Agent is constructed with the Almanac contract lookup and manifest publishing stubbed out.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, ClassVar

import httpx
import pytest
from pydantic import BaseModel
from snowbank_core.agent import load_or_create_seed, publish_local_address, read_address_book
from snowbank_core.config import find_repo_root
from snowbank_core.errors import ConfigError
from snowbank_core.publish import (
    AgentListing,
    agent_listing,
    agent_options,
    load_agent_listings,
    scrub,
    write_listing_addresses,
)
from snowbank_core.runtime import RunContext
from snowbank_core.service import ProductService
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.unit

ROOT = find_repo_root(Path(__file__).resolve())
assert ROOT is not None
AGENTS_TOML = ROOT / "config" / "agents.toml"
TOKEN = "av-test-token-0123456789abcdef"


def _address(seed: str) -> str:
    from uagents_core.identity import Identity

    return str(Identity.from_seed(seed, 0).address)


class _Req(BaseModel):
    value: int = 0


class _Resp(BaseModel):
    status: str = "complete"


def _service(product: str, description: str = "") -> type[ProductService[Any, Any]]:
    class Stub(ProductService[_Req, _Resp]):
        version: ClassVar[str] = "0.0.1"
        schema_version: ClassVar[str] = f"{product}.v1"
        request_model = _Req
        response_model = _Resp
        package_root: ClassVar[Path] = Path(__file__).parent

        def execute(self, request: _Req, ctx: RunContext) -> _Resp:
            return _Resp()

        def render_markdown(self, response: _Resp) -> str:
            return "# stub"

    Stub.product = product
    Stub.description = description
    return Stub


# --------------------------------------------------------------------------------------------
# agent_options
# --------------------------------------------------------------------------------------------
def test_local_options_keep_the_local_only_runtime(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    service = _service("echo", "Echo service.")(settings)
    opts = agent_options(settings, service, name="echo", host="127.0.0.1", port=8189)
    assert opts["name"] == "echo"
    assert opts["seed"] == load_or_create_seed(settings, "echo")
    assert opts["endpoint"] == ["http://127.0.0.1:8189/submit"]
    assert opts["mailbox"] is False and opts["proxy"] is False
    assert opts["network"] == "testnet"
    assert opts["enable_agent_inspector"] is False
    assert opts["publish_agent_details"] is False
    assert opts["report_events"] is False
    assert opts["mark_inactive_on_shutdown"] is False
    assert opts["description"] == "Echo service."
    assert opts["handle_messages_concurrently"] is True
    assert type(opts["registration_policy"]).__name__ == "LocalOnlyRegistrationPolicy"
    assert type(opts["resolve"]).__name__ == "LocalAddressBookResolver"
    assert "readme_path" not in opts and "metadata" not in opts
    # products without a listing still build locally; the description falls back to the product name
    assert agent_options(settings, _service("echo")(settings), name="echo", host="h", port=1)["description"] == "echo"


def test_mailbox_options_publish_through_agentverse(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, agent_mode="mailbox")
    service = _service("marketgrid", "x" * 400)(settings)
    opts = agent_options(settings, service, name="marketgrid", host="127.0.0.1", port=8001)
    listing = agent_listing("marketgrid")
    assert opts["mailbox"] is True and opts["proxy"] is False
    assert "endpoint" not in opts  # an explicit endpoint would override the mailbox
    assert opts["network"] == "mainnet"
    assert opts["enable_agent_inspector"] is True
    assert opts["publish_agent_details"] is True
    assert opts["handle_messages_concurrently"] is True
    assert opts["host"] == "127.0.0.1"
    assert opts["name"] == listing.agent_name == "MarketGrid"
    assert opts["seed"] == load_or_create_seed(settings, "marketgrid")  # identity keyed by product
    readme = Path(opts["readme_path"])
    assert readme.is_absolute() and readme.is_file()
    assert readme.read_text(encoding="utf-8").startswith("# MarketGrid")
    assert opts["description"] == listing.description and len(opts["description"]) <= 300
    assert opts["metadata"]["categories"] == list(listing.categories)
    assert "prediction-markets" in opts["metadata"]["tags"]
    # API-only registration: the Almanac contract (which needs wallet funds) is never used
    assert type(opts["registration_policy"]).__name__ == "AlmanacApiRegistrationPolicy"
    assert type(opts["resolve"]).__name__ == "LocalThenGlobalResolver"


def test_mailbox_options_need_a_listing(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, agent_mode="mailbox")
    with pytest.raises(ConfigError, match=r"agents\.echo"):
        agent_options(settings, _service("echo")(settings), name="echo", host="127.0.0.1", port=1)


def test_local_then_global_resolver(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from uagents.resolver import GlobalResolver

    settings = make_settings(tmp_path, agent_mode="mailbox")
    sibling, stranger = _address("sibling"), _address("stranger")
    publish_local_address(settings, "thesislab", sibling, "http://127.0.0.1:8002/submit")
    calls: list[str] = []

    async def fake_global(self: Any, destination: str) -> tuple[str | None, list[str]]:
        calls.append(destination)
        return destination, ["https://agentverse.ai/v2/agents/mailbox/submit"]

    monkeypatch.setattr(GlobalResolver, "resolve", fake_global)
    resolver = agent_options(
        settings, _service("marketgrid")(settings), name="marketgrid", host="127.0.0.1", port=8001
    )["resolve"]
    loop = asyncio.new_event_loop()
    try:
        assert loop.run_until_complete(resolver.resolve(sibling)) == (sibling, ["http://127.0.0.1:8002/submit"])
        assert calls == []
        assert loop.run_until_complete(resolver.resolve(stranger))[1] == [
            "https://agentverse.ai/v2/agents/mailbox/submit"
        ]
        assert calls == [stranger]
    finally:
        loop.close()


def test_concurrent_startup_keeps_all_sibling_addresses(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    names = [f"agent-{n}" for n in range(8)]

    def publish(name: str) -> None:
        publish_local_address(settings, name, f"address-{name}", f"http://127.0.0.1/{name}")

    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        list(pool.map(publish, names))
    assert {k: v["address"] for k, v in read_address_book(settings).items()} == {
        name: f"address-{name}" for name in names
    }


def _stub_network(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    import uagents.agent as uagent_module

    published: list[tuple[str, str]] = []

    async def record_manifest(self: Any, manifest: dict[str, Any]) -> None:
        published.append((manifest["metadata"]["name"], manifest["metadata"]["version"]))

    monkeypatch.setattr(uagent_module, "get_almanac_contract", lambda network: None)
    monkeypatch.setattr(uagent_module.Agent, "publish_manifest", record_manifest)
    return published


def test_build_agent_in_mailbox_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from snowbank_core.agent import build_agent

    published = _stub_network(monkeypatch)
    settings = make_settings(tmp_path, agent_mode="mailbox")
    agent = build_agent(_service("thesislab")(settings), port=8002)
    agent._loop.run_until_complete(asyncio.sleep(0))  # run the manifest tasks (stubbed)
    listing = agent_listing("thesislab")
    assert agent.agent_type == "mailbox"
    assert agent.name == "ThesisLab"
    assert agent.metadata["tags"] == list(listing.tags)
    assert ("POST", "/connect") in agent._rest_handlers and ("GET", "/agent_info") in agent._rest_handlers
    profile = agent._build_registration_profile()  # what /connect sends; validates the 300-char limit
    assert profile.description == listing.description
    assert profile.readme.startswith("# ThesisLab")
    assert sorted(published) == [("AgentChatProtocol", "0.3.0"), ("SnowbankThesislab", "1.0.0")]
    # the local address book still points siblings at the loopback endpoint
    assert read_address_book(settings)["thesislab"]["endpoint"] == "http://127.0.0.1:8002/submit"


def test_public_endpoint_replaces_the_mailbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from snowbank_core.agent import build_agent

    url = "https://agents.example.org/marketgrid/submit"
    settings = make_settings(
        tmp_path,
        agent_mode="mailbox",
        public_endpoint="https://agents.example.org/{product}/submit",
        mailbox_fallback=False,
    )
    opts = agent_options(settings, _service("marketgrid")(settings), name="marketgrid", host="127.0.0.1", port=8001)
    assert opts["endpoint"] == [url] and opts["mailbox"] is False and opts["proxy"] is False
    assert opts["publish_agent_details"] is True and opts["network"] == "mainnet"
    assert type(opts["registration_policy"]).__name__ == "AlmanacApiRegistrationPolicy"

    _stub_network(monkeypatch)
    agent = build_agent(_service("marketgrid")(settings), port=8001)
    agent._loop.run_until_complete(asyncio.sleep(0))
    assert agent.agent_type != "mailbox"
    assert [e.url for e in agent._endpoints] == [url]  # what the Almanac registration advertises
    # siblings on the same host still use loopback
    assert read_address_book(settings)["marketgrid"]["endpoint"] == "http://127.0.0.1:8001/submit"


def test_build_agent_in_local_mode_publishes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from snowbank_core.agent import build_agent

    published = _stub_network(monkeypatch)
    agent = build_agent(_service("echo")(make_settings(tmp_path)), port=8189)
    agent._loop.run_until_complete(asyncio.sleep(0))
    assert agent.agent_type == "custom"
    assert published == []
    assert ("POST", "/connect") not in agent._rest_handlers
    assert agent._build_registration_profile().readme == ""


# --------------------------------------------------------------------------------------------
# config/agents.toml
# --------------------------------------------------------------------------------------------
def test_committed_listings_are_valid_and_match_the_readmes() -> None:
    from snowbank_core.agent import TYPED_PROTOCOL_VERSION
    from uagents_core.registration import AgentProfile, RegistrationRequest

    listings = load_agent_listings(AGENTS_TOML)
    assert set(listings) == {"marketgrid", "thesislab", "positionforge"}
    ports = {listing.port for listing in listings.values()}
    assert ports == {8001, 8002, 8003}
    assert len({listing.address for listing in listings.values()}) == len(listings)
    project_readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for product, listing in listings.items():
        readme = listing.readme_file(ROOT)
        text = readme.read_text(encoding="utf-8")
        assert readme == ROOT / "packages" / product / "agentverse" / "README.md"
        assert "![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)" in text
        assert "![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)" in text
        assert "Agent Chat Protocol 0.3.0" in text
        assert f"Snowbank{product.capitalize()}" in text
        assert f"typed protocol `{TYPED_PROTOCOL_VERSION}`, payload schema `{product}.v1`" in text
        assert len(listing.starter_prompts) == 4
        for prompt in listing.starter_prompts:
            assert prompt in text, f"{product} README is missing starter prompt {prompt!r}"
        # the registration models accept every field as written
        AgentProfile(description=listing.description, readme=text, starter_prompts=list(listing.starter_prompts))
        RegistrationRequest(address=listing.address, name=listing.agent_name, handle=listing.handle)
        assert listing.handle == f"snowbank-{product}"
        assert listing.address
        assert f"[`{listing.address}`]({listing.profile_url()})" in project_readme
    assert listings["thesislab"].address in listings["marketgrid"].starter_prompts[2]


def test_listing_loader_rejects_bad_files(tmp_path: Path) -> None:
    bad = tmp_path / "agents.toml"
    bad.write_text("[agents.x\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="cannot read"):
        load_agent_listings(bad)
    bad.write_text("title = 'no agents'\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="no \\[agents"):
        load_agent_listings(bad)
    text = AGENTS_TOML.read_text(encoding="utf-8")
    bad.write_text(text.replace('agent_name = "MarketGrid"', f'agent_name = "{"M" * 33}"'), encoding="utf-8")
    with pytest.raises(ConfigError, match=r"agents\.marketgrid"):
        load_agent_listings(bad)
    with pytest.raises(ValueError, match="agent1"):
        AgentListing(**{**load_agent_listings(AGENTS_TOML)["thesislab"].model_dump(), "address": "agent1short"})


def test_write_addresses_keeps_layout(tmp_path: Path) -> None:
    path = tmp_path / "agents.toml"
    shutil.copy(AGENTS_TOML, path)
    before = path.read_text(encoding="utf-8")
    mg, pf = _address("mg"), _address("pf")
    write_listing_addresses({"marketgrid": mg, "positionforge": pf}, path)
    listings = load_agent_listings(path)
    assert listings["marketgrid"].address == mg
    assert listings["positionforge"].address == pf
    assert listings["thesislab"].address == load_agent_listings(AGENTS_TOML)["thesislab"].address
    after = path.read_text(encoding="utf-8")
    assert after.count("\n") == before.count("\n")
    assert after.splitlines()[0] == before.splitlines()[0]  # comments kept
    with pytest.raises(ConfigError, match="not an agent1"):
        write_listing_addresses({"thesislab": "agent1nope"}, path)


def test_deploy_files_match_the_listings() -> None:
    listings = load_agent_listings(AGENTS_TOML)
    bootstrap = (ROOT / "deploy" / "aws" / "bootstrap.sh").read_text(encoding="utf-8")
    for product, listing in listings.items():
        assert f'"{product}:{listing.port}"' in bootstrap
    unit = (ROOT / "deploy" / "aws" / "snowbank-agent@.service").read_text(encoding="utf-8")
    assert "Environment=SNOWBANK_AGENT_MODE=mailbox" in unit
    assert "--host 127.0.0.1 --port ${SNOWBANK_AGENT_PORT}" in unit
    assert "Restart=always" in unit and "EnvironmentFile=/etc/snowbank/snowbank.env" in unit


def test_scrub() -> None:
    assert scrub(f"token {TOKEN} rejected", TOKEN) == "token *** rejected"
    assert scrub("nothing", None) == "nothing"


# --------------------------------------------------------------------------------------------
# snowbank agents connect | profile | addresses (fake transport)
# --------------------------------------------------------------------------------------------
@pytest.fixture
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Isolated environment: own SNOWBANK_HOME, no developer env files, a test key, a copy of agents.toml."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))  # no ~/.snowbank/secrets.env
    monkeypatch.chdir(tmp_path)  # no ./.env
    monkeypatch.delenv("SNOWBANK_ENV_FILE", raising=False)
    monkeypatch.setenv("SNOWBANK_HOME", str(tmp_path / ".snowbank"))
    monkeypatch.setenv("SNOWBANK_AGENT_MODE", "mailbox")
    monkeypatch.setenv("AGENTVERSE_API_KEY", TOKEN)
    config = tmp_path / "agents.toml"
    shutil.copy(AGENTS_TOML, config)
    monkeypatch.setenv("SNOWBANK_AGENTS_CONFIG", str(config))
    settings = make_settings(tmp_path, agent_mode="mailbox")
    addresses = {p: _address(p) for p in ("marketgrid", "thesislab", "positionforge")}
    for product, port in (("marketgrid", 8001), ("thesislab", 8002), ("positionforge", 8003)):
        publish_local_address(settings, product, addresses[product], f"http://127.0.0.1:{port}/submit")
    return {"addresses": addresses, "config": config}


def _agent_info(address: str) -> dict[str, Any]:
    return {
        "address": address,
        "prefix": "agent",
        "endpoints": [{"url": "https://agentverse.ai/v2/agents/mailbox/submit", "weight": 1}],
        "protocols": ["proto:" + "a" * 64, "proto:" + "b" * 64],
        "metadata": {"categories": ["finance"], "tags": ["finance"], "is_public": "True"},
        "agent_type": "mailbox",
        "port": 8001,
    }


def _run(argv: list[str], handler: Any, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    from snowbank_core.admin_cli import main

    code = main(argv, transport=httpx.MockTransport(handler))
    out = capsys.readouterr()
    text = out.out + out.err
    assert TOKEN not in text, "the Agentverse key leaked into CLI output"
    return code, text


def test_connect_posts_to_each_running_mailbox_agent(
    cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    addresses = cli_env["addresses"]
    seen: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, str(request.url)))
        port = request.url.port
        if port == 8002:
            raise httpx.ConnectError("connection refused", request=request)
        if port == 8003:
            return httpx.Response(404, json={"error": "not found"})  # local mode: no inspector
        if request.url.path == "/agent_info":
            return httpx.Response(200, json=_agent_info(addresses["marketgrid"]))
        assert request.url.path == "/connect" and request.method == "POST"
        body = json.loads(request.content)
        assert body["user_token"] == TOKEN and body["agent_type"] == "mailbox"
        return httpx.Response(200, json={"success": True, "detail": None})

    code, text = _run(["agents", "connect"], handler, capsys)
    assert code == 1  # two of three agents are not connectable
    assert f"ok   MarketGrid     {addresses['marketgrid']}  connected" in text
    assert "no agent answering at http://127.0.0.1:8002" in text
    assert "local mode" in text and "SNOWBANK_AGENT_MODE=mailbox" in text
    assert "snowbank agents profile" in text
    assert ("POST", "http://127.0.0.1:8001/connect") in seen
    assert not any(url.startswith("https://agentverse.ai") for _, url in seen)  # the agent talks to Agentverse


def test_connect_registers_a_public_endpoint_agent_as_custom(
    cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    address = cli_env["addresses"]["marketgrid"]
    url = "https://agents.example.org/marketgrid/submit"
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/agent_info":
            info = _agent_info(address) | {"agent_type": "custom", "endpoints": [{"url": url, "weight": 1}]}
            return httpx.Response(200, json=info)
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"success": True, "detail": None})

    code, text = _run(["agents", "connect", "--product", "marketgrid"], handler, capsys)
    assert code == 0
    assert bodies and bodies[0]["agent_type"] == "custom" and bodies[0]["endpoint"] == url
    assert f"public endpoint {url}" in text


def test_connect_reports_refusals_without_the_key(cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    address = cli_env["addresses"]["marketgrid"]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/agent_info":
            return httpx.Response(200, json=_agent_info(address))
        return httpx.Response(200, json={"success": False, "detail": f"Invalid token {TOKEN}"})

    code, text = _run(["agents", "connect", "--product", "marketgrid"], handler, capsys)
    assert code == 1
    assert "FAIL MarketGrid" in text and "Agentverse refused: Invalid token ***" in text


def test_connect_needs_the_key(
    cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("AGENTVERSE_API_KEY")

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request may be sent without a key")

    code, text = _run(["agents", "connect"], handler, capsys)
    assert code == 1 and "AGENTVERSE_API_KEY is not set" in text
    code, text = _run(["agents", "connect", "--product", "nope"], handler, capsys)
    assert code == 2 and "unknown product" in text


def test_profile_pushes_starter_prompts_readme_and_metadata(
    cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    address = cli_env["addresses"]["positionforge"]
    listing = load_agent_listings(cli_env["config"])["positionforge"]
    posts: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "http://127.0.0.1:8003/agent_info":
            return httpx.Response(200, json=_agent_info(address))
        assert url.startswith("https://agentverse.ai/v2/agents")
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        if request.method == "GET":
            assert url == f"https://agentverse.ai/v2/agents/{address}"
            return httpx.Response(200, json={"address": address})
        posts.append(json.loads(request.content))
        if posts[-1]["handle"]:
            return httpx.Response(409, json={"detail": "handle already taken"})
        return httpx.Response(200, json={})

    code, text = _run(["agents", "profile", "--product", "positionforge"], handler, capsys)
    assert code == 0, text
    assert [p["handle"] for p in posts] == [listing.handle, None]
    body = posts[-1]
    assert body["address"] == address and body["name"] == "PositionForge"
    assert body["profile"]["starter_prompts"] == list(listing.starter_prompts)
    assert body["profile"]["readme"].startswith("# PositionForge")
    assert body["profile"]["description"] == listing.description
    assert body["protocols"] == _agent_info(address)["protocols"]
    assert body["endpoints"][0]["url"] == "https://agentverse.ai/v2/agents/mailbox/submit"
    assert body["metadata"]["is_public"] == "True"
    assert "profile updated: 4 starter prompts" in text
    assert f"handle '{listing.handle}' not accepted: handle already taken" in text


def test_profile_requires_a_connected_agent(cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    address = cli_env["addresses"]["marketgrid"]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "127.0.0.1":
            return httpx.Response(200, json=_agent_info(address))
        if request.method == "GET":
            return httpx.Response(404, json={"detail": "not found"})
        raise AssertionError("must not POST a profile for an unknown agent")

    code, text = _run(["agents", "profile", "--product", "marketgrid"], handler, capsys)
    assert code == 1
    assert "run `snowbank agents connect` first" in text
    assert "edit the listing by hand" in text


def test_addresses_print_and_write(cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    addresses = cli_env["addresses"]

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("addresses never calls the network")

    code, text = _run(["agents", "addresses", "--json"], handler, capsys)
    rows = json.loads(text[: text.rindex("]") + 1])
    assert code == 0
    by_product = {r["product"]: r for r in rows}
    assert by_product["thesislab"]["address"] == addresses["thesislab"]
    assert by_product["thesislab"]["profile_url"] == (
        f"https://agentverse.ai/agents/details/{addresses['thesislab']}/profile"
    )
    code, text = _run(["agents", "addresses", "--write"], handler, capsys)
    assert code == 0 and "wrote 3 address(es)" in text
    written = load_agent_listings(cli_env["config"])
    assert {p: listing.address for p, listing in written.items()} == addresses


def test_addresses_write_in_local_mode_needs_set(
    cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SNOWBANK_AGENT_MODE", "local")

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("addresses never calls the network")

    code, text = _run(["agents", "addresses", "--write"], handler, capsys)
    assert code == 1 and "nothing to write" in text
    # Local agents must never overwrite the published deployment identities.
    assert load_agent_listings(cli_env["config"]) == load_agent_listings(AGENTS_TOML)
    remote = _address("remote-thesislab")
    code, text = _run(["agents", "addresses", "--write", "--set", f"thesislab={remote}"], handler, capsys)
    assert code == 0 and remote in text
    assert load_agent_listings(cli_env["config"])["thesislab"].address == remote
    code, text = _run(["agents", "addresses", "--set", "thesislab=agent1bad", "--write"], handler, capsys)
    assert code == 1 and "not an agent1" in text


def test_agents_without_action_prints_the_address_book(
    cli_env: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no network")

    code, text = _run(["agents"], handler, capsys)
    assert code == 0 and "address book:" in text and cli_env["addresses"]["marketgrid"] in text


class _AgentAndAgentverse(httpx.BaseTransport):
    """Loopback calls go to the real uAgents ASGI app; Agentverse calls go to ``agentverse``."""

    def __init__(self, agent: Any, agentverse: Any) -> None:
        self._asgi = httpx.ASGITransport(app=agent._server, client=("127.0.0.1", 50000))
        self._loop = agent._loop
        self._agentverse = agentverse

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != "127.0.0.1":
            response: httpx.Response = self._agentverse(request)
            return response

        async def go() -> httpx.Response:
            resp = await self._asgi.handle_async_request(request)
            content = await resp.aread()
            return httpx.Response(resp.status_code, headers=resp.headers, content=content)

        return self._loop.run_until_complete(go())


def test_connect_and_profile_against_the_real_agent_handlers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The CLI's /connect body is accepted by uAgents' own handler, and the profile update re-sends
    what that handler registers (address, endpoints, protocols) plus the starter prompts."""
    import uagents.agent as uagent_module
    from snowbank_core.agent import build_agent
    from snowbank_core.publish import AgentverseAdmin
    from uagents.mailbox import RegistrationResponse

    _stub_network(monkeypatch)
    registered: list[Any] = []

    async def fake_register(*, request: Any, identity: Any, prefix: Any, agentverse: Any, agent_details: Any) -> Any:
        registered.append((request, prefix, agent_details))
        return RegistrationResponse(success=True)

    monkeypatch.setattr(uagent_module, "register_in_agentverse", fake_register)
    settings = make_settings(tmp_path, agent_mode="mailbox")
    agent = build_agent(_service("thesislab")(settings), port=8002)
    listing = agent_listing("thesislab")
    posted: list[dict[str, Any]] = []

    def agentverse(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={"address": agent.address})
        posted.append(json.loads(request.content))
        return httpx.Response(200, json={})

    with AgentverseAdmin(settings, TOKEN, transport=_AgentAndAgentverse(agent, agentverse)) as admin:
        connected = admin.connect(listing)
        assert connected.ok, connected.message
        assert connected.address == agent.address
        request, prefix, details = registered[0]
        assert request.user_token == TOKEN and request.agent_type == "mailbox"
        assert prefix == "agent"  # mainnet identifier, the network ASI:One reads
        assert details.name == "ThesisLab"
        assert details.endpoints[0].url == "https://agentverse.ai/v2/agents/mailbox/submit"
        assert details.profile.readme.startswith("# ThesisLab")
        assert details.profile.starter_prompts == []  # the base Agent never sends them; `profile` does

        pushed = admin.push_profile(listing)
        assert pushed.ok, pushed.message
    body = posted[-1]
    assert body["address"] == details.address
    assert body["protocols"] == details.protocols
    assert [e["url"] for e in body["endpoints"]] == [e.url for e in details.endpoints]
    assert body["profile"]["starter_prompts"] == list(listing.starter_prompts)


def test_chat_handler_stops_answering_a_sender_over_its_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from snowbank_core.agent import build_agent
    from uagents import Model
    from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, TextContent

    _stub_network(monkeypatch)
    settings = make_settings(tmp_path, sender_limits=((2, 60),), blocked_senders=("agent1blocked",))
    agent = build_agent(_service("echo")(settings), port=8189)
    digest = Model.build_schema_digest(ChatMessage)
    handler = next(
        p.signed_message_handlers[digest] for p in agent.protocols.values() if digest in p.signed_message_handlers
    )

    class Ctx:
        def __init__(self) -> None:
            self.sent: list[tuple[str, Any]] = []
            self.agent = agent

        async def send(self, to: str, msg: Any) -> None:
            self.sent.append((to, msg))

    def deliver(sender: str) -> list[Any]:
        ctx = Ctx()
        agent._loop.run_until_complete(handler(ctx, sender, ChatMessage(content=[TextContent(text="help")])))
        return [m for _, m in ctx.sent]

    assert len(deliver("agent1bot")) >= 2  # ack + help
    assert len(deliver("agent1bot")) >= 2
    notice = deliver("agent1bot")  # third message in 60 s: one ack + one short notice
    assert isinstance(notice[0], ChatAcknowledgement) and len(notice) == 2
    assert "pausing requests" in notice[1].text()
    assert deliver("agent1bot") == []  # later rejections are silent
    assert deliver("agent1blocked") == []  # blocked senders never get a reply
    assert len(deliver("agent1human")) >= 2  # other senders are unaffected


def test_public_endpoint_keeps_a_low_weight_mailbox_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from snowbank_core.agent import build_agent

    url = "https://agents.example.org/thesislab/submit"
    settings = make_settings(
        tmp_path, agent_mode="mailbox", public_endpoint="https://agents.example.org/{product}/submit"
    )
    opts = agent_options(settings, _service("thesislab")(settings), name="thesislab", host="127.0.0.1", port=8002)
    mailbox = "https://agentverse.ai/v2/agents/mailbox/submit"
    assert opts["endpoint"] == {url: {"weight": 99}, mailbox: {"weight": 1}}
    _stub_network(monkeypatch)
    agent = build_agent(_service("thesislab")(settings), port=8002)
    agent._loop.run_until_complete(asyncio.sleep(0))
    assert {e.url: e.weight for e in agent._endpoints} == {url: 99, mailbox: 1}
    assert agent.agent_type == "mailbox"  # still polls the mailbox, so ASI:One keeps reaching it
