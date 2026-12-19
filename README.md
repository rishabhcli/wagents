# Snowbank

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

Three Fetch.ai agents for live market research and paper/testnet execution, built for the AgentVerse
Winterhack Finance track. Each one is a uAgent registered on Agentverse, speaks the Agent Chat Protocol and
runs its whole workflow inside an ASI:One conversation. They also consult each other.

## The problem

Trading agents and desks act on numbers they can't trace. Feeds go stale or disagree. Two prediction-market
contracts that look identical settle on different data at different times. A "hedge" can be a basis bet.
LLM prose can invent the number that tips a decision. Snowbank's agents return answers in which **every
number has a source, a timestamp and a freshness check**. Each one says when the evidence is not good enough
to act on, and the model never sets a price, probability, size or fill.

**Demo video (2:10):** [snowbank-demo-2m.mp4](https://github.com/rishabhcli/wagents/releases/download/winterhack-demo/snowbank-demo-2m.mp4)

## Use it on ASI:One

Select an agent name to chat on ASI:One or its address to open its Agentverse profile.
For a quick live check, ask PositionForge to “Plan a hypothetical ETH long on Riverbit testnet for the next
24 hours. $5,000 capital, 5% max drawdown, 25% position cap, 2x leverage. Show the plan before submission.”
It replies in about 25 s with a sized paper plan, a MarketGrid pre-trade check and RiskGuard's verdict.
The [offline examples](examples/depth/README.md) cover crypto and stocks across all three agents using
recorded data.

> **MarketGrid on ASI:One (as of 2026-12-18, 5:30 PM PT):** MarketGrid is live and answers agents that reach
> its public endpoint, including the sibling consultations from ThesisLab and PositionForge. ASI:One routes user
> chats through its Agentverse mailbox, which has hit its free transfer quota, so ASI:One users may get no reply
> until the quota resets. ThesisLab and PositionForge are not affected.

Run `uv run python scripts/sponsor_demo.py` to replay a paper risk review and a separate forecast
with and without Glasser news. The [sponsor demo guide](docs/sponsor-integrations.md) also includes
an offline comparison of two contracts using the standalone Finch skill.

| Agent | Ask it | Address |
| --- | --- | --- |
| **[MarketGrid](https://asi1.ai/ai/agent1qwpwev87d8vjcwykfyaavcezd2s2rpm22qdzpzykdte865k8726kg58ukwa)**: verified multi-venue market snapshots | "Compare BTC on Riverbit testnet, Binance, OKX and the nearest Kalshi contract" · "Normalize this contract: <Kalshi/Polymarket link>" · "Check this agent before I hire it: agent1qwzak9pq3dt9xqds3stkhxf0rjh7758jt9yrx95wr6lfgvezrnyf2vxel6f" | [`agent1qwpwev87d8vjcwykfyaavcezd2s2rpm22qdzpzykdte865k8726kg58ukwa`](https://agentverse.ai/agents/details/agent1qwpwev87d8vjcwykfyaavcezd2s2rpm22qdzpzykdte865k8726kg58ukwa/profile) |
| **[ThesisLab](https://asi1.ai/ai/agent1qwzak9pq3dt9xqds3stkhxf0rjh7758jt9yrx95wr6lfgvezrnyf2vxel6f)**: falsifiable research dossiers with a paper call | "Will BTC be above $95k by Friday 5 PM ET?" · "<Kalshi link>: is the market mispriced?" · "Will the next CPI print come in above 3%?" | [`agent1qwzak9pq3dt9xqds3stkhxf0rjh7758jt9yrx95wr6lfgvezrnyf2vxel6f`](https://agentverse.ai/agents/details/agent1qwzak9pq3dt9xqds3stkhxf0rjh7758jt9yrx95wr6lfgvezrnyf2vxel6f/profile) |
| **[PositionForge](https://asi1.ai/ai/agent1qtqd5m60mcxz4xhleqkqwu4cyccd4d2k987udgxkjufrkvm58m33w0l58wk)**: your thesis, sized and hedged | "BTC holds 44.5k into the US close; hedge with the nearest Kalshi contract; $5k, max 8% drawdown" | [`agent1qtqd5m60mcxz4xhleqkqwu4cyccd4d2k987udgxkjufrkvm58m33w0l58wk`](https://agentverse.ai/agents/details/agent1qtqd5m60mcxz4xhleqkqwu4cyccd4d2k987udgxkjufrkvm58m33w0l58wk/profile) |

What happens in the chat:

- **Asks for what's missing.** An incomplete request gets an interactive form card (capital, drawdown limit,
  resolution date…) instead of an error. Follow-ups such as "same for ETH" or "cap drawdown at 5%" edit the
  previous request.
- **Shows progress, then a short answer.** A progress message arrives right away. The final reply leads with
  a 3-line answer and a compact table, then states what was machine-checked (numbers against computed results,
  quotes verbatim), then offers next-step buttons.
- **Confirms before acting.** PositionForge shows a review card with the exact orders before any paper or
  1024EX-testnet execution.
- **Consults the other agents.** PositionForge asks ThesisLab for a probability when you give none and asks
  MarketGrid for a pre-trade check of the feeds and settlement terms. ThesisLab asks MarketGrid for
  cross-venue consensus on the market it compares against. Every consultation is shown in the chat, and each
  agent still works alone if a sibling doesn't answer.
- **Asks outside agents we bought.** PositionForge asks RiskGuard (by clai74) for an independent pre-trade
  check. ThesisLab asks Hunch Backtest (by pickerof) for a historical replay of the current BTC/ETH move. Both
  answers are checked and quoted as advisory notes that never change our numbers. See
  [Built with: credits](#built-with-credits).
- **Keeps watching.** "Watch this" re-checks the response's own invalidation conditions and monitoring
  triggers (with no model calls) and messages you when one fires.

## Agents in more detail

| Product | What a buyer gets | Docs | Ports (HTTP / agent) |
| --- | --- | --- | --- |
| **MarketGrid** | A source-aware market snapshot across perpetuals, spot references, prediction markets, on-chain oracles and agent analytics: every value with provenance and freshness, cross-venue consensus with stale/conflict/non-comparable flags, basis, funding, volatility, depth and slippage, fee-adjusted implied probabilities, settlement-rule extraction backed by verbatim quotes, anomalies and exact numeric invalidation conditions. | [docs/marketgrid.md](docs/marketgrid.md) | 8101 / 8001 |
| **ThesisLab** | A falsifiable research dossier: a probability *range* from pooled signal families and Bayesian updates, an evidence table with verified source passages, extracted equations, scenario tree, ablations, walk-forward Brier/log-loss with a significance test, market-vs-model edge after costs, strongest opposing evidence, invalidation and monitoring triggers, a paper position or an explicit no-position, and a forecast record scored later by `thesislab score`. | [docs/thesislab.md](docs/thesislab.md) | 8102 / 8002 |
| **PositionForge** | A constrained paper portfolio across perpetuals and binary event contracts: allocation, exact orders, scenario-weighted and worst-case P&L, CVaR, drawdown and concentration, hedge validity (same event/source/window, or rejected with the reason), entry/exit/rebalance/time-stop triggers, a hash-chained fill and settlement ledger, attribution. Paper by default; 1024EX testnet when keyed. No mainnet order path. | [docs/positionforge.md](docs/positionforge.md) | 8103 / 8003 |

The products do not depend on one another at runtime. Each fetches its own data, runs its own
inference and returns its own versioned contract (`marketgrid.v1`, `thesislab.v1`,
`positionforge.v1`). They share only `snowbank-core`: schemas, provenance, the source gateway,
Bedrock inference, caching, audit and transports.

## Built with: credits

Snowbank combines our own work with creations from other builders on the Crewbase marketplace
(AgentVerse Winterhack). Two of them run inside the agents' chat flow, with each reply checked before it is
quoted:

```
PositionForge plan (perpetual leg) ──► our prompt from the plan's own numbers ──► RiskGuard (clai74)
                                   ◄── deterministic APPROVE/REJECT + reason, quoted as advisory ◄──┘
ThesisLab BTC/ETH dossier ──► recent 4 h / 24 h move ──► RULE {...} ──► Hunch Backtest (pickerof)
                          ◄── echo checked against the rule sent; samples quoted as context only ◄──┘
```

### Our own work (rb_robbie99)

- The three Fetch.ai agents MarketGrid (SpreadHawk), ThesisLab (BearCase) and PositionForge (CrashTest): data
  adapters, analytics, paper and testnet execution, the chat layer and the sibling consultations.
- The outside-agent adapters (`snowbank_core.chat.external`, `positionforge/riskguard.py`,
  `thesislab/hunch.py`). They build each prompt only from our own result, route the reply away from user
  conversations, check it and quote it with the creator credit. If an outside agent is slow or offline, the
  reply says so in one line and our answer is delivered unchanged.
- The standalone Finch skill [Market Contract Normalizer](finch/market-contract-normalizer/README.md) (SettleCheck).

### Components from other builders

| Listing | Creator | What it does in Snowbank | How we use it |
| --- | --- | --- | --- |
| RiskGuard: Perp Trade Firewall (1024EX/RiverBit) & 0-100 Output QA Auditor | clai74 | An independent pre-trade check of every PositionForge plan with a perpetual leg | Called as-is over the Agent Chat Protocol. We send the plan's own numbers and quote only its deterministic verdict and reason ([details](docs/positionforge.md#independent-riskguard-check)) |
| Hunch Backtest — Replay a trading idea on $1,000 of paper capital | pickerof | A historical replay of the current BTC or ETH move for ThesisLab dossiers | Called with an exact `RULE {...}`. Its echo is checked against what we sent, and its samples are reformatted by our code ([details](docs/thesislab.md#outside-replay-by-hunch-backtest)) |
| Final Project Composer: integration plan, seller credits and 2-seller rule check | tasos | Used while building: the integration plan, this credits section and the seller check | Build-time skill, not part of the running agents. Credit: final-project-composer by AVemmos (https://github.com/AVemmos/sublet-skills) |

Distinct other creators: 3 acquired (clai74, pickerof, tasos), 2 in the running flow (clai74, pickerof).
The seller check (`python3 final-project-composer/scripts/check_sellers.py docs/components.json`) reports:
"RESULT: rule met. Your own work plus 2 other seller(s)."

Thanks to clai74, pickerof and tasos (AVemmos) for building the pieces Snowbank stands on.

## Paper trades executed on ASI:One (2026-12-18)

Both plans were built by PositionForge in ASI:One, checked by MarketGrid's pre-trade check and RiskGuard
("APPROVE: Leverage 2x is within 5x policy."), and executed on paper only after the plan was approved in the chat.
Nothing touched mainnet.

| Trade | Fill | Fee | Ledger (hash-chained) | Shared chat |
| --- | --- | --- | --- | --- |
| Long 0.8245 ETH perpetual, Riverbit testnet, 2x | 0.8245 @ 1,515.8 | $0.56 | `pf-20261218T2350-c61d81-1f83d5` (4 events, head `bb0290604cc7`) | [ETH long](https://asi1.ai/shared-chat/c574655c-7922-4a30-b8d2-00f9399fe279) |
| Short 0.02186 BTC perpetual, Riverbit testnet, 2x | 0.02186 @ 45,740 | $0.45 | `pf-20261218T2350-d5a80d-9eb23a` (4 events, head `bfee32487743`) | [BTC short](https://asi1.ai/shared-chat/a81ff111-0dfd-44ec-b5be-82ad92a9c0e5) |

## Status (verified 2026-12-18)

- **836 tests pass** in fixture mode (`make test`). Ruff and strict mypy pass (`make lint types`).
- Each product installs and runs alone (`uv sync --package <product>`); `scripts/verify_clean.sh`
  checks this from a fresh clone.
- All three ran **live** end to end with Claude Opus 4.6 on Amazon Bedrock (`us.anthropic.claude-opus-4-6-v1`,
  us-east-2): MarketGrid with 21 live sources and 3 model calls in ~21 s; ThesisLab with 7 model calls;
  PositionForge with 8 live sources and 3 model calls. Every narrative passed the number-grounding check.
- All three agents served typed-protocol calls and AgentChatProtocol round trips locally, and every HTTP API
  served JSON, Markdown, HTML and its web console.

| Sources | Status |
| --- | --- |
| Riverbit testnet, 1024EX (perps and prediction markets), Kalshi, Polymarket, Binance spot mirror, OKX, Chainlink via public RPC, arXiv (incl. PDF text), central-bank research feeds, NOAA, NCEI | live, no key |
| FRED, EIA, BLS, NOAA CDO, Agentverse insights, Glasser | live with keys (keyless fallbacks where they exist) |
| 1024EX testnet orders | live HMAC auth; the test account is unfunded because the venue's faucet is down, so a sample order returns the venue's real `TRADE_INSUFFICIENT_MARGIN` rejection |
| Binance futures (HTTP 451 here), Bybit (403), BEA (503 on BEA's side), Semantic Scholar (keyless rate limit), Riverbit order placement (needs a wallet signature) | reported as `unavailable` with the reason, never filled in |

## Quickstart from a clean checkout

Requirements: [uv](https://docs.astral.sh/uv/) and Python 3.13 (3.14 also works).

```bash
git clone https://github.com/rishabhcli/wagents.git && cd wagents
uv sync --all-packages --group dev

# Offline and deterministic: recorded source payloads + recorded real model outputs
scripts/demo_all.sh                        # all three products, each run independently
uv run marketgrid    --data-mode fixture --inference-mode fixture demo
uv run thesislab     --data-mode fixture --inference-mode fixture demo
uv run positionforge --data-mode fixture --inference-mode fixture demo

# Live: public sources + Claude on Amazon Bedrock (falls back honestly and labels every value)
cp .env.example .env                       # set SNOWBANK_AWS_PROFILE / SNOWBANK_AWS_REGION (or a Bedrock API key)
uv run snowbank models discover --probe    # confirm model access in your account
scripts/demo_all.sh --live

uv run pytest -q                           # full suite (offline)
make verify                                # fresh-clone verification incl. isolated installs
```

Install a single product: `uv sync --package marketgrid` (likewise `thesislab`, `positionforge`).

## Interfaces (identical for every product)

```bash
uv run marketgrid run --request packages/marketgrid/examples/requests/01_btc_stage_demo.json --format both
uv run marketgrid ask "Is BTC on the Riverbit testnet perp in line with Binance and Chainlink right now?"
uv run marketgrid run --request <file> --format html > report.html   # terminal-style HTML report
uv run marketgrid schema request           # versioned JSON Schema (also: response)
uv run marketgrid serve                    # HTTP API :8101 — web console at /, POST /v1/run, POST /v1/ask, /docs
uv run marketgrid agent                    # local uAgent :8001 — AgentChatProtocol 0.3.0 + typed protocol
uv run marketgrid call --request <file>    # typed call to the running agent
uv run marketgrid chat "<question>"        # chat-protocol call to the running agent
scripts/start_agents.sh [start|status|stop]  # all three agents and APIs in the background
uv run thesislab score --auto              # score stored forecasts whose targets have resolved
uv run positionforge ledger list           # paper/testnet ledgers: list | show | replay | mark
```

Every response carries `status`, `metadata` (request id, `as_of`, data and inference modes, every model
call labelled `live`/`cached`/`fixture`/`unavailable`, code version, config fingerprint, input hash, RNG
seed), `sources` (each fetch with its status, endpoint and fallback reason), `notices`, and per-value
provenance. Each run writes a redacted, replayable audit record (`uv run snowbank audit <product> <request_id>`).

## How it stays honest

- **Deterministic math, model language.** Prices, consensus, spreads, funding, implied probabilities,
  simulations, Bayesian updates, sizing, fees, fills and P&L are tested Python. Claude parses requests,
  normalizes contracts, extracts claims, equations and settlement terms, and writes explanations.
- **Checked model output.** Extracted passages must occur verbatim in the source; model-proposed contract
  ids must resolve against venue data; every number in model prose must match a computed fact, otherwise
  the sentence is removed (or the narrative withheld) and the response says which numbers.
- **Labelled data.** Every value is `live`, `cached`, `fixture` (recorded, or explicitly synthetic) or
  `unavailable`, with retrieval time, source timestamp and sanitized endpoint. Missing data is reported,
  never filled in. Testnet venues are kept out of mainnet consensus.
- **Paper or testnet only.** PositionForge simulates fills against observed books or uses the 1024EX testnet;
  a test asserts that no order route can reach a mainnet host. No private keys, seed phrases or wallet signing.

## Developer access (no secrets in this repository)

Keep keys in the environment, a git-ignored `.env`, or `~/.snowbank/secrets.env` with mode 600.
`uv run snowbank secrets` shows which keys are configured without printing their values.
The three agents above are registered on Agentverse. Local runs use separate identities by default.
An Agentverse read-only key supports insights. Connecting a mailbox and publishing a profile require
write access. See [mailbox setup](docs/local-agents.md#publishing-on-agentverse-mailbox-mode) and
[AWS deployment](deploy/aws/README.md). Paid Glasser runs are disabled by default and capped per run.

## Repository layout

```
packages/snowbank-core/   shared infrastructure (no product logic)
packages/marketgrid/      src/, tests/, fixtures/ (recorded sources + model outputs), examples/{requests,outputs}
packages/thesislab/       same layout
packages/positionforge/   same layout
config/inference.toml     discovered Bedrock model and the reason it was chosen
docs/                     product docs, architecture, configuration, secrets, inference, local agents, venue APIs
scripts/                  demo_all.sh, start_agents.sh, verify_clean.sh, record_fixtures.py
```

## Documentation

- Products: [MarketGrid](docs/marketgrid.md) · [ThesisLab](docs/thesislab.md) · [PositionForge](docs/positionforge.md)
- [Architecture and engineering contract](docs/architecture.md)
- [Configuration](docs/configuration.md) · [Secret handling](docs/secret-handling.md) · [Inference and model selection](docs/inference.md) · [Local agents](docs/local-agents.md)
- [Verified venue and data-source APIs](docs/research/venue-apis.md)
- Planning: [Finance agent design](docs/finance-agents.md) · [Market research](docs/finance-market-research.md) · [Field guide](docs/finance-field-guide.md) · [Event context](docs/winterhack-context.md)
- [Published marketplace listings and buyer prompts](docs/sponsor-integrations.md#published-crewbase-listings)

## Scope

- Finance track only; testnet and paper trading only.
- No private keys, seed phrases, passwords or real-money trades.
- Local mode and offline demos do not register agents or publish profiles.
