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

# Plain-text entry point (Claude parses the question; without inference only "Will BTC be above $X by DATE" works)
uv run thesislab --data-mode live --inference-mode live ask "Is Kalshi mispricing this CPI contract? https://kalshi.com/markets/kxcpi/cpi/KXCPI-26DEC-T-0.1"

# Score stored forecasts later
uv run thesislab score                                   # open records and scorecards
uv run thesislab score --forecast-id tl-... --outcome 1  # explicit outcome
uv run thesislab score --auto                            # resolve due price and macro targets from live data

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
| `decision_deadline` | UTC datetime | between `as_of` and the resolution time; omitted means `target.resolution_time` |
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
| `observable` | `{source: binance\|hyperliquid\|yahoo\|fred\|bls\|eia, series, transform: level\|pct_change_mom\|pct_change_yoy\|change, frequency, reference_period: YYYY-MM}`; Binance, Hyperliquid and Yahoo support `level` only |
| `comparator`, `threshold` | `>`, `>=`, `<`, `<=` and a number, given together |
| `unit` | display unit |
| `rounding_decimals` | decimals the resolution source reports; sets the effective threshold (below) |
| `resolution_time`, `resolution_source` | when and from what the target resolves |

`SourceSelection.families` ⊆ `papers`, `central_bank_research`, `official_data`, `physical`,
`historical_analogues`, `prediction_markets`, `exchange`, `company`. Identifiers: `search_terms`,
`arxiv_ids`, `dois`, `urls`, `fred_series`, `bls_series`, `bea_tables`, `eia_storage`,
`noaa_points` (`{name, lat, lon, ncei_station, weight}`), `markets` (`{venue: kalshi|polymarket|1024ex,
market_id, outcome}`), `exchange_symbols` (`{venue: binance|riverbit|ex1024|okx|hyperliquid|coinbase|kraken|deribit, symbol}`),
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

### Crypto and US stock forecasts

[Replay the ETH and NVDA forecasts](../examples/depth/README.md). A `hyperliquid` target uses a
coin such as `ETH`, with `hourly` or `daily` frequency and a UTC candle boundary. A `yahoo` target
uses a stock or ETF ticker such as `NVDA` or `SPY`, daily frequency and the regular US close.
The [NYSE calendar](https://www.nyse.com/trade/hours-calendars) covers 2026–27. The forecast and
walk-forward windows count actual remaining session closes, including early closes. The equity
model annualizes volatility at 252 sessions. It cannot forecast from a missing latest close.

Select `exchange` and supply `exchange_symbols` for settled Hyperliquid funding or independent
Coinbase, Kraken and Deribit observations. The funding adjustment uses completed hourly settlements.
The other observations are listed under `market_context` and carry zero forecast weight.
Selecting `company` for a stock adds [EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
filings, revenue, income, EPS and share count when available. Same-day filings are excluded because
the fact records have only a filing date. Each option reference records the listed expiry separately
from the forecast resolution time.

### Estimator families

| family | model |
| --- | --- |
| `market_model` | lognormal (GBM) from the **last print**: P(S_T > K) = Φ((ln(S₀/K) + (μ − σ²/2)τ)/(σ√τ)). σ is EWMA(λ = 0.94) volatility of log returns (zero-mean convention), annualised at 252 sessions for Yahoo, otherwise at the series' **empirical observation rate** (≈ 250/yr for business-daily official series, 365 for daily crypto, 8,766 for hourly); μ = 0.25 × the trailing 30-period mean return. Parameter uncertainty is sampled: σ·√(χ²ₙ₋₁/(n−1)) and μ ~ N(μ̂, se). Hourly data is used when the horizon is ≤ 10 days. |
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

`thesislab score` resolves records with explicit outcomes, or with `--auto` for due Binance, Hyperliquid,
Yahoo, FRED and BLS targets. Yahoo and Hyperliquid require the exact resolving bar. Binance uses the last hourly close at or before resolution, a proxy for indexes
such as CF BRTI. It writes scorecards with Brier, log loss and the market's Brier at issue, and
prints running means.

## Sources and live status (verified 2026-12-18)

Every adapter goes through the source gateway and labels each value `live`, `cached`, `fixture` or
`unavailable`; an unavailable source is reported in `sources`, `notices` and the affected family's
reason, never replaced by invented data. All committed fixtures were recorded live (none is
synthetic).

| source | access | status during the build | used for |
| --- | --- | --- | --- |
| arXiv API and PDFs | keyless (3 s between calls) | live, recorded; full text = first 8 pages / 24k characters | papers, quoted equations |
| OpenAlex | keyless (no email sent) or `OPENALEX_API_KEY` | live 2026-12-18; keyless requests share a free daily budget per IP (about 100 searches), and a 429 pauses OpenAlex for 1 h | paper search, tried first |
| Semantic Scholar | keyless or `SEMANTIC_SCHOLAR_API_KEY` | keyless requests rate-limited (429): one attempt, then a 5 min pause | paper search, only when OpenAlex fails or finds nothing |
| NBER via Crossref (`prefix:10.3386`) | keyless | live, recorded; mostly metadata only, so not used as evidence | working papers |
| Fed FEDS, FEDS Notes, IFDP; NY Fed Liberty Street; BIS; ECB working papers | keyless RSS | live, recorded; the ECB feed is malformed XML and is reported as a notice | central-bank research |
| FRED | `FRED_API_KEY` (JSON), else keyless fredgraph CSV | live (keyed), recorded | observables, nowcast drivers |
| BLS | `BLS_API_KEY` (v2), else keyless | live (keyed), recorded | CPI target |
| BEA | `BEA_API_KEY` | API returned 503 → treated as unavailable; keyed path implemented, no fixture | national accounts |
| EIA | `EIA_API_KEY` (v2 series), keyless weekly storage JSON | live, recorded | Henry Hub spot, storage |
| NOAA NWS forecasts | keyless | live, recorded | heating degree days |
| NCEI 1991–2020 daily normals | keyless | live, recorded | HDD normals |
| NOAA CDO (GHCND) | `NOAA_CDO_TOKEN` | live; GHCND lags about a week, so recent days are empty and the dossier says so | observed temperatures |
| Kalshi | public API | live, recorded (CPI, BTC, natural gas) | prediction markets, rules |
| Polymarket (gamma + CLOB) | public API | live, recorded (Fed, January 2027) for contract tests | prediction markets |
| 1024EX | public API | live; BTC-USDC funding history too short to use | event markets, funding |
| Binance (`data-api.binance.vision`) | keyless | live, recorded | BTC hourly and daily |
| OKX | public API | live, recorded | funding |
| Riverbit (testnet `pre-api`) | public API | live, recorded; funding history paged to `as_of` | funding |
| Glasser (`serper /news` via metered runs) | `GLASSER_API_KEY` and `SNOWBANK_GLASSER_ALLOW_RUNS=1` | one recorded run, $0.001 charged; disabled by default | industry news |
| Pyth Hermes | needs authentication (401) | not used; Kalshi's weekly natural-gas markets settle on Pyth NATGAS | — |

Glasser runs cost money, so they need an explicit opt-in. Before each run the listed price is read
from the free inspect endpoint; the run is refused unless it is a flat price within
`SNOWBANK_GLASSER_MAX_CHARGE_USD` (default $0.05, ceiling $0.25) and is sent with `max_charge_usd`.
A local ledger (`<home>/thesislab/glasser_spend.json`) refuses runs once
`SNOWBANK_GLASSER_BUDGET_USD` (default $0.25) could be exceeded.

## Inference (Claude on Amazon Bedrock)

Model: Claude Opus 4.6 (`us.anthropic.claude-opus-4-6-v1`) through the core Bedrock provider
(retries with backoff on throttling, structured JSON output validated against Pydantic models).

| task | prompt version | input | output |
| --- | --- | --- | --- |
| `thesislab.frame_question` | `thesislab.frame.2026-12-18.1` | question, target, context, market rules | ambiguities, hypotheses, search terms, physical mechanism, rule alignment with a verbatim quote |
| `thesislab.extract_evidence` | `thesislab.extract.2026-12-18.3` | one document (with publication date) and the target | ≤ 4 claims with verbatim passages, ≤ 3 equations |
| `thesislab.dossier_narrative` | `thesislab.narrative.2026-12-18.2` | computed facts only | summary, scenario explanations, opposing evidence, what would change the view |
| `thesislab.parse_request` | `thesislab.parse.2026-12-18.1` | chat message, `as_of`, market links found by code | target (series, comparator, threshold, time), decision market, search terms, families, missing information |

Extraction runs two documents at a time (larger bursts were throttled). Fixture replay covers every
model call in every example. The build used 84 successful live model calls, including the live demo; another 9 attempts
failed (an expired AWS session and throttling).

## Chat (Agent Chat Protocol)

The chat layer in `snowbank_core.chat` calls these hooks (`packages/thesislab/src/thesislab/chat.py`):

- **Natural-language entry** (`draft_from_text`). JSON passes through. Otherwise `thesislab.parse_request` reads the
  message with any Kalshi/Polymarket links found by code. Code then checks the draft: a threshold or time is kept
  only if its quote is in the message, and a market id only if it is written in the message. A Kalshi contract's own
  fields (close time, strike) fill a missing resolution time or threshold. Anything still missing stays missing, so
  validation names it and the chat layer asks for it with a form card (`form_fields`: threshold, comparator,
  resolution time, price/data series select, decision deadline, decision market). Form answers may use shorthand
  (`bls:CUSR0000SA0:pct_change_mom`, a link or ticker as text, `2027-01-31 21:00`). Without inference only the BTC
  pattern above works. Recorded parses for the starter prompts are in `examples/chat/parse_messages.json`
  (re-record with `scripts/record_parse_fixtures.py`).
- **Summary** (`chat_summary`): the range against the market's all-in YES/NO prices, the paper call, edge after
  costs, walk-forward skill, the top evidence for and against the lean, the first invalidation rule, verification
  counts, caveats (proxies, judgmental adjustments that move the median, unavailable sources) and sponsor credits
  (Glasser news, Riverbit and 1024EX funding). Every number is read from the response.
- **Next steps**: "Size it with PositionForge" hands over a PositionForge request (the market as a binary
  instrument restricted to the leaning side, the conservative bound as the view, `source: ThesisLab forecast <id>`,
  capital and limits left for PositionForge's form), only when the market settles on the same event; "Watch
  triggers"; "Full report".
- **Watches** (`watch_spec`): invalidation conditions map one to one, the quote-move trigger becomes ±step around
  the mid, and the deadline trigger counts down hours. Ids come from metric and comparator, so re-checks match. The
  re-check request drops `as_of`, document families and Glasser (nothing to extract with inference off).
- **Consultation** (`plan_consultations` / `apply_consultations`): with a decision market, ThesisLab asks MarketGrid
  for a cross-venue consensus and settlement comparison. The answer goes into `context.notes` (shown as a dossier
  notice and given to the framing model), never into the arithmetic; the seed is pinned so the Monte Carlo draws
  match. Without an answer ThesisLab goes ahead alone and says so.
- **Estimates and chat defaults**: `estimate_seconds` models framing (≈18 s), extraction rounds (≈12 s per two
  documents), narrative (≈24 s) and data fetches; `chat_defaults` trims only a defaulted `max_documents` 6 → 4.

## Outside replay by Hunch Backtest

After a chat run on a BTC or ETH price threshold, ThesisLab asks **Hunch Backtest (by pickerof,
acquired on Crewbase)** what history did after a move like the current one. Hunch Backtest is an outside
Fetch.ai agent (`agent1qwlzqv85vdvrq9n8w994wqvc2ptfalw9nqm8sql5sg8fv5x7t953g5509nx`) that replays a
rule on $1,000 of paper capital using 1024EX testnet hourly prices with 0.1% cost per side. It reports the full
history, the first 80% and the final 20% separately (`packages/thesislab/src/thesislab/hunch.py`).

- **The move.** The market model records the observable's change over the last 4 h and 24 h from the hourly
  prints it already uses. They appear in `market_context` as "BTCUSDT change over 4 h" and "BTCUSDT change over
  24 h", with both endpoints in the provenance note. They are context only: they are not pooled, and the narrative
  model does not see them.
- **The rule.** Horizons up to 24 h use the 4 h move, and longer ones use the 24 h move. The trigger is a drop or rise
  at least as large as the current move, rounded down to 0.5-point steps with a 0.5% minimum. The hold is the
  time to resolution in whole hours, capped at 72 h (the longest hold confirmed live). ThesisLab sends Hunch's own
  `RULE {"market":…,"direction":…,"threshold":…,"window":…,"hold":…,"size":10.0}` JSON, because live probes
  showed that prose can be reinterpreted. Stock symbols are rejected, so stocks are not asked.
- **The check.** Hunch echoes the rule it ran. If the echo differs from what was sent in market, direction,
  threshold, window or hold, the reply says so and none of Hunch's numbers are quoted. Otherwise the note under
  **Asked the other agents** gives the move, the replayed rule and, in Hunch's own terms, the closed trades, the
  win rate, the ending balance (which can include a trade still open at the end) and the maximum drawdown for all
  history and the newest 20%. A newest-20% sample under 5 trades is flagged as small. An example from a live run on
  2026-12-18:

  > Outside replay by Hunch Backtest (by pickerof, acquired on Crewbase): BTC fell 0.51% over the last 4 h, so it
  > replayed buying after every ≥0.5% 4 h drop and holding 11 h, about the time to resolution. All history: 54
  > closed trades, 35.2% wins, ending balance $961.00 from $1,000, max drawdown 4.33%. Newest 20%: 10 closed
  > trades, 40.0% wins, ending balance $996.46 from $1,000, max drawdown 1.03%. Data: 1024EX testnet hourly prices,
  > 0.1% cost per side. Context only; ThesisLab's probability and paper call are unchanged.

- **Advisory only.** The replay never changes the probability, the evidence or the paper call. A timeout, an
  error or a rejected rule becomes a one-line note, and the dossier is delivered unchanged. Hunch answered in
  about 4 s in live tests.
- **Routing.** This uses the same outside-agent client as PositionForge's RiskGuard check
  (`snowbank_core.chat.external`). Each product names its outside agent with `external_agent`. Replies are routed
  to the waiting question before the per-sender limit and the conversation controller. Unsolicited messages get no
  reply.

| Variable | Default | Meaning |
| --- | --- | --- |
| `SNOWBANK_HUNCH_ADDRESS` | Hunch Backtest's address in mailbox mode; off in local mode | Empty or `off` disables the replay |
| `SNOWBANK_HUNCH_TIMEOUT_S` | `25` | Seconds to wait for Hunch Backtest's answer |

## Examples

All requests pin `as_of` so they replay offline. Results below are the committed outputs in
`packages/thesislab/examples/outputs/` (`.json` and `.md`).

| request | what it exercises | result |
| --- | --- | --- |
| `macro_cpi_kalshi` | BLS CPI-U month-over-month with reporting rounding (effective threshold −0.05); FRED gasoline nowcast; Kalshi `KXCPI-26DEC-T-0.1`; central-bank research and arXiv/NBER evidence. One claim reads a February 2026 post's "December" as December 2025; the passage does not state the year, so the claim is graded D | 50.3%–64.8% (median 57.1%) vs market mid 0.465. **No position**: conservative edge 0.006 < 0.03, and the nowcast's walk-forward skill (BSS −0.049 over 81 months) is not significant |
| `btc_threshold_kalshi` | Binance hourly market model with a 150-case walk-forward; analogues; funding from OKX, Riverbit and 1024EX; Kalshi `KXBTCD-26DEC1817-T44499.99` same-event check (BRTI rules); arXiv and NBER evidence | 48.9%–57.7% (median 53.4%) vs mid 0.565. **No position**: no edge after costs and no significant skill |
| `btc_threshold_ablation` | the same request with `prediction_market` disabled | 43.4%–57.7% (median 50.6%); the model-only view sits below the market, but without demonstrated skill it is reported, not traded |
| `energy_natgas_weather` | EIA Henry Hub (business-daily), NWS and NCEI heating degree days (−25%), EIA storage (+6.2% vs 5-year), arXiv full texts with quoted equations, Glasser headlines, a Kalshi weekly natural-gas market on another date | 19.3%–36.9% (median 27.3%). The Kalshi market is excluded (different date, settlement source and strike). **No position** |
| `insufficient_evidence_testnet_token` | papers only, no observable, market or prior | `insufficient_evidence`: no range, no position, no forecast record; says what is missing |
| `invalid_prior_certainty`, `invalid_inconsistent_dates` | validation | field-level errors (`prior.probability` must be < 1; deadline after resolution; decision without prediction markets; `max_loss` > `capital`) |

None of the examples recommends a position. That is the honest result on 2026-12-18: wherever
an edge appeared, the models behind it had not beaten the base rate out of sample beyond noise. The
sizing, fee and expected-utility arithmetic is covered by unit tests.

### Recording fixtures

```bash
# pass 1: stamp as_of and record source payloads live (inference off);
# pass 2: record real Claude outputs against exactly those payloads;
# pass 3: regenerate examples/outputs offline
uv run python packages/thesislab/scripts/record_fixtures.py [--only STEM] [--glasser STEM] \
    [--passes 1,2,3|g] [--keep-inference-cache]
```

Examples share resources (central-bank feeds, Binance candles, Kalshi books), so all sources are
recorded first and model outputs second. A later example therefore never overwrites data that an
earlier example's model outputs were recorded against. `--passes g` records only the Glasser
resources of the `--glasser` examples.

## Limitations

- **Proxies.** Binance BTCUSDT hourly closes stand in for CF Benchmarks' BRTI (Kalshi averages the
  60 seconds before 5 PM ET); the basis is not modelled. Kalshi's weekly natural-gas markets settle on
  Pyth NATGAS, which needs authentication, so they can only be context for an EIA-settled target.
- **Judgmental coefficients.** The physical, funding and evidence-grade coefficients are declared,
  not fitted, and these adjustment families have no walk-forward. The sensitivity table shows their
  effect at ×0 and ×2.
- **Independence.** Families are pooled as conditionally independent opinions. The analogue base
  rate and the macro model's baseline draw on the same history, so the pool can still lean towards
  the base rate.
- **Walk-forward statistics.** Overlap is handled with n_eff = n/h rather than a HAC estimator. The
  market model's walk-forward covers 150 cases of recent history, so regime shifts outside that
  window are not tested.
- **Model output.** Passages, rule quotes, dates in claims, narrative numbers and cited ids are
  verified. Whether a correctly quoted passage means what the extracted claim says, and whether a
  narrative citation fits its sentence, is not machine-checked; the dossier keeps claims, passages
  and interpretations in separate columns so a reader can check.
- **Coverage.** Paper search goes to OpenAlex first, keyless. Its free budget is shared per IP, so
  heavy use needs `OPENALEX_API_KEY`. Semantic Scholar needs a key at useful rates and is asked only as
  a fallback. NBER results via Crossref are mostly
  metadata. The ECB feed was malformed. BEA was down (503), so its keyed path has no recorded
  fixture. GHCND observations lag about a week. 1024EX BTC funding history was too short to use.
- **Scope.** One contract per decision with no portfolio interaction. Kalshi taker fees follow the
  published formula; other venues use `flat` or `none`. `score --auto` covers Binance, Hyperliquid, Yahoo, FRED and BLS
  targets; EIA and venue-settled targets need explicit outcomes.
- **Snapshots.** Examples are snapshots as of 2026-12-18 10:46Z (CPI, energy) and 11:07Z (BTC). Run
  live for current prices; the BTC contract settles 2026-12-18 22:00Z.

## Marketplace description and pricing (documentation only — not published)

**ThesisLab — falsifiable research dossiers with a paper decision.**
Send a question with a resolvable target. ThesisLab assembles papers, central-bank research,
official statistics (FRED, BLS, EIA, NOAA), prediction-market prices and rules (Kalshi, Polymarket,
1024EX), exchange data and funding, and opt-in industry news. It returns a probability range with
the families behind it, their out-of-sample track record, verbatim-checked evidence, scenarios,
ablations and what would change the view. It compares the range with the market after fees and
slippage and makes a paper call that trades only when the edge survives costs and the model has
beaten the base rate beyond noise. Every forecast gets an id and can be scored later. Paper-only:
no orders, no keys or wallet required.

Suggested pricing: **$0.75 per live dossier** (typically 6–10 Claude calls plus public data),
**$0.25 per re-run** of the same request within 24 hours (cached documents), **free** fixture
replays and scoring. Team tier **$99/month** for 200 dossiers with forecast scorecards. Paid
upstream data (Glasser) passed through at cost, capped at $0.05 per request.
