"""Publish mode: how each product's uAgent is configured, listed and connected to Agentverse.

``SNOWBANK_AGENT_MODE`` selects one of two configurations (:func:`agent_options`):

* ``local`` (default, used by tests): no-op registration, local address-book resolver, no
  mailbox, nothing published. Byte-for-byte the behaviour of the local-only runtime.
* ``mailbox``: the agent receives messages through its Agentverse mailbox, registers on the
  mainnet Almanac API, publishes its profile (description, README, metadata) when connected and
  publishes its protocol manifests. That makes it reachable from Agentverse and ASI:One while the
  process only makes outbound calls; its HTTP server stays on 127.0.0.1.

Registration in mailbox mode uses the Almanac **API** policy only. uAgents' default policy would
also try to register on the mainnet Almanac **contract**, which needs the agent wallet to hold the
contract's registration stake plus gas (``uagents/registration.py`` ``LedgerBasedRegistrationPolicy``).
The API registration is free (a signed attestation) and is what the Almanac resolver queries
first, so no wallet funds can ever be spent here.

``config/agents.toml`` is the committed listing (names, descriptions, starter prompts, tags and the
published addresses). The ``snowbank agents connect|profile|addresses`` commands are implemented
by :class:`AgentverseAdmin`; every HTTP call goes through one injectable ``httpx`` client so tests
use a mock transport. The Agentverse API key is passed in by the caller, used only as a Bearer
header and scrubbed from anything that is printed.
"""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from snowbank_core.agent import (
    _local_only_policy,
    _local_resolver,
    load_or_create_seed,
    read_address_book,
)
from snowbank_core.config import Settings, find_repo_root
from snowbank_core.errors import ConfigError
from snowbank_core.service import ProductService

AGENTVERSE_PROFILE_URL = "https://agentverse.ai/agents/details/{address}/profile"
ASI_ONE_URL = "https://asi1.ai"
# statuses on which a profile update is retried without the (first come, first served) handle
_HANDLE_REJECTED = frozenset({400, 406, 409, 422})
_ADDRESS = re.compile(r"^agent1[02-9ac-hj-np-z]{59}$")  # bech32, 65 characters in total


# --------------------------------------------------------------------------------------------
# config/agents.toml
# --------------------------------------------------------------------------------------------
class AgentListing(BaseModel):
    """One product's public listing. Field limits mirror uagents-core's registration models."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    product: str
    name: str = Field(min_length=1, max_length=80)  # display name (AgentUpdates.name)
    agent_name: str = Field(min_length=1, max_length=32)  # uAgent name (RegistrationRequest.name)
    handle: str = Field(min_length=1, max_length=40)  # suggestion; RegistrationRequest.handle
    description: str = Field(min_length=1, max_length=300)  # AgentProfile.description
    port: int = Field(ge=1, le=65535)
    readme: str  # repository-relative path of the Agentverse profile README
    categories: tuple[str, ...] = Field(min_length=1)
    tags: tuple[str, ...] = Field(min_length=1)
    starter_prompts: tuple[str, ...] = Field(min_length=1, max_length=8)
    address: str = ""  # filled in by `snowbank agents addresses --write`

    @field_validator("address")
    @classmethod
    def _address_shape(cls, value: str) -> str:
        if value and not _ADDRESS.fullmatch(value):
            raise ValueError("must be empty or an agent1... address")
        return value

    @field_validator("starter_prompts")
    @classmethod
    def _prompts_non_empty(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not p.strip() for p in value):
            raise ValueError("starter prompts must not be blank")
        return value

    def readme_file(self, root: Path | None = None) -> Path:
        base = root or find_repo_root() or Path.cwd()
        return (base / self.readme).resolve()

    def metadata(self) -> dict[str, Any]:
        """Agent metadata sent with the Agentverse registration (string values only)."""
        return {"categories": list(self.categories), "tags": list(self.tags), "is_public": "True"}

    def profile_url(self, address: str | None = None) -> str | None:
        addr = address or self.address
        return AGENTVERSE_PROFILE_URL.format(address=addr) if addr else None


def agents_config_path(root: Path | None = None) -> Path:
    override = os.environ.get("SNOWBANK_AGENTS_CONFIG")
    if override:
        return Path(override).expanduser()
    base = root or find_repo_root() or Path.cwd()
    return base / "config" / "agents.toml"


def load_agent_listings(path: Path | None = None) -> dict[str, AgentListing]:
    """Read and validate ``config/agents.toml``; keys are product names."""
    path = path or agents_config_path()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot read agent listings {path}: {exc}") from exc
    agents = data.get("agents")
    if not isinstance(agents, dict) or not agents:
        raise ConfigError(f"{path} has no [agents.<product>] tables")
    listings: dict[str, AgentListing] = {}
    for product, raw in agents.items():
        if not isinstance(raw, dict):
            raise ConfigError(f"{path}: [agents.{product}] must be a table")
        try:
            listings[product] = AgentListing(product=product, **raw)
        except ValidationError as exc:
            raise ConfigError(f"{path}: [agents.{product}] is invalid: {exc}") from exc
    return listings


def agent_listing(product: str, path: Path | None = None) -> AgentListing:
    listings = load_agent_listings(path)
    if product not in listings:
        raise ConfigError(f"no [agents.{product}] listing in {path or agents_config_path()}")
    return listings[product]


def write_listing_addresses(addresses: dict[str, str], path: Path | None = None) -> Path:
    """Set ``address = "..."`` in the given ``[agents.<product>]`` tables, keeping comments/layout."""
    path = path or agents_config_path()
    for product, address in addresses.items():
        if not _ADDRESS.fullmatch(address):
            raise ConfigError(f"refusing to write '{address}' for {product}: not an agent1... address")
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    section: str | None = None
    done: set[str] = set()
    header = re.compile(r"^\s*\[agents\.([A-Za-z0-9_-]+)\]\s*(#.*)?$")
    address_line = re.compile(r"^(\s*)address\s*=\s*\"[^\"]*\"\s*(#.*)?$")
    for i, line in enumerate(lines):
        if line.lstrip().startswith("["):
            m = header.match(line.rstrip("\n"))
            section = m.group(1) if m else None
            continue
        m = address_line.match(line.rstrip("\n"))
        if section in addresses and section not in done and m:
            newline = "\n" if line.endswith("\n") else ""
            lines[i] = f'{m.group(1)}address = "{addresses[section]}"{newline}'
            done.add(section)
    missing = set(addresses) - done
    if missing:
        raise ConfigError(f"{path}: no address line in [agents.{', '.join(sorted(missing))}]")
    text = "".join(lines)
    tomllib.loads(text)  # never write a file that no longer parses
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    return path


# --------------------------------------------------------------------------------------------
# uAgent options
# --------------------------------------------------------------------------------------------
def _almanac_api_policy() -> Any:
    """The free half of uAgents' default policy: signed attestation to the Almanac API."""
    from uagents.registration import AlmanacApiRegistrationPolicy
    from uagents_core.config import AgentverseConfig

    return AlmanacApiRegistrationPolicy(almanac_api=AgentverseConfig().almanac_api)


def _local_then_global_resolver(settings: Settings) -> Any:
    """Siblings on this host are reached directly; everyone else through the Almanac."""
    from uagents.resolver import GlobalResolver, Resolver
    from uagents_core.config import AgentverseConfig

    local = _local_resolver(settings)
    remote = GlobalResolver(almanac_api_url=AgentverseConfig().almanac_api)

    class LocalThenGlobalResolver(Resolver):  # type: ignore[misc]
        async def resolve(self, destination: str) -> tuple[str | None, list[str]]:
            address, endpoints = await local.resolve(destination)
            if address is not None and endpoints:
                return address, endpoints
            result: tuple[str | None, list[str]] = await remote.resolve(destination)
            return result

    return LocalThenGlobalResolver()


def agent_options(
    settings: Settings,
    service: ProductService[Any, Any],
    *,
    name: str,
    host: str,
    port: int,
) -> dict[str, Any]:
    """Keyword arguments for ``uagents.Agent`` (everything except ``loop``).

    ``name`` is the identity name: it selects the seed (``<home>/agents/<name>.seed``) and the
    local address-book entry. In mailbox mode the uAgent's public name comes from the listing.
    """
    common: dict[str, Any] = {
        "seed": load_or_create_seed(settings, name),
        "port": port,
        "host": host,
        "handle_messages_concurrently": True,
    }
    if settings.agent_mode == "local":
        return {
            **common,
            "name": name,
            "endpoint": [f"http://{host}:{port}/submit"],
            "mailbox": False,
            "proxy": False,
            "registration_policy": _local_only_policy(),
            "resolve": _local_resolver(settings),
            "network": "testnet",
            "enable_agent_inspector": False,
            "publish_agent_details": False,
            "report_events": False,
            "mark_inactive_on_shutdown": False,
            "description": service.description or service.product,
        }
    listing = agent_listing(service.product)
    readme = listing.readme_file()
    if not readme.is_file():
        raise ConfigError(f"Agentverse README for {service.product} not found: {readme}")
    # Default: no endpoint, because an explicit endpoint overrides the mailbox
    # (uagents.config.parse_endpoint_config). With SNOWBANK_PUBLIC_ENDPOINT the agent registers its
    # own public URL instead, and delivery no longer depends on the Agentverse mailbox quota.
    # "{product}" in the URL is replaced, so one setting serves every agent on a host.
    public = settings.public_endpoint.replace("{product}", service.product) if settings.public_endpoint else None
    transport: dict[str, Any]
    if public is None:
        transport = {"mailbox": True}
    elif settings.mailbox_fallback:
        # Senders pick endpoints by weight and fall back on failure: the public URL takes almost all
        # traffic, and the mailbox (still polled, because its URL is listed) catches the rest.
        from uagents.config import AgentverseConfig

        mailbox_url = AgentverseConfig().mailbox_endpoint
        transport = {"endpoint": {public: {"weight": 99}, mailbox_url: {"weight": 1}}, "mailbox": False}
    else:
        transport = {"endpoint": [public], "mailbox": False}
    return {
        **common,
        "name": listing.agent_name,
        **transport,
        "proxy": False,
        "registration_policy": _almanac_api_policy(),
        "resolve": _local_then_global_resolver(settings),
        "network": "mainnet",
        "enable_agent_inspector": True,  # serves /agent_info and /connect, loopback clients only
        "publish_agent_details": True,
        "report_events": True,
        "readme_path": str(readme),
        "description": listing.description,
        "metadata": listing.metadata(),
    }


# --------------------------------------------------------------------------------------------
# Agentverse admin (snowbank agents connect | profile | addresses)
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class StepResult:
    product: str
    ok: bool
    message: str
    address: str | None = None


def scrub(text: str, secret: str | None) -> str:
    """Remove a secret from text that is about to be printed."""
    if secret:
        text = text.replace(secret, "***")
    return text


class AgentverseAdmin:
    """Talks to the local agents (``/agent_info``, ``/connect``) and to the Agentverse agents API."""

    def __init__(
        self,
        settings: Settings,
        token: str,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 60.0,
    ) -> None:
        from uagents_core.config import AgentverseConfig

        self.settings = settings
        self._token = token
        self._agentverse = AgentverseConfig()
        self._client = httpx.Client(transport=transport, timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> AgentverseAdmin:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- helpers ------------------------------------------------------------------------------
    def local_base(self, listing: AgentListing) -> str:
        """http://127.0.0.1:<port> of the running agent (port from the address book, else the listing)."""
        entry = read_address_book(self.settings).get(listing.product) or {}
        port = urlparse(str(entry.get("endpoint", ""))).port or listing.port
        return f"http://127.0.0.1:{port}"

    def _clean(self, text: str) -> str:
        return scrub(text, self._token)[:400]

    def _detail(self, resp: httpx.Response) -> str:
        try:
            body = resp.json()
        except ValueError:
            return self._clean(resp.text)
        if isinstance(body, dict):
            detail = body.get("detail") or body.get("error") or body
            return self._clean(str(detail))
        return self._clean(str(body))

    def agent_info(self, listing: AgentListing) -> tuple[dict[str, Any] | None, str]:
        """``/agent_info`` of the running agent, or ``None`` and the reason."""
        base = self.local_base(listing)
        try:
            resp = self._client.get(f"{base}/agent_info")
        except httpx.HTTPError as exc:
            return None, f"no agent answering at {base} ({type(exc).__name__}); start it first"
        if resp.status_code == 404:
            return None, (
                f"agent at {base} has no /agent_info: it runs in local mode; restart it with SNOWBANK_AGENT_MODE=mailbox"
            )
        if resp.status_code != 200:
            return None, f"/agent_info at {base} returned HTTP {resp.status_code}: {self._detail(resp)}"
        info = resp.json()
        if not isinstance(info, dict) or "address" not in info:
            return None, f"/agent_info at {base} returned an unexpected body"
        if info.get("agent_type") not in {"mailbox", "custom"}:
            return None, (
                f"agent at {base} is a '{info.get('agent_type')}' agent, not a mailbox or public-endpoint agent; "
                "restart it with SNOWBANK_AGENT_MODE=mailbox"
            )
        return info, ""

    # -- commands -----------------------------------------------------------------------------
    def connect(self, listing: AgentListing) -> StepResult:
        """POST the Agentverse connect request to the agent's own /connect (what the Inspector does)."""
        from uagents_core.registration import AgentverseConnectRequest

        info, why = self.agent_info(listing)
        if info is None:
            return StepResult(listing.product, False, why)
        # A public-endpoint agent (SNOWBANK_PUBLIC_ENDPOINT) registers as "custom" with its own URL, so
        # Agentverse and ASI:One deliver to that URL instead of the mailbox.
        agent_type = str(info.get("agent_type") or "mailbox")
        public = next((e.get("url") for e in info.get("endpoints") or [] if isinstance(e, dict)), None)
        request = (
            AgentverseConnectRequest(user_token=self._token, agent_type="custom", endpoint=public)
            if agent_type == "custom" and public
            else AgentverseConnectRequest(user_token=self._token, agent_type="mailbox")
        )
        body = request.model_dump(mode="json")
        base = self.local_base(listing)
        try:
            resp = self._client.post(f"{base}/connect", json=body)
        except httpx.HTTPError as exc:
            return StepResult(
                listing.product, False, f"/connect at {base} failed: {type(exc).__name__}", info["address"]
            )
        if resp.status_code != 200:
            return StepResult(
                listing.product,
                False,
                f"/connect returned HTTP {resp.status_code}: {self._detail(resp)}",
                info["address"],
            )
        result = resp.json() if resp.content else {}
        if isinstance(result, dict) and result.get("success"):
            how = f"public endpoint {public}" if request.agent_type == "custom" else "mailbox"
            return StepResult(listing.product, True, f"connected: {how} registered on Agentverse", info["address"])
        detail = result.get("detail") if isinstance(result, dict) else result
        return StepResult(listing.product, False, f"Agentverse refused: {self._clean(str(detail))}", info["address"])

    def push_profile(self, listing: AgentListing, root: Path | None = None) -> StepResult:
        """Re-register the connected agent with starter prompts, README, description and metadata.

        This is the update branch of ``uagents_core.utils.registration._register_in_agentverse``:
        once the agent exists on Agentverse (after ``connect``), a POST of ``RegistrationRequest``
        to the agents API with the owner's Bearer key updates it. The body matches what the agent's
        own /connect sends (same address, endpoints, protocols, agent type) plus
        ``profile.starter_prompts``, which the base ``Agent`` never sends.
        """
        from uagents_core.registration import AgentProfile, RegistrationRequest

        info, why = self.agent_info(listing)
        if info is None:
            return StepResult(listing.product, False, why)
        address = str(info["address"])
        agents_api = self._agentverse.agents_api
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            existing = self._client.get(f"{agents_api}/{address}", headers=headers)
        except httpx.HTTPError as exc:
            return StepResult(listing.product, False, f"Agentverse unreachable: {type(exc).__name__}", address)
        if existing.status_code == 404:
            return StepResult(
                listing.product, False, "not on Agentverse yet: run `snowbank agents connect` first", address
            )
        if existing.status_code != 200:
            return StepResult(
                listing.product,
                False,
                f"Agentverse lookup returned HTTP {existing.status_code}: {self._detail(existing)}",
                address,
            )
        readme_path = listing.readme_file(root)
        try:
            readme = readme_path.read_text(encoding="utf-8")
        except OSError as exc:
            return StepResult(listing.product, False, f"cannot read {readme_path}: {exc}", address)

        def body(handle: str | None) -> str:
            request = RegistrationRequest(
                address=address,
                name=listing.agent_name,
                handle=handle,
                profile=AgentProfile(
                    description=listing.description,
                    readme=readme,
                    starter_prompts=list(listing.starter_prompts),
                ),
                endpoints=info.get("endpoints") or [],
                protocols=info.get("protocols") or [],
                metadata=info.get("metadata") or listing.metadata(),
            )
            return str(request.model_dump_json())

        post_headers = {**headers, "Content-Type": "application/json"}
        note = ""
        try:
            resp = self._client.post(agents_api, content=body(listing.handle), headers=post_headers)
            if resp.status_code in _HANDLE_REJECTED:
                # Handles are first come, first served: keep the profile, drop the handle.
                note = f" (handle '{listing.handle}' not accepted: {self._detail(resp)}; set one in the Agentverse UI)"
                resp = self._client.post(agents_api, content=body(None), headers=post_headers)
        except httpx.HTTPError as exc:
            return StepResult(listing.product, False, f"Agentverse unreachable: {type(exc).__name__}", address)
        if resp.status_code != 200:
            return StepResult(
                listing.product,
                False,
                f"profile update returned HTTP {resp.status_code}: {self._detail(resp)}",
                address,
            )
        summary = (
            f"profile updated: {len(listing.starter_prompts)} starter prompts, README {len(readme):,} chars, "
            f"tags {', '.join(listing.tags)}{note}"
        )
        return StepResult(listing.product, True, summary, address)


def published_addresses(settings: Settings, listings: dict[str, AgentListing]) -> dict[str, str]:
    """Addresses of this host's agents (local address book), for products that have a listing."""
    book = read_address_book(settings)
    out: dict[str, str] = {}
    for product in listings:
        address = str((book.get(product) or {}).get("address", ""))
        if _ADDRESS.fullmatch(address):
            out[product] = address
    return out


MANUAL_PROFILE_STEPS = """\
If an update keeps failing, edit the listing by hand: open the agent's Agentverse profile (link
from `snowbank agents addresses`) while signed in as the owner, then paste the README file, the
description, the starter prompts and the tags from config/agents.toml.
"""
