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
   honouring `Retry-After`. Refusals, truncation, auth and bad-request errors are reported, not retried
   blindly (truncation retries once with a larger `max_tokens`).
4. Caches the validated output under `sha256(model, task, prompt_version, input hash, source snapshot)`.
5. Logs every live call to `$SNOWBANK_HOME/logs/inference.jsonl`: model, task, prompt version, input
   hash, token usage, latency, stop reason, attempts and redacted content per `SNOWBANK_LOG_CONTENT`.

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
probes at most four models with 16-token requests.
