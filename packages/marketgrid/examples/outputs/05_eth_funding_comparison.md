# MarketGrid snapshot 🟡 partial
> **Question:** Where is ETH perpetual funding richest right now, normalised to the same interval, and is the testnet funding usable as evidence?
As of **2026-12-18T10:34:19Z** · valid until **2026-12-18T10:36:03Z** · data `fixture` · inference `fixture` · request `mar-b2fcca3ddbbd4efbbf1f`
**Evidence:** Sufficient evidence: 2 requirement(s) met, 0 weak, 0 missing

## Answer
ETH funding diverges across mainnet venues; testnet rates are not usable as mainnet evidence

As of 2026-12-18T10:34:19Z, the ETH price consensus across mainnet venues sits at 1425.11 USD with a dispersion of 17.09 bps. Mainnet annualised funding rates disagree sharply: 1024ex shows 5.475% APR while OKX shows -4.21% APR, an opposite-sign divergence flagged as an anomaly. Testnet funding on Riverbit (10.95% APR) and 1024ex testnet (5.475% APR) are marked non_comparable and cannot serve as mainnet evidence. The Chainlink oracle on mainnet reads 1422.76, deviating -16.5 bps from consensus and is 2312 seconds since its last update. The 1024ex index is flagged as self-referential, sourced only from an internal component rather than external price feeds. Evidence is marked sufficient, though Binance Futures data is unavailable.

ETH funding has opposite signs on mainnet: 1024ex at 5.475% APR vs OKX at -4.21% APR, flagged as a funding_divergence anomaly.

1024ex mainnet and testnet ETH-USDC indices are self-referential, using only a single internal component ('1024_internal'), so they do not represent an independent external reference price.

All testnet entries (Riverbit, 1024ex testnet) are marked non_comparable and cannot be used as mainnet evidence for either price or funding.

Binance Futures data is listed as unavailable, limiting the cross-venue funding comparison.

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison

**ETH — price (USD-equivalent)**: consensus **1,425.11** (median of 5 fresh mainnet instruments (one value each); dispersion 17.1 bps; tolerance 50 bps)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| chainlink | mainnet | oracle_price | 1,422.76 | -16.5 | agrees | 39m | fixture |
| riverbit | testnet | mark_price | 1,424.47 | -4.5 | non_comparable (not counted) | 14s | fixture |
| riverbit | testnet | oracle_price | 1,425.04 | -0.5 | non_comparable (not counted) | 14s | fixture |
| 1024ex | mainnet | mark_price | 1,425.19 | 0.6 | agrees | 15s | fixture |
| 1024ex | mainnet | index_price | 1,425.19 | 0.6 | agrees (not counted) | 15s | fixture |
| 1024ex | testnet | mark_price | 1,425.19 | 0.6 | non_comparable (not counted) | 15s | fixture |
| 1024ex | testnet | index_price | 1,425.19 | 0.6 | non_comparable (not counted) | 15s | fixture |
| okx | mainnet | index_price | 1,425.11 | 0.0 | agrees | 16s | fixture |
| okx | mainnet | mark_price | 1,424.40 | -5.0 | agrees | 15s | fixture |
| binance | mainnet | book_mid | 1,425.18 | 0.5 | agrees | 14s | fixture |

**ETH — annualised funding**: consensus **0.63% APR** (median of 2 fresh mainnet venues; tolerance 1000 bps of APR, absolute)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| riverbit | testnet | funding_apr | 10.95% APR | 1,031.7 | non_comparable (not counted) | 14s | fixture |
| 1024ex | mainnet | funding_apr | 5.47% APR | 484.2 | agrees | 15s | fixture |
| 1024ex | testnet | funding_apr | 5.47% APR | 484.2 | non_comparable (not counted) | 14s | fixture |
| okx | mainnet | funding_apr | -4.21% APR | -484.2 | agrees | 68s | fixture |

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | ETH-USD:perp:riverbit-testnet | -4.4910 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | ETH-USDC:perp:1024ex-mainnet | 0.5960 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | ETH-USDC:perp:1024ex-testnet | 0.5960 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | ETH-USDT:perp:okx | -4.9820 | bps | (mark / consensus - 1) * 1e4 |  |
| ETH consensus price |  | 1,425.11 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | ETH-USD:perp:riverbit-testnet | 81,605.25 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 50 bps of mid | ETH-USD:perp:riverbit-testnet | 124,568.45 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) |  |
| funding normalised to 8h | ETH-USD:perp:riverbit-testnet | 0.0001 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | ETH-USDC:perp:1024ex-mainnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | ETH-USDC:perp:1024ex-testnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | ETH-USDT:perp:okx | -3.84e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| annualised funding rate | ETH-USD:perp:riverbit-testnet | 0.1095 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | ETH-USDC:perp:1024ex-mainnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | ETH-USDC:perp:1024ex-testnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | ETH-USDT:perp:okx | -0.0421 | fraction per year | rate * (8760 / interval_hours) |  |
| seconds since last oracle update | ETH-USD:oracle:chainlink-ethereum | 2,312.00 | seconds | as_of - updatedAt |  |
| oracle deviation from consensus | ETH-USD:oracle:chainlink-ethereum | -16.49 | bps | (oracle / consensus - 1) * 1e4 |  |
| mark premium to own index/oracle | ETH-USD:perp:riverbit-testnet | -4.0000 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | ETH-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | ETH-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| market buy slippage for 10,000 USD | ETH-USD:perp:riverbit-testnet | 2.4850 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 10,000 USD | ETH-USD:perp:riverbit-testnet | 2.1380 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| bid/ask spread | ETH-USD:perp:riverbit-testnet | 2.1060 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | ETH-USDC:perp:1024ex-mainnet | 3.5090 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | ETH-USDC:perp:1024ex-testnet | 4.3500 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | ETH-USDT:perp:okx | 0.0700 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | ETH-USDT:spot:binance | 0.0700 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet ETH-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet ETH-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `unavailable_source` binance-futures premiumIndex:ETHUSDT unavailable: no fixture recorded for this resource (data mode: fixture)
- **info** `non_comparable` riverbit testnet mark_price for ETH is -4.5 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for ETH is -0.5 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for ETH is +0.6 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for ETH is +0.6 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
- **funding_divergence** (warning): ETH funding disagrees across mainnet venues (opposite signs)
  - possible: different funding formulas, caps and intervals
  - possible: venue-specific positioning and leverage
  - possible: rates sampled at different points of their funding periods

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| ETH consensus leaves [1,421.55, 1,428.67] (±25 bps (no volatility estimate)) | outside | [1,421.55, 1,428.67] | 1,425.11 |  |
| ETH-USD:oracle:chainlink-ethereum oracle_price becomes stale at 2026-12-18T11:00:47Z (tolerance 3900s) | age_exceeds | 3,900.00 | 2,312.00 | 2026-12-18T11:00:47Z |
| ETH-USD:perp:riverbit-testnet mark_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.32 | 2026-12-18T10:36:04Z |
| ETH-USDC:perp:1024ex-mainnet last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.68 | 2026-12-18T10:36:04Z |
| ETH-USDC:perp:1024ex-testnet last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.65 | 2026-12-18T10:36:04Z |
| ETH-USDT:index:okx index_price becomes stale at 2026-12-18T11:39:03Z (tolerance 3900s) | age_exceeds | 3,900.00 | 15.66 | 2026-12-18T11:39:03Z |
| ETH-USDT:perp:okx last_price becomes stale at 2026-12-18T10:36:03Z (tolerance 120s) | age_exceeds | 120.00 | 15.54 | 2026-12-18T10:36:03Z |
| ETH-USDT:spot:binance last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.99 | 2026-12-18T10:36:04Z |
| ETH-USDC:perp:1024ex-mainnet funding changes sign (now +0.0548 APR) | < | 0 | 0.0548 |  |
| ETH-USDT:perp:okx funding changes sign (now -0.0421 APR) | > | 0 | -0.0421 |  |

## Evidence verdict
**Sufficient** — Sufficient evidence: 2 requirement(s) met, 0 weak, 0 missing
- ✓ ETH: 5 agreeing mainnet prices across 4 venues
- ✓ ETH: 2 fresh mainnet funding rate(s)

## Instruments
| id | status | resolution | requested by | note |
| --- | --- | --- | --- | --- |
| ETH-USD:oracle:chainlink-ethereum | resolved | registry | asset ETH | Chainlink ETH / USD (Ethereum mainnet, 0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419) |
| ETH-USD:perp:riverbit-testnet | resolved | registry | asset ETH | ETH perpetual (Riverbit testnet, max leverage 25x) |
| ETH-USDC:perp:1024ex-mainnet | resolved | registry | asset ETH | ETH-USDC perpetual (1024EX mainnet) |
| ETH-USDC:perp:1024ex-testnet | resolved | registry | asset ETH | ETH-USDC perpetual (1024EX testnet) |
| ETH-USDT:index:okx | resolved | registry | asset ETH | ETH-USDT index (OKX) |
| ETH-USDT:perp:binance | unavailable | registry | asset ETH | no fixture recorded for this resource (data mode: fixture); fapi.binance.com returned HTTP 451 (location restriction) when verified on 2026-12-18, so Binance funding is unavailable from this deployment |
| ETH-USDT:perp:okx | resolved | registry | asset ETH | ETH-USDT-SWAP perpetual swap (OKX) |
| ETH-USDT:spot:binance | resolved | registry | asset ETH | ETHUSDT spot (Binance, via data-api.binance.vision) |

## Sources
| source | resource | status | retrieved | latency | note |
| --- | --- | --- | --- | --- | --- |
| 1024ex | mainnet:perp:funding:ETH-USDC | fixture | 2026-12-18T10:34:04.543331Z |  |  |
| 1024ex | mainnet:perp:index:ETH-USDC | fixture | 2026-12-18T10:34:04.449149Z |  |  |
| 1024ex | mainnet:perp:ticker:ETH-USDC | fixture | 2026-12-18T10:34:04.364852Z |  |  |
| 1024ex | testnet:perp:funding:ETH-USDC | fixture | 2026-12-18T10:34:04.582153Z |  |  |
| 1024ex | testnet:perp:index:ETH-USDC | fixture | 2026-12-18T10:34:04.492548Z |  |  |
| 1024ex | testnet:perp:ticker:ETH-USDC | fixture | 2026-12-18T10:34:04.399250Z |  |  |
| binance | spot:24hr:ETHUSDT | fixture | 2026-12-18T10:34:04.665560Z |  |  |
| binance | spot:bookTicker:ETHUSDT | fixture | 2026-12-18T10:34:04.795358Z |  |  |
| binance-futures | premiumIndex:ETHUSDT | unavailable | n/a |  | no fixture recorded for this resource (data mode: fixture) |
| chainlink | ethereum:0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419:decimals | fixture | 2026-12-18T10:34:04.379365Z |  |  |
| chainlink | ethereum:0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419:description | fixture | 2026-12-18T10:34:04.259676Z |  |  |
| chainlink | ethereum:0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419:latestRoundData | fixture | 2026-12-18T10:34:04.490866Z |  |  |
| okx | funding:ETH-USDT-SWAP | fixture | 2026-12-18T10:34:04.560569Z |  |  |
| okx | index:ETH-USDT | fixture | 2026-12-18T10:34:04.780435Z |  |  |
| okx | mark:ETH-USDT-SWAP | fixture | 2026-12-18T10:34:04.413580Z |  |  |
| okx | ticker:ETH-USDT-SWAP | fixture | 2026-12-18T10:34:04.263084Z |  |  |
| riverbit | testnet:l2Book:ETH | fixture | 2026-12-18T10:34:05.326977Z |  |  |
| riverbit | testnet:metaAndAssetCtxs | fixture | 2026-12-18T10:34:04.677541Z |  |  |

## Notices
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T10:34:04.259676Z … 2026-12-18T10:34:05.326977Z; nothing here is live
- ℹ️ **intent_note**: 'is the testnet funding usable as evidence' is answered by per-value confidence, stale/conflict/non-comparable flags and the evidence verdict
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus

## Provenance
- `obs:ETH-USD:oracle:chainlink-ethereum:oracle_price` = 1,422.7600 USD · fresh (39m) · conf 0.80 · chainlink [FIXTURE] · POST https://ethereum-rpc.publicnode.com {"id":1,"jsonrpc":"2.0","method":"eth_call","params":[{"data":"0xfeaf968c","to":"0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419"},"latest"]} · source ts 2026-12-18T09:55:47Z · retrieved 2026-12-18T10:34:04.490866Z · fixture chainlink/ethereum_0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419_latestRoundData.json · raw `latestRoundData.answer`=142276000000
- `obs:ETH-USD:perp:riverbit-testnet:best_ask` = 1,424.8000 USD (testnet collateral) · fresh (14s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"ETH","type":"l2Book"} · source ts 2026-12-18T10:34:04.694000Z · retrieved 2026-12-18T10:34:05.326977Z · fixture riverbit/testnet_l2Book_ETH.json · raw `levels[1][0].px`=1424.8
- `obs:ETH-USD:perp:riverbit-testnet:best_bid` = 1,424.5000 USD (testnet collateral) · fresh (14s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"ETH","type":"l2Book"} · source ts 2026-12-18T10:34:04.694000Z · retrieved 2026-12-18T10:34:05.326977Z · fixture riverbit/testnet_l2Book_ETH.json · raw `levels[0][0].px`=1424.5
- `obs:ETH-USD:perp:riverbit-testnet:funding_rate` = 1.25e-05 rate per 1.0h interval · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].funding`=0.0000125
- `obs:ETH-USD:perp:riverbit-testnet:mark_price` = 1,424.4700 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].markPx`=1424.47
- `obs:ETH-USD:perp:riverbit-testnet:mid_price` = 1,424.6500 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].midPx`=1424.65
- `obs:ETH-USD:perp:riverbit-testnet:open_interest` = 1,136.1229 ETH (contracts) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].openInterest`=1136.1229
- `obs:ETH-USD:perp:riverbit-testnet:oracle_price` = 1,425.0400 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].oraclePx`=1425.04
- `obs:ETH-USD:perp:riverbit-testnet:volume_24h_notional` = 4,111,977.6286 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].dayNtlVlm`=4111977.62863
- `obs:ETH-USDC:perp:1024ex-mainnet:best_ask` = 1,425.3000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.321000Z · retrieved 2026-12-18T10:34:04.364852Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.ask`=1425.3
- `obs:ETH-USDC:perp:1024ex-mainnet:best_bid` = 1,424.8000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.321000Z · retrieved 2026-12-18T10:34:04.364852Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.bid`=1424.8
- `obs:ETH-USDC:perp:1024ex-mainnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/funding-rate · source ts 2026-12-18T10:34:04.498000Z · retrieved 2026-12-18T10:34:04.543331Z · fixture 1024ex/mainnet_perp_funding_ETH-USDC.json · raw `data.fundingRate`=0.00005
- `obs:ETH-USDC:perp:1024ex-mainnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/funding-rate · source ts 2026-12-18T10:34:04.498000Z · retrieved 2026-12-18T10:34:04.543331Z · fixture 1024ex/mainnet_perp_funding_ETH-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:ETH-USDC:perp:1024ex-mainnet:index_price` = 1,425.1950 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.321000Z · retrieved 2026-12-18T10:34:04.364852Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.indexPrice`=1425.195
- `obs:ETH-USDC:perp:1024ex-mainnet:last_price` = 1,426.0000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.321000Z · retrieved 2026-12-18T10:34:04.364852Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.lastPrice`=1426.00
- `obs:ETH-USDC:perp:1024ex-mainnet:mark_price` = 1,425.1950 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.321000Z · retrieved 2026-12-18T10:34:04.364852Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.markPrice`=1425.195
- `obs:ETH-USDC:perp:1024ex-mainnet:open_interest` = 5.1565 ETH (base) · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.321000Z · retrieved 2026-12-18T10:34:04.364852Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.openInterest`=5.1565
- `obs:ETH-USDC:perp:1024ex-mainnet:volume_24h` = 10.0918 ETH (base) · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.321000Z · retrieved 2026-12-18T10:34:04.364852Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.volume24h`=10.0918
- `obs:ETH-USDC:perp:1024ex-testnet:best_ask` = 1,425.4900 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.351000Z · retrieved 2026-12-18T10:34:04.399250Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.ask`=1425.49
- `obs:ETH-USDC:perp:1024ex-testnet:best_bid` = 1,424.8700 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.351000Z · retrieved 2026-12-18T10:34:04.399250Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.bid`=1424.87
- `obs:ETH-USDC:perp:1024ex-testnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (14s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/funding-rate · source ts 2026-12-18T10:34:04.537000Z · retrieved 2026-12-18T10:34:04.582153Z · fixture 1024ex/testnet_perp_funding_ETH-USDC.json · raw `data.fundingRate`=0.00005
- `obs:ETH-USDC:perp:1024ex-testnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (14s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/funding-rate · source ts 2026-12-18T10:34:04.537000Z · retrieved 2026-12-18T10:34:04.582153Z · fixture 1024ex/testnet_perp_funding_ETH-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:ETH-USDC:perp:1024ex-testnet:index_price` = 1,425.1950 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.351000Z · retrieved 2026-12-18T10:34:04.399250Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.indexPrice`=1425.195
- `obs:ETH-USDC:perp:1024ex-testnet:last_price` = 1,429.8300 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.351000Z · retrieved 2026-12-18T10:34:04.399250Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.lastPrice`=1429.83
- `obs:ETH-USDC:perp:1024ex-testnet:mark_price` = 1,425.1950 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.351000Z · retrieved 2026-12-18T10:34:04.399250Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.markPrice`=1425.195
- `obs:ETH-USDC:perp:1024ex-testnet:open_interest` = 0.2656 ETH (base) · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.351000Z · retrieved 2026-12-18T10:34:04.399250Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.openInterest`=0.265633
- `obs:ETH-USDC:perp:1024ex-testnet:volume_24h` = 0.0200 ETH (base) · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:34:04.351000Z · retrieved 2026-12-18T10:34:04.399250Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.volume24h`=0.02
- `obs:ETH-USDT:index:okx:index_price` = 1,425.1100 USDT · fresh (16s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/index-tickers?instId=ETH-USDT · source ts 2026-12-18T10:34:03.339000Z · retrieved 2026-12-18T10:34:04.780435Z · fixture okx/index_ETH-USDT.json · raw `data[0].idxPx`=1425.11
- `obs:ETH-USDT:perp:okx:best_ask` = 1,424.5300 USDT · fresh (16s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:34:03.465000Z · retrieved 2026-12-18T10:34:04.263084Z · fixture okx/ticker_ETH-USDT-SWAP.json · raw `data[0].askPx`=1424.53
- `obs:ETH-USDT:perp:okx:best_bid` = 1,424.5200 USDT · fresh (16s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:34:03.465000Z · retrieved 2026-12-18T10:34:04.263084Z · fixture okx/ticker_ETH-USDT-SWAP.json · raw `data[0].bidPx`=1424.52
- `obs:ETH-USDT:perp:okx:funding_rate` = -3.84e-05 rate per 8.0h interval · fresh (68s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/funding-rate?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:33:10.822000Z · retrieved 2026-12-18T10:34:04.560569Z · fixture okx/funding_ETH-USDT-SWAP.json · raw `data[0].fundingRate`=-0.0000384464487059
- `obs:ETH-USDT:perp:okx:last_price` = 1,424.5300 USDT · fresh (16s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:34:03.465000Z · retrieved 2026-12-18T10:34:04.263084Z · fixture okx/ticker_ETH-USDT-SWAP.json · raw `data[0].last`=1424.53
- `obs:ETH-USDT:perp:okx:mark_price` = 1,424.4000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/mark-price?instType=SWAP&instId=ETH-USDT-SWAP · source ts 2026-12-18T10:34:04.350000Z · retrieved 2026-12-18T10:34:04.413580Z · fixture okx/mark_ETH-USDT-SWAP.json · raw `data[0].markPx`=1424.4
- `obs:ETH-USDT:perp:okx:volume_24h_base` = 5,358,413.7530 ETH (base) · fresh (16s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:34:03.465000Z · retrieved 2026-12-18T10:34:04.263084Z · fixture okx/ticker_ETH-USDT-SWAP.json · raw `data[0].volCcy24h`=5358413.753
- `obs:ETH-USDT:spot:binance:best_ask` = 1,425.1900 USDT · fresh (14s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=ETHUSDT · retrieved 2026-12-18T10:34:04.795358Z · fixture binance/spot_bookTicker_ETHUSDT.json · raw `askPrice`=1425.19000000
- `obs:ETH-USDT:spot:binance:best_bid` = 1,425.1800 USDT · fresh (14s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=ETHUSDT · retrieved 2026-12-18T10:34:04.795358Z · fixture binance/spot_bookTicker_ETHUSDT.json · raw `bidPrice`=1425.18000000
- `obs:ETH-USDT:spot:binance:last_price` = 1,425.1500 USDT · fresh (15s) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=ETHUSDT · source ts 2026-12-18T10:34:04.007000Z · retrieved 2026-12-18T10:34:04.665560Z · fixture binance/spot_24hr_ETHUSDT.json · raw `lastPrice`=1425.15000000
- `obs:ETH-USDT:spot:binance:volume_24h_quote` = 694,429,375.1727 USDT · fresh (15s) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=ETHUSDT · source ts 2026-12-18T10:34:04.007000Z · retrieved 2026-12-18T10:34:04.665560Z · fixture binance/spot_24hr_ETHUSDT.json · raw `quoteVolume`=694429375.17266600

## Run metadata
- Request `mar-b2fcca3ddbbd4efbbf1f` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:34:19Z · started 2026-12-18T10:37:21.984358Z · 7 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=2)
- Code `a77a844ae6ce-dirty` · config `502be25d844af9e2` · input sha256 `6a4274a1d0c40902…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:32:42.834991Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:35:02.989858Z
