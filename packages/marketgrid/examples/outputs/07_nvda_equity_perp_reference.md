# MarketGrid snapshot 🟡 partial
> **Question:** NVDA perps trade on Riverbit testnet and 1024EX. Are they tracking the real NVIDIA share price, and what does funding cost?
As of **2026-12-18T10:34:19Z** · valid until **2026-12-18T10:35:55Z** · data `fixture` · inference `fixture` · request `mar-b1646e67f9544bf88f89`
**Evidence:** Sufficient evidence: 1 requirement(s) met, 3 weak, 0 missing

## Answer
NVDA perps cluster near 135.61 but equity reference is stale and index is self-referential

As of 2026-12-18T10:34:19Z, the mainnet consensus NVDA perp price is 135.61. The 1024ex mainnet mark and index both sit at 135.61 with zero basis to consensus, while the riverbit testnet mark is 135.835 (+16.6 bps from consensus) and its oracle is 136.2 (+43.5 bps). The last equity price from Glasser is 137.770004, but the US equity session was closed at snapshot time, putting it 159.3 bps above the perp consensus. Funding on 1024ex mainnet is 5.475% APR, whereas riverbit testnet shows a sharply negative rate of -210.193% APR. Evidence is flagged as sufficient, but several weaknesses are noted.

The 1024ex index is self-referential—its sole component is '1024_internal'—so it is not an external reference price.

Only one independent mainnet price venue (1024ex) contributes to consensus; riverbit data is testnet-only and marked non-comparable.

The Glasser equity reference is from a closed session, so the 159.3 bps gap to the perp consensus may reflect post-close moves rather than a true mispricing.

Riverbit testnet mark is -26.8 bps from its own oracle, and its perp funding rate (-210.193% APR) diverges drastically from the 1024ex mainnet rate (5.475% APR).

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison

**NVDA — price (USD-equivalent)**: consensus **135.61** (median of 1 fresh mainnet instruments (one value each); dispersion 0.0 bps; tolerance 50 bps)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| riverbit | testnet | mark_price | 135.84 | 16.6 | non_comparable (not counted) | 14s | fixture |
| riverbit | testnet | oracle_price | 136.20 | 43.5 | non_comparable (not counted) | 14s | fixture |
| glasser | mainnet | equity_last_price | 137.77 | 159.3 | non_comparable (not counted) | 24s | fixture |
| 1024ex | mainnet | mark_price | 135.61 | 0.0 | agrees | 15s | fixture |
| 1024ex | mainnet | index_price | 135.61 | 0.0 | agrees (not counted) | 15s | fixture |
| 1024ex | testnet | mark_price | 135.61 | 0.0 | non_comparable (not counted) | 15s | fixture |
| 1024ex | testnet | index_price | 135.61 | 0.0 | non_comparable (not counted) | 15s | fixture |

**NVDA — annualised funding**: consensus **5.47% APR** (median of 1 fresh mainnet venues; tolerance 1000 bps of APR, absolute)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| riverbit | testnet | funding_apr | -210.19% APR | -21,566.8 | non_comparable (not counted) | 14s | fixture |
| 1024ex | mainnet | funding_apr | 5.47% APR | 0.0 | agrees | 15s | fixture |
| 1024ex | testnet | funding_apr | 5.47% APR | 0.0 | non_comparable (not counted) | 14s | fixture |

## Market and issuer data
| source | symbol | field | value | unit | freshness | details |
| --- | --- | --- | --- | --- | --- | --- |
| glasser | NVDA:NASDAQ | day_high | 138.46 | USD | fresh | Google Finance via AnyAPI, paid Glasser run (charge 0.0009 USD). Timestamp is the quote as-of time, not the time of each extreme or previous close. |
| glasser | NVDA:NASDAQ | day_low | 130.35 | USD | fresh | Google Finance via AnyAPI, paid Glasser run (charge 0.0009 USD). Timestamp is the quote as-of time, not the time of each extreme or previous close. |
| glasser | NVDA:NASDAQ | last_price | 137.77 | USD | fresh | Google Finance via AnyAPI, paid Glasser run (charge 0.0009 USD). Timestamp is the quote as-of time, not the time of each extreme or previous close. |
| glasser | NVDA:NASDAQ | previous_close | 123.28 | USD | fresh | Google Finance via AnyAPI, paid Glasser run (charge 0.0009 USD). Timestamp is the quote as-of time, not the time of each extreme or previous close. |

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | NVDA-USD:perp:riverbit-testnet | 16.59 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | NVDA-USDC:perp:1024ex-mainnet | 0 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | NVDA-USDC:perp:1024ex-testnet | 0 | bps | (mark / consensus - 1) * 1e4 |  |
| NVDA consensus price |  | 135.61 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | NVDA-USD:perp:riverbit-testnet | 7,079.98 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 50 bps of mid | NVDA-USD:perp:riverbit-testnet | 38,893.68 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (12x12 levels) reaches only 34.2 bps from mid |
| perp mark premium to the share price | NVDA-USD:perp:riverbit-testnet | -140.45 | bps | (perp mark / equity last price - 1) * 1e4 |  |
| perp mark premium to the share price | NVDA-USDC:perp:1024ex-mainnet | -156.78 | bps | (perp mark / equity last price - 1) * 1e4 |  |
| perp mark premium to the share price | NVDA-USDC:perp:1024ex-testnet | -156.78 | bps | (perp mark / equity last price - 1) * 1e4 |  |
| funding normalised to 8h | NVDA-USD:perp:riverbit-testnet | -0.00192 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | NVDA-USDC:perp:1024ex-mainnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | NVDA-USDC:perp:1024ex-testnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| annualised funding rate | NVDA-USD:perp:riverbit-testnet | -2.1019 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | NVDA-USDC:perp:1024ex-mainnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | NVDA-USDC:perp:1024ex-testnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| Long P&L at Glasser share day high | NVDA-USD:perp:riverbit-testnet | 193.25 | USD | 10000.0 USD × (day_high / mark_price - 1) | fixture · regular session closed · $10,000.00 notional |
| Long P&L at Glasser share day high | NVDA-USDC:perp:1024ex-mainnet | 210.16 | USD | 10000.0 USD × (day_high / mark_price - 1) | fixture · regular session closed · $10,000.00 notional |
| Long P&L at Glasser share day high | NVDA-USDC:perp:1024ex-testnet | 210.16 | USD | 10000.0 USD × (day_high / mark_price - 1) | fixture · regular session closed · $10,000.00 notional |
| Long P&L at Glasser share day low | NVDA-USD:perp:riverbit-testnet | -403.80 | USD | 10000.0 USD × (day_low / mark_price - 1) | fixture · regular session closed · $10,000.00 notional |
| Long P&L at Glasser share day low | NVDA-USDC:perp:1024ex-mainnet | -387.88 | USD | 10000.0 USD × (day_low / mark_price - 1) | fixture · regular session closed · $10,000.00 notional |
| Long P&L at Glasser share day low | NVDA-USDC:perp:1024ex-testnet | -387.88 | USD | 10000.0 USD × (day_low / mark_price - 1) | fixture · regular session closed · $10,000.00 notional |
| mark premium to own index/oracle | NVDA-USD:perp:riverbit-testnet | -26.80 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | NVDA-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | NVDA-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| market buy slippage for 10,000 USD | NVDA-USD:perp:riverbit-testnet | 12.28 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 10,000 USD | NVDA-USD:perp:riverbit-testnet | 13.58 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| bid/ask spread | NVDA-USD:perp:riverbit-testnet | 3.6820 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | NVDA-USDC:perp:1024ex-mainnet | 3.6870 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | NVDA-USDC:perp:1024ex-testnet | 3.6870 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet NVDA-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet NVDA-USDC index has a single component ['1024_internal']; it is not an external reference price
- **info** `non_comparable` NVDA equity reference (glasser) is +159.3 bps from the perp consensus, but the US equity regular session was closed at as_of; the gap includes any move since the last session
- **info** `non_comparable` riverbit testnet mark_price for NVDA is +16.6 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for NVDA is +43.5 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for NVDA is +0.0 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for NVDA is +0.0 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
- **mark_index_divergence** (warning): NVDA-USD:perp:riverbit-testnet mark is -26.8 bps from its own index/oracle
  - possible: directional crowding pushing mark away from index (watch funding)
  - possible: a stale or lagging index component
  - possible: thin book around the mark price
- **perp_vs_share_price_gap** (info): NVDA-USDC:perp:1024ex-mainnet mark is -156.8 bps from the NVDA share price (equity session closed)
  - possible: 24/7 perps price news and futures moves that the closed share market has not traded yet
  - possible: the reference is the last session or extended-hours print, not a live quote
  - possible: funding and positioning on the perp venue

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| NVDA consensus leaves [135.27, 135.95] (±25 bps (no volatility estimate)) | outside | [135.27, 135.95] | 135.61 |  |
| NVDA-USD:perp:riverbit-testnet mark_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.32 | 2026-12-18T10:36:04Z |
| NVDA-USD:quote:glasser-anyapi last_price becomes stale at 2026-12-18T10:35:55Z (tolerance 120s) | age_exceeds | 120.00 | 24.00 | 2026-12-18T10:35:55Z |
| NVDA-USDC:perp:1024ex-mainnet last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.69 | 2026-12-18T10:36:04Z |
| NVDA-USDC:perp:1024ex-testnet last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.63 | 2026-12-18T10:36:04Z |
| NVDA-USDC:perp:1024ex-mainnet funding changes sign (now +0.0548 APR) | < | 0 | 0.0548 |  |

## Evidence verdict
**Sufficient** — Sufficient evidence: 1 requirement(s) met, 3 weak, 0 missing
- ✓ NVDA: 1 fresh mainnet funding rate(s)
- ~ weak: NVDA: only one independent mainnet price venue (1024ex)
- ~ weak: NVDA: the share-price reference is from a closed equity session
- ~ weak: NVDA: only venue-internal index prices (no external oracle or index)

## Instruments
| id | status | resolution | requested by | note |
| --- | --- | --- | --- | --- |
| NVDA-USD:perp:riverbit-testnet | resolved | registry | asset NVDA | NVDA perpetual (Riverbit testnet, max leverage 20x) |
| NVDA-USD:quote:glasser-anyapi | resolved | discovery | asset NVDA | NVDA stock quote via Glasser anyapi/google_finance.quote |
| NVDA-USDC:perp:1024ex-mainnet | resolved | registry | asset NVDA | NVDA-USDC perpetual (1024EX mainnet) |
| NVDA-USDC:perp:1024ex-testnet | resolved | registry | asset NVDA | NVDA-USDC perpetual (1024EX testnet) |
| dataset:glasser:anyapi/google_finance.quote | resolved | discovery | asset NVDA | paid endpoint; maximum charge 0.00126 USD per run (Glasser endpoint search/catalog) |
| dataset:glasser:anyapi/yahoo_finance.quote | resolved | discovery | asset NVDA | paid endpoint; maximum charge 0.00114 USD per run (Glasser endpoint search/catalog) |
| dataset:glasser:dataforseo/v3/serp/google/finance_quote/live/advanced | resolved | discovery | asset NVDA | paid endpoint; maximum charge 0.004 USD per run (Glasser endpoint search/catalog) |

## Sources
| source | resource | status | retrieved | latency | note |
| --- | --- | --- | --- | --- | --- |
| 1024ex | mainnet:perp:funding:NVDA-USDC | fixture | 2026-12-18T10:34:04.533029Z |  |  |
| 1024ex | mainnet:perp:index:NVDA-USDC | fixture | 2026-12-18T10:34:04.439582Z |  |  |
| 1024ex | mainnet:perp:ticker:NVDA-USDC | fixture | 2026-12-18T10:34:04.354734Z |  |  |
| 1024ex | testnet:perp:funding:NVDA-USDC | fixture | 2026-12-18T10:34:04.588812Z |  |  |
| 1024ex | testnet:perp:index:NVDA-USDC | fixture | 2026-12-18T10:34:04.498389Z |  |  |
| 1024ex | testnet:perp:ticker:NVDA-USDC | fixture | 2026-12-18T10:34:04.413889Z |  |  |
| glasser | endpoints:inspect:anyapi/google_finance.quote | fixture | 2026-12-18T10:34:05.019110Z |  |  |
| glasser | endpoints:search:stock-quote | fixture | 2026-12-18T10:34:04.917773Z |  |  |
| glasser | run:anyapi/google_finance.quote:NVDA:NASDAQ | fixture | 2026-12-18T10:34:06.432235Z |  |  |
| riverbit | testnet:l2Book:NVDA | fixture | 2026-12-18T10:34:05.315003Z |  |  |
| riverbit | testnet:metaAndAssetCtxs | fixture | 2026-12-18T10:34:04.677541Z |  |  |

## Notices
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T10:34:04.354734Z … 2026-12-18T10:34:06.432235Z; nothing here is live
- ℹ️ **glasser_paid_runs_disabled**: NVDA: Glasser quote endpoints ['anyapi/yahoo_finance.quote', 'anyapi/google_finance.quote', 'dataforseo/v3/serp/google/finance_quote/live/advanced'] need a paid run; runs are disabled (SNOWBANK_GLASSER_ALLOW_RUNS != 1), so any Glasser price shown comes from a recorded run
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus

## Provenance
- `obs:NVDA-USD:perp:riverbit-testnet:best_ask` = 135.8300 USD (testnet collateral) · fresh (14s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"NVDA","type":"l2Book"} · source ts 2026-12-18T10:34:04.694000Z · retrieved 2026-12-18T10:34:05.315003Z · fixture riverbit/testnet_l2Book_NVDA.json · raw `levels[1][0].px`=135.83
- `obs:NVDA-USD:perp:riverbit-testnet:best_bid` = 135.7800 USD (testnet collateral) · fresh (14s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"NVDA","type":"l2Book"} · source ts 2026-12-18T10:34:04.694000Z · retrieved 2026-12-18T10:34:05.315003Z · fixture riverbit/testnet_l2Book_NVDA.json · raw `levels[0][0].px`=135.78
- `obs:NVDA-USD:perp:riverbit-testnet:funding_rate` = -0.00024 rate per 1.0h interval · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].funding`=-0.00023994617739597735
- `obs:NVDA-USD:perp:riverbit-testnet:mark_price` = 135.8350 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].markPx`=135.835
- `obs:NVDA-USD:perp:riverbit-testnet:mid_price` = 135.8050 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].midPx`=135.805
- `obs:NVDA-USD:perp:riverbit-testnet:open_interest` = 479.8510 NVDA (contracts) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].openInterest`=479.851
- `obs:NVDA-USD:perp:riverbit-testnet:oracle_price` = 136.2000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].oraclePx`=136.200
- `obs:NVDA-USD:quote:glasser-anyapi:day_high` = 138.4600 USD · fresh (24s) · conf 0.80 · glasser [FIXTURE] · https://api.glasser.ai/v1/runs · source ts 2026-12-18T10:33:55Z · retrieved 2026-12-18T10:34:06.432235Z · fixture glasser/run_anyapi_google_finance.quote_NVDA_NASDAQ.json · raw `output.output.data.items[0].dayHigh`=138.46
- `obs:NVDA-USD:quote:glasser-anyapi:day_low` = 130.3500 USD · fresh (24s) · conf 0.80 · glasser [FIXTURE] · https://api.glasser.ai/v1/runs · source ts 2026-12-18T10:33:55Z · retrieved 2026-12-18T10:34:06.432235Z · fixture glasser/run_anyapi_google_finance.quote_NVDA_NASDAQ.json · raw `output.output.data.items[0].dayLow`=130.35
- `obs:NVDA-USD:quote:glasser-anyapi:last_price` = 137.7700 USD · fresh (24s) · conf 0.80 · glasser [FIXTURE] · https://api.glasser.ai/v1/runs · source ts 2026-12-18T10:33:55Z · retrieved 2026-12-18T10:34:06.432235Z · fixture glasser/run_anyapi_google_finance.quote_NVDA_NASDAQ.json · raw `output.output.data.items[0].price`=137.770004
- `obs:NVDA-USD:quote:glasser-anyapi:previous_close` = 123.2800 USD · fresh (24s) · conf 0.80 · glasser [FIXTURE] · https://api.glasser.ai/v1/runs · source ts 2026-12-18T10:33:55Z · retrieved 2026-12-18T10:34:06.432235Z · fixture glasser/run_anyapi_google_finance.quote_NVDA_NASDAQ.json · raw `output.output.data.items[0].previousClose`=123.279999
- `obs:NVDA-USDC:perp:1024ex-mainnet:best_ask` = 135.6300 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.310000Z · retrieved 2026-12-18T10:34:04.354734Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.ask`=135.63
- `obs:NVDA-USDC:perp:1024ex-mainnet:best_bid` = 135.5800 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.310000Z · retrieved 2026-12-18T10:34:04.354734Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.bid`=135.58
- `obs:NVDA-USDC:perp:1024ex-mainnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/funding-rate · source ts 2026-12-18T10:34:04.490000Z · retrieved 2026-12-18T10:34:04.533029Z · fixture 1024ex/mainnet_perp_funding_NVDA-USDC.json · raw `data.fundingRate`=0.00005
- `obs:NVDA-USDC:perp:1024ex-mainnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/funding-rate · source ts 2026-12-18T10:34:04.490000Z · retrieved 2026-12-18T10:34:04.533029Z · fixture 1024ex/mainnet_perp_funding_NVDA-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:NVDA-USDC:perp:1024ex-mainnet:index_price` = 135.6100 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.310000Z · retrieved 2026-12-18T10:34:04.354734Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.indexPrice`=135.61
- `obs:NVDA-USDC:perp:1024ex-mainnet:last_price` = 133.1500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.310000Z · retrieved 2026-12-18T10:34:04.354734Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.lastPrice`=133.15
- `obs:NVDA-USDC:perp:1024ex-mainnet:mark_price` = 135.6100 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.310000Z · retrieved 2026-12-18T10:34:04.354734Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.markPrice`=135.61
- `obs:NVDA-USDC:perp:1024ex-mainnet:open_interest` = 12.5170 NVDA (base) · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.310000Z · retrieved 2026-12-18T10:34:04.354734Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.openInterest`=12.517004
- `obs:NVDA-USDC:perp:1024ex-testnet:best_ask` = 135.6300 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.369000Z · retrieved 2026-12-18T10:34:04.413889Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.ask`=135.63
- `obs:NVDA-USDC:perp:1024ex-testnet:best_bid` = 135.5800 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.369000Z · retrieved 2026-12-18T10:34:04.413889Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.bid`=135.58
- `obs:NVDA-USDC:perp:1024ex-testnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (14s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/funding-rate · source ts 2026-12-18T10:34:04.544000Z · retrieved 2026-12-18T10:34:04.588812Z · fixture 1024ex/testnet_perp_funding_NVDA-USDC.json · raw `data.fundingRate`=0.00005
- `obs:NVDA-USDC:perp:1024ex-testnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (14s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/funding-rate · source ts 2026-12-18T10:34:04.544000Z · retrieved 2026-12-18T10:34:04.588812Z · fixture 1024ex/testnet_perp_funding_NVDA-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:NVDA-USDC:perp:1024ex-testnet:index_price` = 135.6100 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.369000Z · retrieved 2026-12-18T10:34:04.413889Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.indexPrice`=135.61
- `obs:NVDA-USDC:perp:1024ex-testnet:last_price` = 135.7500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.369000Z · retrieved 2026-12-18T10:34:04.413889Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.lastPrice`=135.75
- `obs:NVDA-USDC:perp:1024ex-testnet:mark_price` = 135.6100 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.369000Z · retrieved 2026-12-18T10:34:04.413889Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.markPrice`=135.61
- `obs:NVDA-USDC:perp:1024ex-testnet:open_interest` = 0 NVDA (base) · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:34:04.369000Z · retrieved 2026-12-18T10:34:04.413889Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.openInterest`=0.00

## Run metadata
- Request `mar-b1646e67f9544bf88f89` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:34:19Z · started 2026-12-18T20:16:12.131391Z · 6 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=2)
- Code `76f435b2f3eb-dirty` · config `53805c85f4dfe789` · input sha256 `429ef78ca8523653…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:32:49.975343Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:35:20.180700Z
