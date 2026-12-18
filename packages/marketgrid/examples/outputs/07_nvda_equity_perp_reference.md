# MarketGrid snapshot 🟡 partial
> **Question:** NVDA perps trade on Riverbit testnet and 1024EX. Are they tracking the real NVIDIA share price, and what does funding cost?
As of **2026-12-18T10:07:35Z** · valid until **2026-12-18T10:08:47Z** · data `fixture` · inference `fixture` · request `mar-d32e41d3d7ba4a53816e`
**Evidence:** Sufficient evidence: 1 requirement(s) met, 3 weak, 0 missing

## Answer
NVDA perp consensus at 135.4 on thin mainnet evidence; equity reference 137.77 but session closed

As of 2026-12-18T10:07:35Z, the NVDA perpetual cross-venue consensus price is 135.4 USD, anchored solely by 1024ex mainnet where mark and index both read 135.4. The Riverbit testnet mark sits at 135.65 (+18.5 bps from consensus) with its own oracle at 136.035 (+46.9 bps). The last equity reference from Glasser is 137.77, but the US equity regular session was closed at snapshot time, putting it 175.0 bps above the perp consensus. Funding on 1024ex (mainnet and testnet) is 5.475% APR, while Riverbit testnet shows an extreme −208.569% APR. Two anomalies are flagged: Riverbit testnet mark is −28.3 bps from its own oracle, and the 1024ex mainnet mark is −172.0 bps from the closed-session share price.

Only one independent mainnet price venue (1024ex) supports the consensus; its index is self-referential with a single internal component, not an external reference price.

The Glasser equity last price of 137.77 is from a closed session, so the gap versus perp prices may reflect after-hours movement rather than a true mispricing.

All Riverbit and 1024ex testnet entries are flagged non_comparable—testnet prices are not mainnet evidence.

Riverbit testnet funding at −208.569% APR is a massive outlier versus the 5.475% APR consensus and should not be treated as representative of mainnet conditions.

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison

**NVDA — price (USD-equivalent)**: consensus **135.40** (median of 1 fresh mainnet instruments (one value each); dispersion 0.0 bps; tolerance 50 bps)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| riverbit | testnet | mark_price | 135.65 | 18.5 | non_comparable (not counted) | 29s | fixture |
| riverbit | testnet | oracle_price | 136.03 | 46.9 | non_comparable (not counted) | 29s | fixture |
| glasser | mainnet | equity_last_price | 137.77 | 175.0 | non_comparable (not counted) | 48s | fixture |
| 1024ex | mainnet | mark_price | 135.40 | 0.0 | agrees | 30s | fixture |
| 1024ex | mainnet | index_price | 135.40 | 0.0 | agrees (not counted) | 30s | fixture |
| 1024ex | testnet | mark_price | 135.40 | 0.0 | non_comparable (not counted) | 30s | fixture |
| 1024ex | testnet | index_price | 135.40 | 0.0 | non_comparable (not counted) | 30s | fixture |

**NVDA — annualised funding**: consensus **5.47% APR** (median of 1 fresh mainnet venues; tolerance 1000 bps of APR, absolute)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| riverbit | testnet | funding_apr | -208.57% APR | -21,404.5 | non_comparable (not counted) | 29s | fixture |
| 1024ex | mainnet | funding_apr | 5.47% APR | 0.0 | agrees | 29s | fixture |
| 1024ex | testnet | funding_apr | 5.47% APR | 0.0 | non_comparable (not counted) | 29s | fixture |

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | NVDA-USD:perp:riverbit-testnet | 18.46 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | NVDA-USDC:perp:1024ex-mainnet | 0 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | NVDA-USDC:perp:1024ex-testnet | 0 | bps | (mark / consensus - 1) * 1e4 |  |
| NVDA consensus price |  | 135.40 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | NVDA-USD:perp:riverbit-testnet | 7,287.32 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 50 bps of mid | NVDA-USD:perp:riverbit-testnet | 39,754.70 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (12x12 levels) reaches only 35.0 bps from mid |
| perp mark premium to the share price | NVDA-USD:perp:riverbit-testnet | -153.88 | bps | (perp mark / equity last price - 1) * 1e4 |  |
| perp mark premium to the share price | NVDA-USDC:perp:1024ex-mainnet | -172.03 | bps | (perp mark / equity last price - 1) * 1e4 |  |
| perp mark premium to the share price | NVDA-USDC:perp:1024ex-testnet | -172.03 | bps | (perp mark / equity last price - 1) * 1e4 |  |
| funding normalised to 8h | NVDA-USD:perp:riverbit-testnet | -0.0019 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | NVDA-USDC:perp:1024ex-mainnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | NVDA-USDC:perp:1024ex-testnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| annualised funding rate | NVDA-USD:perp:riverbit-testnet | -2.0857 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | NVDA-USDC:perp:1024ex-mainnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | NVDA-USDC:perp:1024ex-testnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| mark premium to own index/oracle | NVDA-USD:perp:riverbit-testnet | -28.30 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | NVDA-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | NVDA-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| market buy slippage for 10,000 USD | NVDA-USD:perp:riverbit-testnet | 11.87 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 10,000 USD | NVDA-USD:perp:riverbit-testnet | 13.64 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| bid/ask spread | NVDA-USD:perp:riverbit-testnet | 3.6860 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | NVDA-USDC:perp:1024ex-mainnet | 7.3840 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | NVDA-USDC:perp:1024ex-testnet | 7.3840 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet NVDA-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet NVDA-USDC index has a single component ['1024_internal']; it is not an external reference price
- **info** `non_comparable` NVDA equity reference (glasser) is +175.0 bps from the perp consensus, but the US equity regular session was closed at as_of; the gap includes any move since the last session
- **info** `non_comparable` riverbit testnet mark_price for NVDA is +18.5 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for NVDA is +46.9 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for NVDA is +0.0 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for NVDA is +0.0 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
- **mark_index_divergence** (warning): NVDA-USD:perp:riverbit-testnet mark is -28.3 bps from its own index/oracle
  - possible: directional crowding pushing mark away from index (watch funding)
  - possible: a stale or lagging index component
  - possible: thin book around the mark price
- **perp_vs_share_price_gap** (info): NVDA-USDC:perp:1024ex-mainnet mark is -172.0 bps from the NVDA share price (equity session closed)
  - possible: 24/7 perps price news and futures moves that the closed share market has not traded yet
  - possible: the reference is the last session or extended-hours print, not a live quote
  - possible: funding and positioning on the perp venue

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| NVDA consensus leaves [135.06, 135.74] (±25 bps (no volatility estimate)) | outside | [135.06, 135.74] | 135.40 |  |
| NVDA-USD:perp:riverbit-testnet mark_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.26 | 2026-12-18T10:09:05Z |
| NVDA-USD:quote:glasser-anyapi last_price becomes stale at 2026-12-18T10:08:47Z (tolerance 120s) | age_exceeds | 120.00 | 48.00 | 2026-12-18T10:08:47Z |
| NVDA-USDC:perp:1024ex-mainnet last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.68 | 2026-12-18T10:09:05Z |
| NVDA-USDC:perp:1024ex-testnet last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.64 | 2026-12-18T10:09:05Z |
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
| 1024ex | mainnet:perp:funding:NVDA-USDC | fixture | 2026-12-18T10:07:05.652202Z |  |  |
| 1024ex | mainnet:perp:index:NVDA-USDC | fixture | 2026-12-18T10:07:05.448355Z |  |  |
| 1024ex | mainnet:perp:ticker:NVDA-USDC | fixture | 2026-12-18T10:07:05.367731Z |  |  |
| 1024ex | testnet:perp:funding:NVDA-USDC | fixture | 2026-12-18T10:07:05.747107Z |  |  |
| 1024ex | testnet:perp:index:NVDA-USDC | fixture | 2026-12-18T10:07:05.645695Z |  |  |
| 1024ex | testnet:perp:ticker:NVDA-USDC | fixture | 2026-12-18T10:07:05.411283Z |  |  |
| glasser | endpoints:inspect:anyapi/google_finance.quote | fixture | 2026-12-18T10:07:05.653647Z |  |  |
| glasser | endpoints:search:stock-quote | fixture | 2026-12-18T10:07:05.439820Z |  |  |
| glasser | run:anyapi/google_finance.quote:NVDA:NASDAQ | fixture | 2026-12-18T10:07:07.282847Z |  |  |
| riverbit | testnet:l2Book:NVDA | fixture | 2026-12-18T10:07:06.359038Z |  |  |
| riverbit | testnet:metaAndAssetCtxs | fixture | 2026-12-18T10:07:05.744035Z |  |  |

## Notices
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T10:07:05.367731Z … 2026-12-18T10:07:07.282847Z; nothing here is live
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus
- ℹ️ **glasser_paid_runs_disabled**: NVDA: Glasser quote endpoints ['anyapi/yahoo_finance.quote', 'anyapi/google_finance.quote', 'dataforseo/v3/serp/google/finance_quote/live/advanced'] need a paid run; runs are disabled (SNOWBANK_GLASSER_ALLOW_RUNS != 1), so any Glasser price shown comes from a recorded run

## Provenance
- `obs:NVDA-USD:perp:riverbit-testnet:best_ask` = 135.6800 USD (testnet collateral) · fresh (29s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"NVDA","type":"l2Book"} · source ts 2026-12-18T10:07:05.868000Z · retrieved 2026-12-18T10:07:06.359038Z · fixture riverbit/testnet_l2Book_NVDA.json · raw `levels[1][0].px`=135.68
- `obs:NVDA-USD:perp:riverbit-testnet:best_bid` = 135.6300 USD (testnet collateral) · fresh (29s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"NVDA","type":"l2Book"} · source ts 2026-12-18T10:07:05.868000Z · retrieved 2026-12-18T10:07:06.359038Z · fixture riverbit/testnet_l2Book_NVDA.json · raw `levels[0][0].px`=135.63
- `obs:NVDA-USD:perp:riverbit-testnet:funding_rate` = -0.000238 rate per 1.0h interval · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].funding`=-0.0002380929949510751
- `obs:NVDA-USD:perp:riverbit-testnet:mark_price` = 135.6500 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].markPx`=135.650
- `obs:NVDA-USD:perp:riverbit-testnet:mid_price` = 135.6450 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].midPx`=135.645
- `obs:NVDA-USD:perp:riverbit-testnet:open_interest` = 471.0650 NVDA (contracts) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].openInterest`=471.065
- `obs:NVDA-USD:perp:riverbit-testnet:oracle_price` = 136.0350 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][5].oraclePx`=136.035
- `obs:NVDA-USD:quote:glasser-anyapi:last_price` = 137.7700 USD · fresh (48s) · conf 0.80 · glasser [FIXTURE] · https://api.glasser.ai/v1/runs · source ts 2026-12-18T10:06:47Z · retrieved 2026-12-18T10:07:07.282847Z · fixture glasser/run_anyapi_google_finance.quote_NVDA_NASDAQ.json · raw `output.output.data.items[0].price`=137.77
- `obs:NVDA-USDC:perp:1024ex-mainnet:best_ask` = 135.4700 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.320000Z · retrieved 2026-12-18T10:07:05.367731Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.ask`=135.47
- `obs:NVDA-USDC:perp:1024ex-mainnet:best_bid` = 135.3700 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.320000Z · retrieved 2026-12-18T10:07:05.367731Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.bid`=135.37
- `obs:NVDA-USDC:perp:1024ex-mainnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (29s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/funding-rate · source ts 2026-12-18T10:07:05.502000Z · retrieved 2026-12-18T10:07:05.652202Z · fixture 1024ex/mainnet_perp_funding_NVDA-USDC.json · raw `data.fundingRate`=0.00005
- `obs:NVDA-USDC:perp:1024ex-mainnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (29s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/funding-rate · source ts 2026-12-18T10:07:05.502000Z · retrieved 2026-12-18T10:07:05.652202Z · fixture 1024ex/mainnet_perp_funding_NVDA-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:NVDA-USDC:perp:1024ex-mainnet:index_price` = 135.4000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.320000Z · retrieved 2026-12-18T10:07:05.367731Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.indexPrice`=135.4
- `obs:NVDA-USDC:perp:1024ex-mainnet:last_price` = 133.1500 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.320000Z · retrieved 2026-12-18T10:07:05.367731Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.lastPrice`=133.15
- `obs:NVDA-USDC:perp:1024ex-mainnet:mark_price` = 135.4000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.320000Z · retrieved 2026-12-18T10:07:05.367731Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.markPrice`=135.4
- `obs:NVDA-USDC:perp:1024ex-mainnet:open_interest` = 12.5170 NVDA (base) · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.320000Z · retrieved 2026-12-18T10:07:05.367731Z · fixture 1024ex/mainnet_perp_ticker_NVDA-USDC.json · raw `data.openInterest`=12.517004
- `obs:NVDA-USDC:perp:1024ex-testnet:best_ask` = 135.4700 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.411283Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.ask`=135.47
- `obs:NVDA-USDC:perp:1024ex-testnet:best_bid` = 135.3700 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.411283Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.bid`=135.37
- `obs:NVDA-USDC:perp:1024ex-testnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (29s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/funding-rate · source ts 2026-12-18T10:07:05.698000Z · retrieved 2026-12-18T10:07:05.747107Z · fixture 1024ex/testnet_perp_funding_NVDA-USDC.json · raw `data.fundingRate`=0.00005
- `obs:NVDA-USDC:perp:1024ex-testnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (29s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/funding-rate · source ts 2026-12-18T10:07:05.698000Z · retrieved 2026-12-18T10:07:05.747107Z · fixture 1024ex/testnet_perp_funding_NVDA-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:NVDA-USDC:perp:1024ex-testnet:index_price` = 135.4000 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.411283Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.indexPrice`=135.4
- `obs:NVDA-USDC:perp:1024ex-testnet:last_price` = 135.5700 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.411283Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.lastPrice`=135.57
- `obs:NVDA-USDC:perp:1024ex-testnet:mark_price` = 135.4000 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.411283Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.markPrice`=135.4
- `obs:NVDA-USDC:perp:1024ex-testnet:open_interest` = 0 NVDA (base) · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/NVDA-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.411283Z · fixture 1024ex/testnet_perp_ticker_NVDA-USDC.json · raw `data.openInterest`=0.00

## Run metadata
- Request `mar-d32e41d3d7ba4a53816e` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:07:35Z · started 2026-12-18T10:26:16.401166Z · 5 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=2)
- Code `b87d2ffc0079-dirty` · config `502be25d844af9e2` · input sha256 `179137f22447e3da…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:06:01.235371Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:23:30.010665Z
