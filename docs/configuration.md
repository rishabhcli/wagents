# Configuration

All settings come from the environment. Resolution order for each value:

1. command-line flag (`--data-mode`, `--inference-mode`, `--home`, `--record-fixtures`, `--fixture-overlay`)
2. process environment
3. env files, first match wins: each path in `SNOWBANK_ENV_FILE` (`os.pathsep`-separated), then `./.env`,
   then `~/.snowbank/secrets.env`; `./.env` and `~/.snowbank/secrets.env` may themselves set
   `SNOWBANK_ENV_FILE` to chain to an existing secret file (for example a Bedrock API key file)
4. `config/inference.toml` (Bedrock model, region and lanes recorded by discovery)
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
| `SNOWBANK_HOME` | `./.snowbank` | `cache/` (source snapshots, inference cache), `logs/` (`snowbank.jsonl`, `inference.jsonl`), `audit/<product>/` (one record per run), `agents/` (seeds, local address book), `locks/` (the Bedrock lane limiter), product state such as PositionForge ledgers |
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
| `SNOWBANK_INFERENCE_MAX_RETRIES` | `4` | retries for throttling, timeouts, 5xx; honours `Retry-After`. With lanes, a throttle first moves to another lane and the backoff budget applies only when every lane is resting |
| `SNOWBANK_BEDROCK_LANES` | on | `off` ignores `[[bedrock.lanes]]` in `config/inference.toml` and uses the single region/model route |
| `SNOWBANK_BEDROCK_LANE_RPM` | `5` | requests per 60 s allowed per lane by the shared limiter (the account's per-region, per-profile Opus quota) |
| `SNOWBANK_BEDROCK_LANE_WAIT_S` | `120` | how long a call waits for a lane token when every lane is full before failing as `rate_limited` |
| `SNOWBANK_INFERENCE_CONFIG` | `config/inference.toml` | alternative inference config file; `snowbank models discover --write` and `models lanes --write` write to it |

Lanes (`[[bedrock.lanes]]`: `region`, `model_id`, optional `auth` = `profile`/`api_key`/`default`) are found
and recorded with `uv run snowbank models lanes --probe --write`; see [inference.md](inference.md#bedrock-lanes-rate-limits).
The limiter state lives in `$SNOWBANK_HOME/locks/bedrock_lanes.sqlite` and is shared by every process
using the same `SNOWBANK_HOME`.

## Sources

| Variable | Used by | Without it |
| --- | --- | --- |
| `SNOWBANK_HTTP_TIMEOUT_S` (12) / `SNOWBANK_HTTP_MAX_RETRIES` (2) | all adapters | — |
| `FRED_API_KEY` | ThesisLab | keyless `fredgraph.csv` |
| `EIA_API_KEY` | ThesisLab | cached/fixture/unavailable |
| `BEA_API_KEY` | ThesisLab | cached/fixture/unavailable |
| `BLS_API_KEY` | ThesisLab | keyless v2 (25 queries/day) |
| `NOAA_CDO_TOKEN` | ThesisLab | `api.weather.gov` only |
| `OPENALEX_API_KEY` | ThesisLab | keyless (shared daily budget per IP); a free key raises the budget |
| `SEMANTIC_SCHOLAR_API_KEY` | ThesisLab | keyless with backoff; asked only when OpenAlex fails |
| `AGENTVERSE_API_KEY` | MarketGrid | cached/fixture/unavailable |
| `GLASSER_API_KEY`, `SNOWBANK_GLASSER_ALLOW_RUNS` (0), `SNOWBANK_GLASSER_MAX_CHARGE_USD` (0.05), `SNOWBANK_GLASSER_BUDGET_USD` (0.25) | MarketGrid, ThesisLab | Free discovery by default. Metered calls require explicit opt-in. [Limits and reservations](sponsor-integrations.md#cost-and-evidence) apply separately to each product in each local home. |
| `ETH_RPC_URL` | MarketGrid | `https://ethereum-rpc.publicnode.com` |
| `EX1024_TESTNET_API_KEY`, `EX1024_TESTNET_API_SECRET` | PositionForge `testnet` mode | `testnet` mode refuses; `paper` mode works |

## Agents

| Variable | Default |
| --- | --- |
| `MARKETGRID_AGENT_SEED`, `THESISLAB_AGENT_SEED`, `POSITIONFORGE_AGENT_SEED` | generated per agent in `$SNOWBANK_HOME/agents/<name>.seed` (0600) |

Ports: MarketGrid HTTP 8101 / agent 8001, ThesisLab 8102 / 8002, PositionForge 8103 / 8003, chat client 8009.
