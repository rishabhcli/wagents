# Local agents (uAgents) and protocols

Each product runs as its own uAgent in one of two modes, chosen with `SNOWBANK_AGENT_MODE`:

- `local` (default, used by tests): nothing is registered or published. The agents use a no-op
  registration policy (no Almanac contract or API calls), no mailbox, no proxy, no telemetry, and
  resolve addresses from a local address book.
- `mailbox`: the agents are reachable on Agentverse and ASI:One through an Agentverse mailbox. See
  [Publishing on Agentverse](#publishing-on-agentverse-mailbox-mode) below.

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

The `Snowbank<Product>` protocol uses version `1.0.0`. The payload keeps its product schema
identifier, such as `marketgrid.v1`.

`SnowbankRequest{schema_version,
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

## Publishing on Agentverse (mailbox mode)

`snowbank_core.publish.agent_options` builds the uAgent arguments for each mode. In `mailbox` mode:

| setting | value | why |
| --- | --- | --- |
| `mailbox` | `True`, no explicit endpoint | messages arrive through the Agentverse mailbox; the process only makes outbound calls |
| registration | Almanac **API** policy | free signed attestation; the default policy would also try the mainnet Almanac contract, which needs wallet funds |
| `network` | `mainnet` | the `agent://` Almanac that Agentverse and ASI:One resolve |
| resolver | local address book first, then the Almanac | siblings on the same host talk directly |
| `enable_agent_inspector` | `True` | serves `/agent_info` and `/connect`, to loopback clients only |
| `publish_agent_details` | `True` | `/connect` sends the description and README |
| `readme_path`, `description`, `metadata` | from `config/agents.toml` | the Agentverse profile and search tags |
| manifests | published | both protocols' manifests go to the Almanac |
| `handle_messages_concurrently` | `True` (both modes) | long runs do not block other chats |

`config/agents.toml` is the committed listing: display name, uAgent name (32 characters at most,
the Agentverse registration limit), handle suggestion, description, starter prompts, tags, port and
the published address. Each agent's profile README is `packages/<product>/agentverse/README.md`.

The flow, on the host that runs the agents (see `deploy/aws/README.md` for the AWS box):

```bash
SNOWBANK_AGENT_MODE=mailbox uv run marketgrid agent     # same for thesislab and positionforge
uv run snowbank agents connect          # POST AgentverseConnectRequest to each agent's /connect
uv run snowbank agents profile          # starter prompts, README, metadata
uv run snowbank agents addresses        # names, addresses, Agentverse profile links
uv run snowbank agents addresses --write              # on the mailbox host: fill config/agents.toml
uv run snowbank agents addresses --write --set thesislab=agent1...   # from another machine
```

- `connect` needs a write-capable Agentverse key in `AGENTVERSE_API_KEY` (or name another secret
  with `--key-env`). It does what the Agentverse Inspector does in a browser: the agent proves its
  identity and registers its mailbox and profile. Output shows success or the reason per agent;
  the key is never printed.
- `profile` re-registers the connected agent with its starter prompts. uAgents' `/connect` sends
  the description and README but never starter prompts, and every reconnect resets them, so run
  `profile` after each `connect`. If the suggested handle is taken, the profile is pushed without it.
- `addresses --write` only records addresses from this machine's address book in mailbox mode, so
  laptop identities are never written by mistake.
