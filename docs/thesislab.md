# ThesisLab

ThesisLab is a research and decision engine for investment questions. A request states a
falsifiable target (an observable compared with a threshold at a resolution time, or a yes/no
event), the sources it may use and, optionally, a paper decision. ThesisLab returns a research
dossier: a **probability range** (never a point), the signal families that produced it with their
weights and walk-forward scores, evidence quoted verbatim from papers, central-bank research and
industry news (every passage checked against the source text), the strongest evidence against the
forecast's lean, a scenario tree, ablation and sensitivity tables, model-versus-market comparison
after fees and slippage, invalidation conditions, monitoring triggers and a **forecast record that
can be scored later** with Brier and log loss.

Every probability, price, fee, edge, size and score is computed in deterministic, tested Python.
Claude (Opus 4.6 on Amazon Bedrock) does three bounded jobs: it frames the question against the
market rules, extracts evidence from documents, and writes the narrative; its output is checked
before use (rule quotes and evidence passages must appear verbatim in the source, narrative numbers
must match computed facts, cited ids must exist) and it never sets a probability, price or
settlement term.

ThesisLab is paper-only. It never places orders, signs transactions or needs a wallet; a "position"
is a recommendation with its sizing arithmetic, labelled `execution: "paper"`.

- Package: `packages/thesislab` (Python 3.13, built on `snowbank-core`)
- Contract: `thesislab.v1` (`thesislab schema request|response` prints the JSON Schemas)
- Local ports: HTTP API **8102**, uAgent **8002** (chat client for demos: **8092**)

## Quick start

```bash
uv sync

# Offline demo: replays real recorded payloads and real recorded Claude outputs (no network, no keys)
uv run thesislab --data-mode fixture --inference-mode fixture demo --out .snowbank/demo/thesislab

# One example, Markdown dossier to the terminal
uv run thesislab --data-mode fixture --inference-mode fixture run \
  --request packages/thesislab/examples/requests/macro_cpi_kalshi.json

# Live: real sources and real Bedrock inference now (drop "as_of" so the analysis clock is "now";
# the BTC example's Kalshi contract settles 2026-12-18 22:00Z, so pick a live ticker after that)
jq 'del(.as_of)' packages/thesislab/examples/requests/macro_cpi_kalshi.json > /tmp/cpi_now.json
uv run thesislab --data-mode live --inference-mode live run --request /tmp/cpi_now.json

# Plain-text entry point (only one narrow, unambiguous pattern is accepted; anything else needs JSON)
uv run thesislab --data-mode live --inference-mode live ask "Will BTC be above \$46k by 2027-01-31 16:00?"

# Score stored forecasts later
uv run thesislab score                                   # open records and scorecards
uv run thesislab score --forecast-id tl-... --outcome 1  # explicit outcome
uv run thesislab score --auto                            # resolve due Binance/FRED/BLS targets from live data

# Local HTTP API (OpenAPI at http://127.0.0.1:8102/docs)
uv run thesislab --data-mode fixture --inference-mode fixture serve --port 8102
curl -s -X POST 'http://127.0.0.1:8102/v1/run?format=markdown' \
  --data-binary @packages/thesislab/examples/requests/energy_natgas_weather.json

# Local uAgent (typed protocol + chat), then call it from another terminal
uv run thesislab --data-mode fixture --inference-mode fixture agent --port 8002
uv run thesislab call --request packages/thesislab/examples/requests/btc_threshold_kalshi.json --markdown
uv run thesislab chat --port 8092 "Will BTC be above \$46k by 2027-01-31 16:00?"
```

Exit codes: `0` for every completed run (read `status`: `complete`, `partial` or
`insufficient_evidence`), `2` invalid request (field-level errors are printed), `3` rejected,
`1` configuration or runtime error. `thesislab score` returns `2` for an unknown forecast id.

## Modes

| setting | values | effect |
| --- | --- | --- |
| `--data-mode` / `SNOWBANK_DATA_MODE` | `live`, `auto`, `cached`, `fixture` | `live` fetches now and fails honestly (`unavailable`); `auto` falls back to cache, then recorded fixtures, labelling each value with its original capture time; `fixture` replays recordings only |
| `--inference-mode` / `SNOWBANK_INFERENCE_MODE` | `live`, `auto`, `cached`, `fixture`, `off` | `fixture` replays recorded Claude outputs keyed by the exact input hash; `off` returns the deterministic dossier without framing, evidence or narrative |
| `--record-fixtures` | flag | writes live payloads and model outputs as fixtures (used by `scripts/record_fixtures.py`) |

Inference inputs are mode-invariant: the same request and the same data produce byte-identical
model inputs, so a recorded output replays only for exactly the input it was recorded against.

## Request contract (`thesislab.v1`)

Top level (`ThesisRequest`, strict: unknown fields are rejected):

| field | type | notes |
| --- | --- | --- |
| `question` | string (10–2000) | the research question in plain words |
| `hypothesis` | string, optional | the thesis being tested |
| `target` | `TargetSpec` | **required**; must be falsifiable |
| `context` | `ResearchContext` | asset, market, company, macro, `physical_system`, notes |
| `event_window` | `{start, end}`, optional | must end by the resolution time |
| `decision_deadline` | UTC datetime | **required**; between `as_of` and the resolution time |
| `sources` | `SourceSelection` | which source families and identifiers may be used |
| `acceptable_uncertainty` | float (0, 1], default 0.3 | widest acceptable probability interval; a decision needs the interval within it |
| `decision` | `PaperDecisionRequest`, optional | asks for a paper position on one contract |
| `prior` | `{probability ∈ (0,1), source, timestamp, rationale}` | an analyst prior, used as an estimator family |
| `competing_hypotheses` | list (≤ 8) | carried into framing and the dossier |
| `disabled_families` | list of signal families | ablation: removed from the main run |
| `options` | `AnalysisOptions` | `n_simulations` (2,000–200,000, default 20,000), `interval_level` ∈ {0.8, 0.9, 0.95}, `max_documents` (≤ 12), `walk_forward_cases` (20–500) |
| `as_of` | UTC datetime, optional | analysis clock; omitted means now. Examples pin it so fixtures replay |
| `rng_seed` | int, optional | Monte Carlo seed; default derived from the request hash |

`TargetSpec`:

| field | notes |
| --- | --- |
| `kind` | `threshold` (observable vs threshold) or `binary_event` (needs a market or a prior) |
| `description` | the unambiguous resolution definition |
| `observable` | `{source: binance\|fred\|bls\|eia, series, transform: level\|pct_change_mom\|pct_change_yoy\|change, frequency, reference_period: YYYY-MM}`; Binance supports `level` only |
| `comparator`, `threshold` | `>`, `>=`, `<`, `<=` and a number, given together |
| `unit` | display unit |
| `rounding_decimals` | decimals the resolution source reports; sets the effective threshold (below) |
| `resolution_time`, `resolution_source` | when and from what the target resolves |

`SourceSelection.families` ⊆ `papers`, `central_bank_research`, `official_data`, `physical`,
`historical_analogues`, `prediction_markets`, `exchange`, `company`. Identifiers: `search_terms`,
`arxiv_ids`, `dois`, `urls`, `fred_series`, `bls_series`, `bea_tables`, `eia_storage`,
`noaa_points` (`{name, lat, lon, ncei_station, weight}`), `markets` (`{venue: kalshi|polymarket|1024ex,
market_id, outcome}`), `exchange_symbols` (`{venue: binance|riverbit|ex1024|okx, symbol}`),
`glasser_queries`.

`PaperDecisionRequest`: `market`, `capital`, `currency`, `max_position_fraction` (default 0.05),
`max_loss`, `max_contracts`, `kelly_fraction` (default 0.25), `risk_aversion` (CRRA γ, default 2),
`fee_model` (`kalshi`, `flat`, `none`), `flat_fee_per_contract`, `slippage` (default 0.01),
`min_edge` (default 0.02).

Semantic checks run after schema validation and report every problem at once: comparator and
threshold together; `binary_event` needs a market or prior; resolution after `as_of` and within three
years; decision deadline not passed and not after resolution; event window within the target;
prior not from the future; a decision requires the `prediction_markets` family; `max_loss` ≤
`capital`; no duplicate disabled families.

## Response contract

`ThesisResponse` carries the Snowbank envelope (`schema_version`, `status`, `metadata` with request
id, as-of, data and inference modes, every model call with its source, prompt version and input
hash, and the RNG seed; `sources` with one status report per resource; `notices`) plus:

| field | content |
| --- | --- |
| `target` | the resolved target: comparator, threshold, **effective threshold**, horizon, fields the model proposed (only if its rule quote verified), ambiguities |
| `probability` | `{lower, median, upper, level, width, method, within_acceptable_uncertainty}` |
| `model_averaging_alternative` | the same inputs combined by a linear pool, for comparison |
| `signal_families` | per family: role (estimator/adjustment), status (`used`, `unavailable`, `not_applicable`, `disabled`), weight, probability range or log-LR range, rationale, method, inputs with provenance, walk-forward |
| `evidence` | per claim: citation, model-extracted claim, verbatim passage (only if verified), type, identification, direction, grade, applied log-LR, sample, assumptions, limitations, interpretation (kept separate), caveat |
| `strongest_opposing_evidence` | evidence ids and families pointing against the forecast's lean |
| `assumptions`, `equations` | declared model equations (`M…`) and equations quoted from sources (`Q…`, with passage check) |
| `scenario_tree` | root plus terciles of the most influential estimator, each with its own range |
| `ablation` | remove one family at a time: median, interval, width change, decision, whether it changed |
| `sensitivity` | weights ×0.5/×2, adjustment log-LRs ×0/×2, market-model volatility ×0.75/×1.25 |
| `walk_forward` | cases, window, Brier, log loss, baseline, Brier skill, difference ± SE, effective cases, significance |
| `market_comparison` | quote with provenance, same-event verdict and reasons, fees, slippage, all-in costs, conservative edges |
| `decision` | `buy_yes`, `buy_no` or `no_position`; contracts, limit, cost, max loss, EV, certainty equivalent, Kelly full/applied, every check with pass/fail and detail; `execution: "paper"` |
| `limitations`, `invalidation_conditions`, `monitoring_triggers` | concrete, machine-readable rules (metric, comparator, threshold, current value) |
| `forecast_record` | id, issue time, resolution definition and source, range, scoring probability (the median), market probability at issue, model version, evidence hash |
| `narrative` | model-written text with `grounding: verified \| withheld \| not_applicable` |

`status` is `complete` when every requested family ran, `partial` when some sources were
unavailable or a family could not run (the dossier says which), and `insufficient_evidence` when no
estimator family could form a probability: then there is no range, no position and no forecast
record, and the dossier says what is missing.
