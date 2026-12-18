# MarketGrid

MarketGrid is a market-intelligence terminal for trading agents. One request (a question in plain
English, structured instruments, or both) returns a normalised snapshot across perpetuals, spot,
oracles, prediction markets and agent marketplaces in which **every number carries its source,
endpoint, retrieval time, source timestamp, units, symbol mapping, confidence and provenance**. It
then says which feeds are stale, which disagree, which are not comparable (testnet, closed equity
sessions, venue-internal indexes), what the settlement rules of each event contract actually say
(with verbatim, verified quotes), what would invalidate the snapshot, and whether the evidence is
sufficient at all.

MarketGrid is read-only. It never places orders, never signs transactions and never needs a
wallet. Venue accounts are not required; optional keys only raise rate limits or unlock free
discovery endpoints.

- Package: `packages/marketgrid` (Python 3.13, built on `snowbank-core`)
- Contract: `marketgrid.v1` (`marketgrid schema request|response` prints the JSON Schemas)
- Local ports: HTTP API **8101**, uAgent **8001** (chat client for demos: **8091**)

## Crypto and US stocks

[Replay the ETH and NVDA snapshots](../examples/depth/README.md) without keys. Use `source_allowlist`
to limit the exchanges and data providers. For crypto, `history` requests completed Hyperliquid hourly
candles. For US stocks and ETFs, it requests daily closes, session returns, and beta and correlation
against the S&P 500 over up to 60 shared returns. A price from the current session can be a quote,
but only completed sessions enter historical volatility.

`derivatives` requests Deribit futures basis, DVOL, and the strike smile nearest the requested horizon
for BTC or ETH. The option reference is Black N(d2) at the listed expiry, using the forward and
interpolated mean call/put mark IV. Check the expiry and strike in the metric before comparing it with
a contract. `market_context` adds CoinGecko, DefiLlama and the Fear & Greed index. `fundamentals`
requests SEC facts and filing references. Filing dates must precede the analysis date in New York.
Net margin requires net income and revenue from matching periods in one filing. Year-over-year revenue
growth uses the comparative column in that same filing, with matching units and concept.

## Quick start

```bash
uv sync

# Offline demo: replays real recorded payloads and real recorded model outputs (no network, no keys)
uv run marketgrid --data-mode fixture --inference-mode fixture demo --out .snowbank/demo/marketgrid

# One example, Markdown to the terminal
uv run marketgrid --data-mode fixture --inference-mode fixture run \
  --request packages/marketgrid/examples/requests/01_btc_stage_demo.json

# Scenario overlays (synthetic, labelled): a stale Binance feed, a conflicting OKX feed
uv run marketgrid --data-mode fixture --inference-mode fixture \
  --fixture-overlay packages/marketgrid/fixtures/scenarios/stale-binance/sources \
  run --request packages/marketgrid/examples/requests/01_btc_stage_demo.json

# Live: real venues now, real Bedrock inference (drop as_of so the analysis clock is "now")
uv run marketgrid --data-mode live --inference-mode live ask \
  "BTC on Riverbit vs Binance right now, and what do Kalshi odds say about 45k by 4pm ET?"

# Local HTTP API (OpenAPI at http://127.0.0.1:8101/docs)
uv run marketgrid serve --port 8101
curl -s -X POST 'http://127.0.0.1:8101/v1/run?format=markdown' \
  --data-binary @packages/marketgrid/examples/requests/04_prediction_cross_venue.json

# Local uAgent (typed protocol + chat), then call it from another terminal
uv run marketgrid agent --port 8001
uv run marketgrid call --request packages/marketgrid/examples/requests/05_eth_funding_comparison.json --markdown
uv run marketgrid chat --port 8091 "ETH funding on OKX vs 1024EX right now?"
```

Exit codes: `0` for every completed run (read `status`: `complete`, `partial` or
`insufficient_evidence`), `2` invalid request (field-level errors are printed), `3` rejected,
`1` configuration or runtime error.

## Modes

| setting | values | effect |
| --- | --- | --- |
| `--data-mode` / `SNOWBANK_DATA_MODE` | `live`, `auto`, `cached`, `fixture` | `live` fetches now and fails honestly; `auto` falls back to cache, then recorded fixtures, labelling each value `cached`/`fixture` with its original capture time; `fixture` replays recordings only |
| `--inference-mode` / `SNOWBANK_INFERENCE_MODE` | `live`, `auto`, `cached`, `fixture`, `off` | `off` runs every deterministic path (keyword parsing, keyword contract matching, venue-field settlement terms) and releases no prose |
| `--fixture-overlay DIR` | scenario directory | shadows base fixtures (used by the stale/conflict scenarios) |
| `--record-fixtures` | flag | records live payloads and model outputs as fixtures |

Inference inputs are mode-invariant: the model sees values, ages relative to `as_of`, venue fields
and rule text, never data-status labels, cache ages or request ids, so a recorded output replays
exactly. Set `as_of` in a request to replay a snapshot deterministically.

## Request contract (`marketgrid.v1`)

At least one of `question`, `instruments` or `assets` is required. Unknown fields are rejected.

| field | type | default | meaning |
| --- | --- | --- | --- |
| `schema_version` | `"marketgrid.v1"` | `marketgrid.v1` | contract version |
| `question` | string ≤ 4000 | — | natural-language question; parsed by the model, validated against the registry |
| `instruments` | list ≤ 25 of InstrumentSpec | `[]` | free text and/or venue + symbol + kind + network + asset |
| `assets` | list ≤ 10 of tickers | `[]` | shortcut (`BTC`, `ETH`, `SOL`, `NVDA`, …); case-insensitive, unknown tickers rejected |
| `fields` | list of `price`, `mark`, `oracle`, `funding`, `open_interest`, `volume`, `order_book`, `liquidity`, `volatility`, `odds`, `settlement_rules`, `agent_insights`, `derivatives`, `history`, `fundamentals`, `market_context` | inferred from assets and named venues | what to observe; `odds` pulls in `volatility` and `settlement_rules`, `liquidity` pulls in `order_book` |
| `window` | `{start, end}` | — | period of interest (end must follow start) |
| `decision_deadline` | ISO-8601 | — | when the buyer must decide; event contracts settling at/after it are preferred; must follow `as_of` |
| `source_allowlist` | list of venues | all | only these sources are queried |
| `freshness` | `{default_seconds, per_field}` | see below | staleness tolerances in seconds (> 0) |
| `detail` | `summary` \| `standard` \| `full` | `standard` | `summary` drops depth/volume/OI rows; `full` lists every provenance row |
| `comparison` | `none` \| `cross_venue` \| `reference` | `cross_venue` | grouping for consensus and conflict checks |
| `reference_notional_usd` | 0 < x ≤ 50,000,000 | 10,000 | order size for perp/spot slippage and depth |
| `event_notional_usd` | 0 < x ≤ 5,000,000 | 1,000 | order size for event-contract cost |
| `volatility_lookback_hours` | 6 – 720 | 48 | completed hourly candles used for realised volatility |
| `max_event_contracts_per_venue` | 1 – 12 | 3 | strikes kept per venue (nearest the anchor price or a strike named in the question) |
| `fees` | FeeAssumptions | Kalshi published taker formula | fee model for break-even probabilities |
| `compare_to` | `"last"` or a request id | — | report what changed versus an earlier snapshot of the same request |
| `as_of` | ISO-8601 | now | analysis clock for ages, expiries and horizons |

**InstrumentSpec**: `text` (free text), `venue` (`riverbit`, `1024ex`, `kalshi`, `polymarket`,
`binance`, `okx`, `chainlink`, `agentverse`, `glasser`, `hyperliquid`, `coinbase`, `kraken`, `deribit`,
`yahoo`, `sec_edgar`, `coingecko`, `defillama`, `fear_greed`), `symbol` (venue-native: `BTC` on Riverbit,
`BTC-USDC` or a market id such as `28357` on 1024EX, `KXBTCD` or `KXBTCD-26DEC1817-T44999.99` on
Kalshi, an event slug on Polymarket, `BTCUSDT` on Binance, `BTC-USDT-SWAP` on OKX, `agent1…` on
Agentverse), `kind` (`perpetual`, `spot`, `event_contract`, `oracle`, `index`, `agent`, `dataset`),
`network` (`mainnet`/`testnet`), `asset`. A symbol needs a venue; kind and network are checked
against what the venue offers (Riverbit perps are testnet-only).

**Default freshness tolerances (seconds)**: price, mark, order book, liquidity 120 · odds 300 ·
open interest 900 · funding, volume 3,600 · oracle 3,900 (1 h Chainlink heartbeat + 5 min) ·
volatility 7,200 · agent insights 86,400 · settlement rules 7 days · derivatives 900 · issuer facts
and market context 86,400 · session history 5 days. `per_field` wins over
`default_seconds`, which wins over these defaults.

Validation errors are returned together, field by field (HTTP 422, CLI exit 2), for example
`fields[0]: Input should be 'price', 'mark', …`, `instruments[0].symbol: not a Kalshi series or market
ticker`, `instruments[3].network: riverbit perpetual is available on ['testnet']`,
`decision_deadline: must be after as_of`. See `examples/requests/invalid_*.json`.

## Response contract

| field | meaning |
| --- | --- |
| `status` | `complete`; `partial` (a requested source or model step was unavailable); `insufficient_evidence` |
| `intent` | how the request was understood: assets, venues, fields, deadline, strike hints, unsupported parts, `parsed_by` (`structured_request`, `model`, `deterministic_fallback`) |
| `instruments` | every instrument considered, with status (`resolved`/`unavailable`), how it was resolved (`registry`, `explicit_request`, `model_validated`, `discovery`, …) and what in the request led to it |
| `snapshot` | ObservedValue list (below) |
| `comparisons` | consensus groups (price in USD-equivalent; annualised funding) with per-venue deviation, robust z, status (`agrees`, `conflict`, `stale`, `non_comparable`, `missing`) and whether it voted |
| `derived` | metrics with `formula`, `inputs` (observation or metric ids), instruments, assumptions and notes |
| `flags` | `stale`, `conflict`, `non_comparable`, `missing_value`, `unavailable_source`, `future_timestamp`, `crossed_book`, `wide_spread`, `thin_book`, `synthetic_data`, `self_referential_index`, `zero_volume`, `fallback_data` |
| `settlement` | per event contract: payout condition, strike(s), source (canonicalised), observation time, averaging window, early-close, rules text and SHA-256, verbatim quotes with `verified`, ambiguities, consistency checks, extraction method |
| `settlement_comparisons` | contract pairs across venues: same underlying/source/window, time gap, strike gap, verdict (`equivalent`, `related_with_differences`, `not_comparable`) and the differences |
| `anomalies` | unusual readings with possible explanations (oracle lag, mark/index divergence, funding divergence, perp vs share-price gap, event-vs-reference gaps, overround, non-monotonic ladders, agent unresponsive, settlement mismatch) |
| `invalidation` | exact numeric conditions: consensus band (±2σ of the horizon move at realised vol, min ±25 bps), per-instrument staleness deadlines, implied-probability bands (±0.05), rules hash changes, funding sign flips, decision deadline |
| `valid_until` | earliest of those deadlines |
| `evidence` | explicit verdict: `sufficient`, requirements `satisfied`, `weak`, `missing` |
| `changes` / `compared_to` | what changed versus `compare_to` (values, flags, instruments, settlement terms) |
| `narrative` | model-written explanation released only if every number in it matches a computed fact (`grounding: verified`); otherwise `withheld` with the offending numbers |
| `sources` | every source call: status (`live`, `cached`, `fixture`, `unavailable`), endpoint, retrieval time, latency, fixture id, error |
| `notices`, `metadata` | limitations and reproducibility data (as_of, modes, model calls with input hashes, code version, input hash) |

**ObservedValue**: `id`, `instrument_id`, `venue`, `network`, `kind`, `field` (venue-neutral, e.g.
`mark_price`, `yes_ask`, `funding_rate`), `value` (null when the source sent null or garbage —
never zero), `units`, `symbol` (venue symbol, canonical id, asset, quote, mapping method),
`source_timestamp`, `timestamp_basis` (`source` or `retrieval_proxy`), `age_seconds`, `freshness`,
`tolerance_seconds`, `confidence` with `confidence_factors`, and `provenance` (source, endpoint or
document, retrieval time, source timestamp, data status, fixture id, synthetic, cache age, raw field
path, raw value, payload SHA-256, note).

## How the analysis works

- **Symbols.** A registry maps tickers and aliases to canonical ids
  (`BTC-USD:perp:riverbit-testnet`, `BTC-USDC:perp:1024ex-mainnet`, `BTC-USDT:spot:binance`,
  `BTC-USD:oracle:chainlink-ethereum`, `event:kalshi:<ticker>`, …). Model-proposed instruments and
  contracts are accepted only if they exist in the venue's own listing; invented ids are rejected
  with a notice.
- **Timestamps and staleness.** Age is measured at `as_of` from the source timestamp, or from the
  retrieval time when the venue gives none (labelled `retrieval_proxy`, confidence × 0.85). Source
  times more than 120 s after `as_of` are flagged `future_timestamp`. In-progress candles are
  excluded.
- **Confidence.** live 0.95 · recorded fixture 0.80 · cached 0.85 decaying 10 %/h (floor 0.40) ·
  synthetic 0.25; × 0.45 stale, × 0.70 freshness unknown, × 0.85 no source timestamp, × 0.60 testnet,
  × 0.50 conflict.
- **Consensus and conflicts.** One vote per instrument (a perp votes with its mark; its own index is
  shown, not counted). Mainnet, fresh values only; the median is computed, values beyond ±50 bps of
  it are excluded when a strict majority agrees (otherwise all are kept and the uncertainty is
  stated). Testnet venues, closed equity sessions and stale values are shown as `non_comparable` or
  `stale` and never vote.
- **Funding.** Each venue's rate is normalised to its real interval (Riverbit and 1024EX publish it;
  OKX is derived from `fundingTime − prevFundingTime`; 1024EX is cross-checked with its daily rate),
  then annualised (`rate × 8760 / interval`) and per 8 h. Funding deviations are absolute (bps of APR,
  tolerance 10 percentage points); opposite signs raise `funding_divergence`.
- **Liquidity.** Visible-book walks for the requested notional (bps vs mid for perps/spot,
  probability points for event contracts), depth within 10/50 bps (marked as a lower bound when the
  snapshot does not reach that far), thin/one-sided/crossed books and wide spreads.
- **Implied probabilities.** Mid of the two-sided quote (last trade only when a side is missing),
  Kalshi's published taker fee `ceil(0.07 · C · P · (1−P))` for fee-adjusted break-evens,
  overround for mutually exclusive outcomes, monotonicity across a strike ladder, and a driftless
  lognormal reference `N(d2)` from consensus spot and realised volatility — labelled as a reference,
  never as a market quote.
- **Settlement rules.** Venue fields (Kalshi strike type/strikes/settlement sources/close time,
  Polymarket end date and title strike, 1024EX end time and outcome labels) are primary. The model
  extracts source, observation time, averaging window, strike and payout condition; each field is
  used only if a verbatim quote supporting it is found in the published rules, and a payout sentence
  is used only if all its numbers appear in the rules, title or venue fields. Otherwise a condition
  is assembled from venue fields and labelled as such. Contracts are then compared across venues
  (source, observation time, averaging window, strike, payoff shape).
- **Equity perps.** MarketGrid compares active Hyperliquid `xyz:` contracts with Yahoo shares and
  optional Glasser quotes. Cash references vote only during the regular session. The
  [NYSE calendar](https://www.nyse.com/trade/hours-calendars) covers 2026–27 holidays and early
  closes. Outside that range cash quotes cannot vote.
- **Narrative.** The model explains the computed facts; numbers are checked against them (one
  corrective retry, then withheld). Venue names with digits and `HH:MMZ` times are normalised for the
  check only.

## Sources and live status (verified 2026-12-18)

| source | endpoints | auth | status |
| --- | --- | --- | --- |
| Hyperliquid | [public info API](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint/perpetuals) | none | recorded ETH and `xyz:NVDA` mark, book, funding, candles |
| Coinbase and Kraken | public USD ticker and book | none | recorded ETH spot |
| Deribit | index, futures, options, volatility index | none | recorded ETH |
| Yahoo Finance | daily chart and regular-session metadata | none | recorded NVDA and S&P 500 |
| SEC EDGAR | [issuer map, XBRL company facts, submissions](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | none | recorded NVDA |
| CoinGecko, DefiLlama and Alternative.me | global market totals, stablecoins and sentiment | none | recorded market context |
| Riverbit (testnet) | `POST https://pre-api.riverbit.io/info` `metaAndAssetCtxs`, `l2Book`, `candleSnapshot` | none | **live**; testnet only, prices are not mainnet evidence; null funding/premium on some assets treated as missing |
| 1024EX perps (mainnet + testnet) | `api-mainnet.1024ex.com` / `api-testnet-stable.1024ex.com` `/api/v1/perp/markets/{sym}/ticker`, `/index-price`, `/funding-rate`, `/orderbook` | none (public) | **live**; index has a single `1024_internal` component (flagged `self_referential_index`); testnet mirrors mainnet prices |
| 1024EX prediction markets | `/api/v1/prediction/search`, `/api/v1/prediction/markets/{id}` (+ outcomes, orderbook, stats) | none (public) | **live**; testnet API keys need a wallet signup, so trading endpoints are not used |
| Kalshi | `api.elections.kalshi.com/trade-api/v2` `/markets?series_ticker=`, `/markets/{ticker}`, `/markets/{ticker}/orderbook`, `/events/{ticker}` | none | **live**; quotes have no timestamp (retrieval proxy) |
| Polymarket | `gamma-api.polymarket.com/events?slug=`, `/public-search`; `clob.polymarket.com/book` | none | **live**; Gamma best bid/ask can lag (flagged), CLOB books are timestamped |
| Binance spot | `data-api.binance.vision/api/v3` 24hr, bookTicker, depth, klines | none | **live** via the official public mirror |
| Binance main/futures | `api.binance.com`, `fapi.binance.com` | none | **unavailable** here: HTTP 451 (location restriction); Binance funding is reported unavailable |
| OKX | `www.okx.com/api/v5/market/ticker`, `/public/mark-price`, `/public/funding-rate`, `/market/index-tickers` | none | **live** |
| Chainlink | `eth_call` on BTC/USD and ETH/USD aggregators via `ethereum-rpc.publicnode.com` (or `ETH_RPC_URL`) | none | **live**; feed description is checked before decoding |
| Agentverse | `POST /v1/search/agents`, `GET /v1/search/analytics/insights/{address}?contract=mainnet` | optional `AGENTVERSE_API_KEY` (Bearer) | **live** |
| Glasser | `GET /public/catalog`, `POST /v1/endpoints/search`, `/inspect` (free); `POST /v1/runs` (paid) | `GLASSER_API_KEY` | discovery **live**; paid runs **off by default** (`SNOWBANK_GLASSER_ALLOW_RUNS=1`, per-run cap `SNOWBANK_GLASSER_MAX_CHARGE_USD`=0.05, budget `SNOWBANK_GLASSER_BUDGET_USD`=0.25 tracked in a local ledger); fixture mode replays the recorded NVDA quote |

Secrets are read only through `settings.secret(NAME)` from the environment, `./.env` or
`~/.snowbank/secrets.env`; they are never logged, recorded or rendered (endpoints are sanitised).

## Inference (Claude on Amazon Bedrock)

| task | input | validation | without the model |
| --- | --- | --- | --- |
| `marketgrid.parse_request` | question, as_of, stated deadline, known assets/venues/fields | assets/venues/fields must be in the registry; strike hints must appear in the question; deadlines must be plausible | keyword rules (assets, venues, fields, strikes, deadlines such as "before 4pm ET") |
| `marketgrid.match_contracts` | the need + the venue's own candidate list | every id must be one of the candidates | keyword rules + notice |
| `marketgrid.extract_settlement` | contract title, published rules, structured venue fields | verbatim quote check per field; payout-sentence number check; cross-checks against venue fields | venue fields only, rules text verbatim |
| `marketgrid.narrative` | computed facts only | every number must match a fact; one corrective retry; else withheld | no prose; the structured report stands alone |

Default model `us.anthropic.claude-opus-4-6-v1` (us-east-2). One extraction runs per Kalshi
expiry/Polymarket event; sibling strikes reuse its source/time/window readings and get their own
strike and payout condition from venue fields.

## Examples

All examples were recorded from one live snapshot (`as_of` in each file) and replay in fixture mode;
outputs are in `packages/marketgrid/examples/outputs/` (`.json` and `.md`).

| example | shows |
| --- | --- |
| `01_btc_stage_demo` | BTC across the Riverbit testnet perp, 1024EX perps, Binance spot, OKX, Chainlink, Kalshi's ladder, Polymarket's daily strikes and a 1024EX prediction market: consensus, testnet non-comparability, funding normalisation, fee-adjusted event pricing, settlement comparison |
| `02_btc_settlement_window_change` | same request with an earlier decision deadline and `compare_to: "last"`: different Polymarket expiry selected, reported as changes |
| `03_btc_tight_oracle_tolerance` | per-field tolerances (oracle 60 s, price 60 s): stale oracle excluded, short `valid_until` |
| `04_prediction_cross_venue` | Kalshi vs Polymarket on "BTC above 45k": same bet or not (source, time, averaging, strike) |
| `05_eth_funding_comparison` | ETH funding on Riverbit testnet, 1024EX, OKX normalised to one basis; Binance futures unavailable |
| `06_messy_natural_language` | slang question with a deadline in ET and a trade-advice request (declined) |
| `07_nvda_equity_perp_reference` | NVDA perps vs the share price (paid Glasser quote, closed session) |
| `08_agent_insights` | Agentverse agents serving BTC prices: interactions, ratings, unresponsive/inactive listings |
| `09_1024ex_event_discovery` | model-validated discovery of 1024EX prediction markets compared with Kalshi |
| `invalid_*.json` | field-level validation errors |
| `outputs/scenarios/stale-binance` | synthetic overlay: Binance recording re-dated 2 h; stale flags, exclusion from consensus |
| `outputs/scenarios/conflict-okx` | synthetic overlay: OKX swap prices +2 %; conflict flag, outlier excluded |

### Recording fixtures

```bash
SNOWBANK_ENV_FILE=~/.aws/bedrock.env SNOWBANK_BEDROCK_AUTH=bearer \
  uv run python packages/marketgrid/tools/record_fixtures.py          # full recording
uv run python packages/marketgrid/tools/record_fixtures.py --skip-pass1   # re-record model outputs only
uv run python packages/marketgrid/tools/record_fixtures.py --outputs-only # regenerate outputs (no calls)
```

The product recorder replaces the generic `scripts/record_fixtures.py` because MarketGrid examples
share resources: it stamps one `as_of`, fetches every resource once for all examples (pass 1), then
records model outputs against the final fixtures (pass 2) and regenerates outputs in a fresh
runtime home (pass 3), pruning fixtures no output replays. Model calls are serialised and retried
on Bedrock rate limits. Scenario overlays are derived from the recordings and labelled
`capture_method: synthetic` with the reason. The NVDA example makes one capped paid Glasser run
per full recording (USD 0.0009 each).

## Limitations

- Paper/testnet only by design: no order placement, no wallet, no venue accounts.
- Riverbit is testnet-only and 1024EX testnet mirrors mainnet prices; neither is mainnet evidence.
- Binance futures (funding, mark) are geo-blocked here (HTTP 451); spot comes from the public mirror.
- Kalshi quotes carry no source timestamp; ages use retrieval time.
- 1024EX's index is venue-internal, so 1024EX perps lack an external reference in the snapshot.
- Equity sessions ignore exchange holidays and half days.
- Fees: Kalshi's published taker formula is applied; Polymarket and 1024EX fees are not modelled
  unless given in `fees` (break-evens then equal the quote).
- The lognormal reference is driftless and uses realised (not implied) volatility.
- Agentverse `avg_response_time` is undocumented and often null; it is reported as missing.
- Fixture replays reflect the recording moment; a scenario that changes the strike anchor can ask
  for a resource that was never recorded, which is then reported unavailable, never invented.
- Narrative grounding checks numbers, not every qualitative claim; the structured fields are the
  record.

## Marketplace description and pricing (documentation only — not published)

**MarketGrid — verified multi-venue market snapshots for trading agents.**
Ask in plain English or send structured instruments. MarketGrid pulls perps, spot, oracles and
prediction markets (Riverbit, 1024EX, Kalshi, Polymarket, Binance, OKX, Chainlink) and returns a
snapshot where every number is traceable to its source and timestamp, scored for freshness and
confidence, checked against a robust cross-venue consensus, and explained. It tells you which feeds
are stale or conflicting, whether two event contracts are really the same bet once settlement
source, observation time and averaging are accounted for, exactly what would invalidate the
snapshot, and when the evidence is not good enough to act on. Read-only; no keys or wallet needed.

Suggested pricing: **$0.05 per snapshot** (summary detail), **$0.15 per snapshot** with settlement
interpretation and narrative (standard/full), **$0.01 per re-check** with `compare_to` within 15
minutes; volume tier **$49/month** for 1,500 standard snapshots. Paid upstream data (Glasser equity
quotes) passed through at cost, capped per request.
