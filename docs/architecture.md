# Snowbank architecture and engineering contract

Snowbank ships three independent products — **MarketGrid**, **ThesisLab** and **PositionForge** —
in one uv workspace. They share only `snowbank-core` (cross-cutting infrastructure). There is no
runtime chain between products: each fetches its own data, runs its own inference and returns its
own contract. A buyer installs exactly one product with `uv sync --package <product>`.

```
packages/
  snowbank-core/   schemas · config · source gateway · Bedrock inference · cache · audit · CLI/HTTP/uAgent transport
  marketgrid/      multi-source market terminal
  thesislab/       research and decision engine
  positionforge/   portfolio construction and paper execution
config/inference.toml   discovered Bedrock model (no credentials)
docs/                   product, configuration, secret-handling, inference and agent docs
scripts/                demos, fixture recording, local agent launcher
```

## Layers inside every product

1. **Request schema** (`schemas.py`): strict Pydantic models (`extra="forbid"`), versioned by
   `schema_version: Literal["<product>.v1"]`. Cross-field rules live in `Service.validate_semantics`
   and return `ValidationIssue(field, problem)` for each violation.
2. **Adapters** (`adapters/`): one module per source. Every fetch goes through
   `ctx.gateway.fetch(source, resource, live_fn)`, which labels the payload `live`, `cached`,
   `fixture` or `unavailable` and records a `SourceReport`. Adapters normalise raw payloads into the
   product's internal records and attach a `Provenance` to every observed value.
3. **Deterministic modules**: all arithmetic — prices, spreads, basis, funding, volatility, implied
   probability, Bayesian updates, simulations, payoffs, sizing, fees, P&L — is pure Python with unit
   tests. The model never computes or supplies a number that reaches a decision.
4. **Inference tasks** (`prompts.py`): language work only (request parsing, contract and settlement
   extraction, claim/equation extraction, evidence classification, narrative). Each task has a
   `prompt_version`, a strict output model and runs through `ctx.engine.run(task)`; prose runs through
   `run_grounded`, which withholds text containing numbers that match no computed fact.
5. **Response**: validated JSON plus a Markdown report (`render_markdown`).
6. **Transports**: identical CLI verbs, local HTTP API and local uAgent from `snowbank-core`.

## Response envelope (all products)

Every response model includes:

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | `"<product>.v1"` | contract version |
| `status` | `ResultStatus` | `complete`, `partial`, `insufficient_evidence`, `rejected`, `error` |
| `metadata` | `RunMetadata` | request id, timings, `as_of`, data/inference modes, model id, every inference call with its source, code version, config fingerprint, input hash, RNG seed |
| `sources` | `list[SourceReport]` | every source fetch: status, endpoint, retrieval time, latency, fallback reason |
| `notices` | `list[Notice]` | warnings and limitations, machine-readable codes |
| `narrative` | `Narrative` | model prose with `grounding = verified / withheld / not_applicable` |
| product body | — | see each product's doc |

Every number a buyer could act on is either an *observed value* (carries `Provenance`: source,
endpoint or document, retrieval time, source timestamp, raw field/value, data status) or a *derived
value* (carries the formula and the ids of its inputs).

## Data modes

`SNOWBANK_DATA_MODE` / `--data-mode`: `live`, `auto` (default: live → cached snapshot → fixture →
unavailable), `cached`, `fixture`. Fallbacks keep the original capture time and record the live error.
Fixture files carry `capture_method: live_recording | synthetic`; synthetic fixtures (constructed from
documented response shapes when live capture is impossible, e.g. a keyed API) say why, and every value
derived from them carries `synthetic: true`.

## Inference modes

`SNOWBANK_INFERENCE_MODE` / `--inference-mode`: `live`, `auto` (default: cache → Bedrock → recorded
fixture → unavailable), `cached`, `fixture`, `off`. Recorded fixtures are real model outputs captured
during live runs; they replay with the original model id and capture time and are labelled `fixture`.
When inference is unavailable the product still returns its deterministic results, sets
`status = partial`, adds an `inference_unavailable` notice and leaves narrative fields empty.

### Rule: inference inputs are mode-invariant

A recorded inference fixture replays only when the task input hashes identically. Inference inputs
must therefore contain only substantive content (values, source timestamps, rule text, passages,
`as_of`) and **never** data-status labels, fixture ids, cache ages, latencies, request ids or wall-clock
times. Attach status and provenance to model outputs deterministically, outside the prompt.

### Rule: model output is evidence-checked

- Extracted passages must be verbatim: verify with `quote_in_source`; unverifiable passages are dropped
  or marked `verified: false` and never presented as sourced fact.
- Model-proposed identifiers (symbols, contract ids) must resolve against adapter data; unresolved ones
  are reported as unresolved, not used.
- Prose numbers must match computed facts (`run_grounded`).

## Determinism and fixtures

- Example requests carry an explicit `as_of`. `scripts/record_fixtures.py <product>` stamps `as_of`
  with the recording time, runs each example live with `--record-fixtures`, and writes source and
  inference fixtures into the package. Fixture-mode replays of the same files are then byte-stable.
- Simulations use `rng_seed = request.rng_seed or int(input_sha256[:8], 16)` and report it.
- `examples/outputs/` holds outputs regenerated in fixture mode; end-to-end tests compare against them.

## Ports and local agents

| Product | HTTP API | uAgent |
| --- | --- | --- |
| MarketGrid | 8101 | 8001 |
| ThesisLab | 8102 | 8002 |
| PositionForge | 8103 | 8003 |
| chat client | — | 8009 |

Agents use a no-op registration policy, no mailbox, no telemetry and a local address book
(`.snowbank/agents/address_book.json`). Agent seeds are private keys: generated into
`.snowbank/agents/<name>.seed` (0600) or read from `<PRODUCT>_AGENT_SEED`; never printed or committed.
Agentverse/ASI:One publication is a separate, deliberate step that is not performed by this code.

## Tests

`pytest` markers: `unit` (formulas, edge cases), `contract` (schemas, adapters against recorded
payloads), `integration` (pipelines over fixtures), `e2e` (request → JSON + Markdown through the service
and CLI), `failure` (timeouts, stale/contradictory/missing data, malformed contracts, invalid
probabilities, low liquidity, drawdown breaches, unavailable inference), `live` (skipped unless
`SNOWBANK_LIVE_TESTS=1`). Only `snowbank_core.testing` contains mocks; product e2e tests use recorded
fixtures and real recorded model outputs.

## Safety guarantees

- PositionForge executes in `paper` mode (simulated fills against observed books) or `testnet` mode
  (1024EX testnet with an HMAC API key). No code path targets a mainnet order endpoint; tests assert it.
- No private keys, seed phrases or wallet signing. Riverbit `/exchange` needs EIP-712 wallet signatures,
  so Riverbit execution is simulated against its live testnet book.
- Secrets come only from the environment or git-ignored env files and pass through redaction before any
  log, audit record or error message is written.
