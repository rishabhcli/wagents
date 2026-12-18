# Snowbank

Three independent finance agents for live market research and paper/testnet execution, built for the
AgentVerse Winterhack Finance track.

| Product | What a buyer gets | Run it |
| --- | --- | --- |
| **MarketGrid** | A source-aware market snapshot across perpetuals, spot references, prediction markets and on-chain oracles: normalized values with provenance, staleness and conflict flags, basis/funding/volatility/liquidity/implied-probability metrics, settlement-rule comparison and exact invalidation conditions. | `uv run marketgrid demo` |
| **ThesisLab** | A falsifiable research dossier: probability range, evidence table with verified source passages, equations, scenario tree, ablations, walk-forward scores, strongest opposing evidence, monitoring triggers, a paper position or explicit no-position, and a forecast record that can be scored later. | `uv run thesislab demo` |
| **PositionForge** | A constrained paper portfolio across perpetuals and binary event contracts: allocation, exact paper orders, expected and worst-case P&L, CVaR, hedge validity, triggers, fill and settlement ledgers and attribution. Paper or testnet only. | `uv run positionforge demo` |

The products do not depend on one another at runtime. Each fetches its own data, runs its own
inference and returns its own versioned contract. They share only `snowbank-core` (schemas,
provenance, inference, caching, audit and transport).

## Quickstart from a clean checkout

Requirements: [uv](https://docs.astral.sh/uv/) and Python 3.13 (3.14 also works).

```bash
git clone https://github.com/rishabhcli/wagents.git && cd wagents
uv sync --all-packages --group dev

# Offline and deterministic: recorded source payloads + recorded real model outputs
uv run marketgrid    --data-mode fixture --inference-mode fixture demo
uv run thesislab     --data-mode fixture --inference-mode fixture demo
uv run positionforge --data-mode fixture --inference-mode fixture demo
scripts/demo_all.sh                       # all three, still as independent products

# Live: public sources + Claude on Amazon Bedrock (falls back honestly and labels every value)
cp .env.example .env                      # set SNOWBANK_AWS_PROFILE / SNOWBANK_AWS_REGION
uv run snowbank models discover --probe   # confirm model access
scripts/demo_all.sh --live

uv run pytest -q                          # full test suite
```

Install a single product only: `uv sync --package marketgrid` (likewise `thesislab`, `positionforge`).

## Using a product

Every product exposes the same interfaces:

```bash
uv run marketgrid run --request packages/marketgrid/examples/requests/<example>.json --format both
uv run marketgrid ask "Is BTC on Riverbit testnet in line with Binance and the nearest Kalshi contract?"
uv run marketgrid schema request          # versioned JSON Schema (also: response)
uv run marketgrid serve                   # HTTP API on :8101 — POST /v1/run, POST /v1/ask, GET /health
uv run marketgrid agent                   # local uAgent on :8001 — AgentChatProtocol + typed protocol
uv run marketgrid call --request <file>   # typed call to the running agent
uv run marketgrid chat "<question>"       # chat-protocol call to the running agent
scripts/start_agents.sh                   # all three agents and APIs in the background
```

Every response carries `status`, `metadata` (request id, `as_of`, data and inference modes, every model
call labelled `live`/`cached`/`fixture`/`unavailable`, code version, input hash), `sources` (each fetch with
its status and endpoint), `notices`, and per-value provenance. Every run is written to a replayable,
redacted audit record (`uv run snowbank audit <product> <request_id>`).

## How it stays honest

- **Deterministic math, model language.** Prices, spreads, funding, probabilities, simulations, sizing,
  fees, fills and P&L are tested Python. Claude (Opus 4.6 on Bedrock, discovered and recorded in
  `config/inference.toml`) parses requests, normalizes contracts, extracts claims and equations and
  writes explanations, and every extracted passage and every number in its prose is checked against
  sources and computed facts before release.
- **Labelled data.** Every value is `live`, `cached`, `fixture` (recorded or explicitly synthetic) or
  `unavailable`, with retrieval time, source timestamp and endpoint. Missing data is reported, never
  filled in.
- **Paper or testnet only.** PositionForge has no mainnet order path. No private keys, seed phrases or
  wallet signing anywhere.

## Documentation

- Products: [MarketGrid](docs/marketgrid.md) · [ThesisLab](docs/thesislab.md) · [PositionForge](docs/positionforge.md)
- [Architecture and engineering contract](docs/architecture.md)
- [Configuration](docs/configuration.md) · [Secret handling](docs/secret-handling.md) · [Inference](docs/inference.md) · [Local agents](docs/local-agents.md)
- [Verified venue and data-source APIs](docs/research/venue-apis.md)
- Planning: [Finance agent design](docs/finance-agents.md) · [Market research](docs/finance-market-research.md) · [Field guide](docs/finance-field-guide.md) · [Event context](docs/winterhack-context.md)

## Scope

- Finance track only; testnet and paper trading only.
- No private keys, seed phrases, passwords or real-money trades.
- Nothing is registered, listed or submitted by this repository (Agentverse, ASI:One, Crewbase, Finch).
