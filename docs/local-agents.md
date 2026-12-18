# Local agents (uAgents) and protocols

Each product runs as its own local uAgent. Nothing is registered or published: the agents use a no-op
registration policy (no Almanac contract or API calls), no mailbox, no proxy, no telemetry, and resolve
addresses from a local address book. Publishing to Agentverse / ASI:One is a separate, deliberate step
that this repository does not perform.

## Start and stop

```bash
uv run marketgrid agent      # address printed on start, endpoint http://127.0.0.1:8001/submit
uv run thesislab agent       # http://127.0.0.1:8002/submit
uv run positionforge agent   # http://127.0.0.1:8003/submit
scripts/start_agents.sh      # all three agents and HTTP APIs in the background, logs in .snowbank/run/
scripts/start_agents.sh stop
uv run snowbank agents       # local address book: name, address, endpoint
```

Health: `curl http://127.0.0.1:8001/health` (agent REST endpoint) or `curl http://127.0.0.1:8101/health`
(HTTP API).

## Protocols

### AgentChatProtocol 0.3.0

`uagents_core.contrib.protocols.chat` (`ChatMessage`, `ChatAcknowledgement`, `TextContent`,
`EndSessionContent`). The agent acknowledges every message, interprets the text (a JSON request, raw or
in a ```json fence, or natural language the product supports), runs the product and replies with the
Markdown report plus the full JSON response (or a pointer to the typed protocol when the JSON exceeds
48 KB), then `EndSessionContent`. Validation failures come back as a list of fields and problems.

```bash
uv run marketgrid chat "Compare BTC on Riverbit testnet, Binance and the nearest Kalshi BTC contract"
```

### Typed product protocol

`Snowbank<Product>` (version = the product schema version). `SnowbankRequest{schema_version,
payload_json, response_format}` → `SnowbankResponse{status, request_id, payload_json, report_markdown}`.
`payload_json` is the product's versioned request/response JSON, validated with the same Pydantic models
as the CLI and HTTP API. It supports synchronous calls:

```bash
uv run marketgrid call --request packages/marketgrid/examples/requests/<file>.json --markdown
```

Programmatic use: `snowbank_core.agent.call_agent(settings, target="marketgrid", payload_json=..., schema_version="marketgrid.v1")`.

## Identity and seeds

Agent seeds are private keys. They are generated on first start into `.snowbank/agents/<name>.seed`
(mode 0600) or read from `<PRODUCT>_AGENT_SEED`. Only the public address is printed. Delete the seed file
to rotate the identity.

## Python 3.14

uAgents builds agents with `asyncio.get_event_loop_policy().get_event_loop()`. Python 3.14 no longer
creates a loop implicitly there and raises `RuntimeError: There is no current event loop`.
`snowbank_core.compat.ensure_event_loop()` creates and installs a loop and passes it to `Agent(loop=...)`.
Verified on Python 3.13.18 and 3.14.10 (`test_build_agent_constructs_without_running_loop`).

## Publishing later (not performed)

When the team decides to publish: give each agent a funded testnet identity or an Agentverse mailbox,
replace the local-only registration policy with uAgents' default policy, set `publish_agent_details=True`,
and follow the Agentverse/ASI:One registration flow. Review README text and pricing copy in `docs/` first.
