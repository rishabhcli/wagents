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

## How the analysis works

1. **Fetch** (parallel, through the source gateway): the observable's history, extra official
   series, markets with order books and rules, perpetual funding, weather forecasts and normals,
   gas storage, papers, central-bank research feeds and (opt-in) industry news. Every value keeps
   its provenance: source, sanitised endpoint, retrieval time, source timestamp, raw field and
   value, data status and fixture id.
2. **Frame** (Claude): restate the target, list ambiguities, propose competing hypotheses and search
   terms, judge whether a physical mechanism applies, and compare each market's rules with the
   target. A rule comparison counts only if the model's quotation of the rules appears verbatim in
   the rules text; a threshold the model proposes is used only under the same condition.
3. **Extract evidence** (Claude, at most `max_documents` documents ranked by keyword overlap, text
   basis and citations): per claim a verbatim passage, evidence type, identification strategy,
   out-of-sample status, direction for the target and relevance. Code then verifies the passage,
   grades the claim and converts it to a log likelihood ratio.
4. **Signal families** (deterministic): estimators produce a logit-normal distribution for the
   event; adjustments produce a log-likelihood-ratio range. Each family records why it ran, or why
   it is `unavailable` / `not_applicable` / `disabled`.
5. **Walk-forward** each estimator that has history, then **combine** by Monte Carlo.
6. **Ablation, sensitivity and scenarios** re-run the same simulation with the same seed.
7. **Market comparison and paper decision**, then **invalidation conditions** and **monitoring triggers**.
8. **Narrative** (Claude) from the computed facts only, then verified; a **forecast record** is
   appended to `<home>/thesislab/forecasts.jsonl`.

### Target arithmetic

A source that reports values rounded to *d* decimals resolves on the rounded value, so the
threshold that applies to the unrounded quantity is

    round(x, d) > K  ⇔  x ≥ K + ½·10⁻ᵈ        round(x, d) ≥ K  ⇔  x ≥ K − ½·10⁻ᵈ
    round(x, d) < K  ⇔  x ≤ K − ½·10⁻ᵈ        round(x, d) ≤ K  ⇔  x ≤ K + ½·10⁻ᵈ

For the CPI example (`> −0.1`, one decimal) the effective threshold is −0.05. A unit test checks
the equivalence on a dense grid for all four comparators.

### Estimator families

| family | model |
| --- | --- |
| `market_model` | lognormal (GBM) from the **last print**: P(S_T > K) = Φ((ln(S₀/K) + (μ − σ²/2)τ)/(σ√τ)). σ is EWMA(λ = 0.94) volatility of log returns (zero-mean convention), annualised at the series' **empirical observation rate** (≈ 250/yr for business-daily official series, 365 for daily crypto, 8,766 for hourly); μ = 0.25 × the trailing 30-period mean return. Parameter uncertainty is sampled: σ·√(χ²ₙ₋₁/(n−1)) and μ ~ N(μ̂, se). Hourly data is used when the horizon is ≤ 10 days. |
| `historical_analogues` | frequency of the same relative move (K/S₀) over the same number of observation steps in the same series, from the same last print: p ~ Beta(k_eff + ½, n_eff − k_eff + ½), n_eff = n/h because overlapping windows are not independent. FRED/EIA targets use the same calendar months when ≥ 30 such windows exist. For transformed macro targets: frequency of historical prints meeting the condition. |
| `macro_model` | for `pct_change_*` targets: next print ~ N(mean of last 6, residual sd over 36 × √h), or a **nowcast** Δy_m = a + b·Δx_m + ε on a higher-frequency driver (e.g. FRED `GASREGW` for CPI). The nowcast's x_m uses only the first *k* driver observations of each month, where *k* is what is available in the reference month at `as_of`, so the fit, its walk-forward and the live nowcast share one information set. It refits on a rolling 60-month window and replaces the trend model only if its walk-forward Brier skill is higher. |
| `prediction_market` | mid price with logit sd = max((logit ask − logit bid)/4, 0.1). A market on the same event at the same time is one opinion among several, never ground truth. A different definition at the same time keeps half weight and sd ≥ 0.75. A market that **resolves at a different time** is excluded and kept as context only. Weight is also scaled by liquidity, clip(log₁₀(volume + 1)/4, 0.5, 1.5). |
| `prior` | the analyst prior as a logit-normal opinion |

### Adjustment families

| family | log likelihood ratio ℓ |
| --- | --- |
| `funding_liquidity` | per venue ℓ = ∓0.05 × clip(z, ±3), where z is current funding against its history up to `as_of` (positive funding means crowded longs and weighs on upside targets); averaged across venues, range 0.5×–1.5× |
| `physical_constraints` | natural-gas targets only: ℓ = 0.25·(ΔHDD%/10) − 0.20·(storage surplus%/5), capped at ±ln 1.5, range 0.5×–1.5×, sign flipped for downside targets. ΔHDD is the demand-weighted NWS forecast versus NCEI 1991–2020 normals over the same days, plus NOAA CDO observed days after the storage report week when published. The storage surplus is EIA working gas versus its 5-year average. Coefficients are declared and judgmental, with no walk-forward. |
| `literature`, `company_industry` | each verified claim contributes sign × g(grade) × relevance with g = A 0.20, B 0.12, C 0.05, D 0 and relevance 1 / 0.6 / 0.3. Claims are sorted by magnitude and discounted 0.5^rank (correlated studies), and the total is capped at ±0.5. A family whose claims are all neutral or grade D is reported as used with ℓ = 0. |

Evidence grades: **A** causal with experimental, quasi-experimental or structural identification;
**B** other causal, or predictive with out-of-sample validation; **C** descriptive or in-sample
predictive; **D** unverified passage, metadata only, unsupported commentary, or a claim that dates
its finding more precisely than its own passage (e.g. the claim says "December 2026", the passage
only "December"). D carries no weight. Unverified passages are never shown as quotes.

### Combination

    logit P = Σᵢ wᵢ zᵢ + Σⱼ ℓⱼ,   zᵢ ~ N(μᵢ, sᵢ²),   w ~ Dirichlet(60·w̄),   ℓⱼ ~ U[loⱼ, hiⱼ]
    w̄ᵢ ∝ baseᵢ · clip(1 + 2·BSSᵢ, 0.1, 2) · sᵢ

Base weights are market model 1, macro model 1, prediction market 1, historical analogues 0.5 and
prior 0.5. BSS is the family's walk-forward Brier skill: losses are penalised twice as hard as gains
are rewarded. sᵢ is the market scale (same-event factor × liquidity). The reported range is the
central credible interval of `n_simulations` seeded draws. The seed is `rng_seed`, or the first 32
bits of the request hash. The linear pool P = Σ wᵢ σ(zᵢ), followed by the same updates, is reported
as the model-averaging alternative.

### Walk-forward evaluation

For every case t the estimator is refit on data up to t and scored on the realised outcome h steps
later. The market model forecasts P(S_{t+h}/S_t > K/S₀) from volatility up to t. The baseline is the
expanding-window base rate of the same event. Brier skill = 1 − Brier/Brier_baseline. Overlapping
h-step forecasts are correlated, so the standard error of the mean paired Brier difference uses
n_eff = n/h. Skill counts as **demonstrated** only if difference + 1.645·SE < 0, a one-sided
Diebold–Mariano-style test at about 95%.

### Paper decision

All-in cost of YES = ask + slippage + fee; of NO = (1 − bid) + slippage + fee. The Kalshi fee is
0.07·P·(1 − P) per contract and is rounded up to the cent on the order. The conservative edge for
YES is model_lower − cost_yes; for NO it is (1 − model_upper) − cost_no. A position is recommended
only if **every** check passes:

| check | rule |
| --- | --- |
| `interval_width` | width ≤ `acceptable_uncertainty` |
| `decision_deadline` | `as_of` before the deadline |
| `same_event` | close time within 36 h of resolution, strike equals the threshold, strike type matches the comparator, and the model's verified rule comparison finds no mismatch |
| `market_open` | the contract has not closed |
| `edge_after_costs` | best conservative edge ≥ `min_edge` |
| `demonstrated_skill` | at least one non-market estimator has significant walk-forward skill (above). ThesisLab does not trade against a market on unproven models |
| `size_at_least_one` | sizing leaves at least one contract |
| `expected_utility` | CRRA certainty-equivalent gain > 0 at the conservative probability |

Sizing: full Kelly f* = (p − c)/(1 − c) at the conservative probability p and cost c, times
`kelly_fraction`, capped by `max_position_fraction`, `max_loss`, `max_contracts` and the displayed
depth at the quote. The binding constraints are reported. The certainty equivalent is computed
scale-free, CE/W − 1 = expm1(log1p(p·expm1(k·log1p(a)) + (1−p)·expm1(k·log1p(−b)))/k) with
k = 1 − γ, a = n(1−c)/W and b = n·c/W. It is checked against a 60-digit reference up to γ = 20.

### Verification of model output

- Rule quotes, evidence passages and equation passages must appear in the source text after text
  normalisation; an ellipsis may join segments that occur in order. Equation passages from PDFs get
  a letters-and-digits comparison because extracted math is often mangled.
- Narrative: every number must match a computed fact (percent and fraction forms are both
  accepted), and every cited `E…`/`I…`/`S…` id must exist. One corrected draft is requested with the
  offending numbers listed. If that also fails, the narrative is withheld and the dossier says so.
- Model calls are recorded with task, prompt version, model id, input hash, tokens and source
  (`live`, `cached`, `fixture`, `unavailable`). Fixture replays are exact-input only.

### Scoring

`thesislab score` resolves records with explicit outcomes, or with `--auto` for due Binance, FRED
and BLS targets: Binance uses the last hourly close at or before resolution, a proxy for indexes
such as CF BRTI. It writes scorecards with Brier, log loss and the market's Brier at issue, and
prints running means.
