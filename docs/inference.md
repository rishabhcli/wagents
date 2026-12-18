# Inference

Snowbank uses Claude on Amazon Bedrock for language work only: request parsing, symbol and contract
normalization, paper and document extraction, claim and equation extraction, evidence synthesis,
scenario explanation, constraint interpretation and final narratives. Every financial or research
calculation is deterministic Python. The model never supplies prices, probabilities, fills,
settlement terms, source passages or performance numbers that reach a decision.

## Model selection (recorded 2026-12-18)

Discovery (`uv run snowbank models discover --probe --write`) lists the Anthropic models and system
inference profiles visible to the configured AWS account and region, probes the top candidates with a
16-token request, and writes `config/inference.toml`.

| Item | Value |
| --- | --- |
| Account/region | AWS profile from `SNOWBANK_AWS_PROFILE`, region `us-east-2` |
| Selected model | `us.anthropic.claude-opus-4-6-v1` (Claude Opus 4.6 via the US cross-region inference profile) |
| Why | The operator's stated preference is Claude Opus 4.6. It is listed `ACTIVE` in this account and answered a live probe, so it was selected even though newer Claude models are also listed. |
| Probed but not available to this account | Claude Fable 5.2, 5.1 and 5 (`403 not available for this account`) |
| Listed, available as fallbacks | Claude Opus 5.5 (`us.anthropic.claude-opus-5-5`), Claude Opus 5 (`us.anthropic.claude-opus-5`) |
| Endpoint | `bedrock-runtime` InvokeModel through the official Anthropic SDK (`AnthropicBedrock`) |
| SDK pin | `anthropic[bedrock]>=1.17,<2`: SDK 2.x sends API version 2026-10-21, which Bedrock accepts only for Claude 4.7+ |

Credentials: in `auto` mode the provider tries the AWS profile, then a Bedrock API key
(`AWS_BEARER_TOKEN_BEDROCK`, from the environment or an env file), then the default AWS chain, and moves
to the next method when a request fails with a credential error. On 2026-12-18 the `aws login` session of
the build profile expired overnight; runs continued on the Bedrock API key without code changes.

If Opus 4.6 becomes unavailable, rerun discovery: it selects the strongest available Claude model and
records the exact ID and reason. Fallback models are tried only for "model not found" or "access
denied" errors, never to dodge throttling.

## Request path

`InferenceTask` = name + `prompt_version` + system prompt + instructions + structured JSON input +
Pydantic output model. The engine:

1. Converts the output model to a JSON Schema with `anthropic.transform_schema` and requests structured
   output (`output_config.format = json_schema`).
2. Validates the reply with Pydantic (constraints the API cannot enforce, such as ranges, are checked
   here). On failure it sends one repair turn with the exact validation errors; if that also fails the
   result is `unavailable` with the reason. Nothing is invented to fill the gap.
3. Retries throttling (429), timeouts, connection errors and 5xx with exponential backoff and jitter,
   honouring `Retry-After`. With lanes configured (next section), a throttle first moves the call to
   another lane; backoff starts only when every lane is resting. Refusals, truncation, auth and bad-request errors are reported, not retried
   blindly (truncation retries once with a larger `max_tokens`).
4. Caches the validated output under `sha256(model, task, prompt_version, input hash, source snapshot)`.
5. Logs every live call to `$SNOWBANK_HOME/logs/inference.jsonl`: model, task, prompt version, input
   hash, token usage, latency, stop reason, attempts, the lane (`{"region", "model_id", "auth"}`) and
   redacted content per `SNOWBANK_LOG_CONTENT`. Live call records in `metadata.inference.calls` carry
   the same `lane` (omitted for cached, fixture and unavailable records).

## Bedrock lanes (rate limits)

**Why.** This account allows **5 Claude Opus 4.6 requests per minute per region and inference
profile** (Service Quotas in us-east-2 lists 5/min for "Cross-region model inference" (`us.`) and 5/min,
separately, for "Global cross-region model inference" (`global.`); only AWS Support can raise them).
Three agents on one box share that budget. A *lane* is one `(region, invoke id)` route to the **same
model**, and each lane has its own quota, so rotating lanes multiplies throughput. Rotating lanes is
not model switching: the fallback-model rule above (model-not-found or access-denied only, never to
dodge throttling) is unchanged, and the cache key ignores the lane because every lane gives the same
answer.

**Configuration.** `config/inference.toml` holds `[[bedrock.lanes]]` tables (`region`, `model_id` = the
invoke id: a `us.`/`eu.`/`apac.`/`au.`/`global.` profile or a regional id, optional `auth`). Lanes are used
only for the model they were recorded for; a different model (an override or an access-error fallback)
runs on the single `aws_region`/`model_id` route. With no lanes the provider behaves exactly as before
(single route, no limiter). `SNOWBANK_BEDROCK_LANES=off` turns lanes off without editing the file.

| `auth` | Credentials used on that lane |
| --- | --- |
| omitted | the `SNOWBANK_BEDROCK_AUTH` chain (profile, then the Bedrock API key, then the default chain) |
| `profile` | signed AWS credentials only: the AWS profile, or the default chain (an EC2 instance role) where no profile is configured. Recorded where the API key was refused |
| `api_key` | the Bedrock API key only |
| `default` | the default AWS credential chain only |

**Limiter.** `$SNOWBANK_HOME/locks/bedrock_lanes.sqlite` (SQLite, WAL, short `BEGIN IMMEDIATE`
transactions) is shared by every process on the machine. Each lane has a token bucket of
`SNOWBANK_BEDROCK_LANE_RPM` (default 5) tokens; a token comes back 60 s after it was spent, so no lane
ever sees more than 5 requests in any 60 s window. Each call:

1. takes a token from the lane with the most remaining capacity (least recently used on ties, so equal
   lanes rotate round-robin across processes). When every lane is full it waits for the first token
   to return, up to `SNOWBANK_BEDROCK_LANE_WAIT_S` (120 s), then fails as `rate_limited`;
2. on a 429/ThrottlingException rests that lane for 60 s and moves straight to the next free lane,
   with no sleep;
3. backs off (exponential, jittered, `Retry-After` honoured, at most `SNOWBANK_INFERENCE_MAX_RETRIES`
   times) only when every lane is resting, then tries the lane whose rest ends first;
4. on a credential or access error tries the lane's next credential method on its next use; when every
   method fails (or the model is not found there) the lane rests 300 s and the call carries on
   elsewhere. If every lane is resting after errors (not throttles), the call fails at once with that
   error instead of backing off.

One `AnthropicBedrock` client per (region, credential method) is built on first use and shared by
every provider in the process.

**Finding lanes.** `uv run snowbank models lanes` lists, for the configured base model, the inference
profiles (and on-demand regional id, where offered) that `ListInferenceProfiles`/`ListFoundationModels`
show in each default-enabled region (17; pass `--regions r1,r2,...` for opt-in regions). It sends no
model requests. `--probe` sends one 16-token request per lane, sequentially, each counted in the shared
limiter; the Bedrock API key is tried first and, where it is refused at authentication (no model call,
no quota), the AWS profile (or default chain) is tried next and the lane is recorded with
`auth = "profile"`. `--write` (requires `--probe`) records the lanes that answered in a managed block at
the end of `config/inference.toml`, replacing any earlier block and keeping the rest of the file and its
comments; lanes that did not answer are listed as comments. `snowbank models discover --write` keeps the
recorded block.

**Recorded 2026-12-18** (profile `ctrl-shift`, `us-east-2` home region): 29 candidate lanes listed in 17
regions; **28 answered**, so the limiter allows 28 x 5 = **140 requests/min** across the pool.

| Region | Lanes | Auth |
| --- | --- | --- |
| us-east-2 | `us.`, `global.` | either (the API key works here) |
| us-east-1, us-west-1, us-west-2, ca-central-1 | `us.`, `global.` | profile |
| eu-west-1, eu-west-3, eu-central-1, eu-north-1 | `eu.`, `global.` | profile |
| eu-west-2 | `eu.`, `global.`, regional `anthropic.claude-opus-4-6-v1` | profile |
| ap-southeast-2 | `au.`, `global.` | profile |
| sa-east-1, ap-northeast-1, ap-northeast-2, ap-south-1, ap-southeast-1 | `global.` | profile |
| ap-northeast-3 | `global.` listed but refused: "Your account is currently being verified" | — |

The Bedrock API key is valid in us-east-2 only, so if the AWS login session expires only the two
us-east-2 lanes stay usable (10 requests/min). On the EC2 box the instance role stands in for the
profile and needs `bedrock:InvokeModel*` on the model and profiles in every lane region.

## Live, cached, fixture, unavailable

| Label | Meaning |
| --- | --- |
| `live` | the model was called during this run |
| `cached` | an identical call (same model, prompt version, input and source snapshot) was served from the local cache |
| `fixture` | a real model output recorded earlier (`--record-fixtures`) was replayed; carries the original model id and capture time |
| `unavailable` | no output; the product returns its deterministic results with `status: partial` and says so |

Every response lists every inference call with its label in `metadata.inference.calls`.

## Grounding checks

- Extracted passages must occur verbatim in the source (`quote_in_source`, whitespace/quote/dash
  normalised; ellipses allowed as gaps). Unverified passages are never shown as sourced facts.
- Prose runs through `run_grounded`: every number in the text must match a computed fact (formatting,
  percent/fraction and rounding tolerant; clock times and identifiers are not numbers). One corrective
  round is allowed. If invented numbers remain, the sentences containing them are removed (from the text
  and from the structured output) and listed in `narrative.ungrounded_numbers`; if more than half of the
  sentences would go, the whole narrative is withheld instead.

## Cost control

Caching makes repeated runs free. Fixture mode makes tests and demos free. `snowbank models discover`
probes at most four models with 16-token requests; `snowbank models lanes --probe` sends one 16-token
request per lane.
