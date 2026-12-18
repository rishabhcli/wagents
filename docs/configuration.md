# Configuration

All settings come from the environment. Resolution order for each value:

1. command-line flag (`--data-mode`, `--inference-mode`, `--home`, `--record-fixtures`, `--fixture-overlay`)
2. process environment
3. env files, first match wins: each path in `SNOWBANK_ENV_FILE` (`os.pathsep`-separated), then `./.env`,
   then `~/.snowbank/secrets.env`; `./.env` and `~/.snowbank/secrets.env` may themselves set
   `SNOWBANK_ENV_FILE` to chain to an existing secret file (for example a Bedrock API key file)
4. `config/inference.toml` (Bedrock model and region recorded by discovery)
5. built-in default

`uv run snowbank config` prints the effective non-secret configuration and its fingerprint.
`uv run snowbank secrets` lists which optional keys are configured (names only, never values).

## Modes

| Variable | Values | Default | Meaning |
| --- | --- | --- | --- |
| `SNOWBANK_DATA_MODE` | `live`, `auto`, `cached`, `fixture` | `auto` | `auto` tries live, then the local snapshot cache, then committed fixtures; every value is labelled with how it was obtained |
| `SNOWBANK_INFERENCE_MODE` | `live`, `auto`, `cached`, `fixture`, `off` | `auto` | `auto` tries the inference cache, then Bedrock, then recorded model outputs |
| `SNOWBANK_RECORD_FIXTURES` | `0`/`1` | `0` | write live source payloads and model outputs into the product's `fixtures/` |
| `SNOWBANK_FIXTURE_OVERLAYS` | paths | — | scenario fixture directories that shadow base fixtures (e.g. a stale feed) |

Offline, deterministic runs: `--data-mode fixture --inference-mode fixture`.
Fully live runs: `--data-mode live --inference-mode live` (failures become `unavailable`, never silent fallbacks).

## Runtime files

| Variable | Default | Contents |
| --- | --- | --- |
| `SNOWBANK_HOME` | `./.snowbank` | `cache/` (source snapshots, inference cache), `logs/` (`snowbank.jsonl`, `inference.jsonl`), `audit/<product>/` (one record per run), `agents/` (seeds, local address book), product state such as PositionForge ledgers |
| `SNOWBANK_LOG_LEVEL` | `INFO` | file log level (console shows warnings and errors only) |
| `SNOWBANK_LOG_CONTENT` | `redacted` | prompt/completion content in `inference.jsonl`: `metadata` (hashes and sizes), `redacted` (redacted previews), `full` (redacted full text) |

## Inference (Amazon Bedrock)

| Variable | Default | Notes |
| --- | --- | --- |
| `SNOWBANK_BEDROCK_MODEL_ID` | from `config/inference.toml` | currently `us.anthropic.claude-opus-4-6-v1` |
| `SNOWBANK_BEDROCK_FALLBACK_MODEL_IDS` | from `config/inference.toml` | used only when the primary model is not found or access is denied |
| `SNOWBANK_AWS_REGION` | `AWS_REGION`, `AWS_DEFAULT_REGION`, then toml | `us-east-2` |
| `SNOWBANK_AWS_PROFILE` | `AWS_PROFILE` | named profile; `login`/SSO profiles need `botocore[crt]` (installed) |
| `SNOWBANK_BEDROCK_AUTH` | `auto` | `profile`, `bearer` (`AWS_BEARER_TOKEN_BEDROCK`), `default_chain`; `auto` tries the profile, then the Bedrock API key, then the default chain, and falls through to the next method when credentials fail at request time (e.g. an expired `aws login` session) |
| `SNOWBANK_INFERENCE_TIMEOUT_S` | `180` | per request |
| `SNOWBANK_INFERENCE_MAX_RETRIES` | `4` | retries for throttling, timeouts, 5xx; honours `Retry-After` |

## Sources

| Variable | Used by | Without it |
| --- | --- | --- |
| `SNOWBANK_HTTP_TIMEOUT_S` (12) / `SNOWBANK_HTTP_MAX_RETRIES` (2) | all adapters | — |
| `FRED_API_KEY` | ThesisLab | keyless `fredgraph.csv` |
| `EIA_API_KEY` | ThesisLab | cached/fixture/unavailable |
| `BEA_API_KEY` | ThesisLab | cached/fixture/unavailable |
| `BLS_API_KEY` | ThesisLab | keyless v2 (25 queries/day) |
| `NOAA_CDO_TOKEN` | ThesisLab | `api.weather.gov` only |
| `SEMANTIC_SCHOLAR_API_KEY` | ThesisLab | keyless with backoff |
| `AGENTVERSE_API_KEY` | MarketGrid | cached/fixture/unavailable |
| `GLASSER_API_KEY`, `SNOWBANK_GLASSER_ALLOW_RUNS` (0), `SNOWBANK_GLASSER_MAX_CHARGE_USD` (0.05) | MarketGrid, ThesisLab | free catalog/search endpoints only; paid runs never happen unless explicitly allowed |
| `ETH_RPC_URL` | MarketGrid | `https://ethereum-rpc.publicnode.com` |
| `EX1024_TESTNET_API_KEY`, `EX1024_TESTNET_API_SECRET` | PositionForge `testnet` mode | `testnet` mode refuses; `paper` mode works |

## Agents

| Variable | Default |
| --- | --- |
| `MARKETGRID_AGENT_SEED`, `THESISLAB_AGENT_SEED`, `POSITIONFORGE_AGENT_SEED` | generated per agent in `$SNOWBANK_HOME/agents/<name>.seed` (0600) |

Ports: MarketGrid HTTP 8101 / agent 8001, ThesisLab 8102 / 8002, PositionForge 8103 / 8003, chat client 8009.
