# MarketGrid snapshot 🟡 partial
> **Question:** Where is ETH perpetual funding richest right now, normalised to the same interval, and is the testnet funding usable as evidence?
As of **2026-12-18T10:07:35Z** · valid until **2026-12-18T10:09:04Z** · data `fixture` · inference `fixture` · request `mar-fdab6a4e517b40c2a379`
**Evidence:** Sufficient evidence: 2 requirement(s) met, 0 weak, 0 missing

## Answer
ETH funding diverges across mainnet venues; testnet feeds are not usable as evidence

As of 2026-12-18T10:07:35Z, the ETH price consensus across mainnet venues sits at 1423.45 USD with a dispersion of 7.06 bps. Annualised funding rates on mainnet perps split in opposite directions: 1024ex reports 5.475% APR while OKX reports -4.709% APR, triggering a funding_divergence anomaly. Testnet feeds from Riverbit (10.95% APR) and 1024ex (5.475% APR) are flagged as non_comparable and cannot serve as mainnet evidence. The Chainlink oracle price of 1422.76 is 708 seconds old with a deviation of -4.8 bps from consensus. Evidence is marked as sufficient despite the Binance Futures feed being unavailable.

ETH funding rates carry opposite signs on mainnet (1024ex at 5.475% APR vs OKX at -4.709% APR), flagged as a funding_divergence anomaly.

1024ex index for ETH-USDC on both mainnet and testnet is self-referential, using only a single internal component ('1024_internal') rather than external reference prices.

All testnet entries (Riverbit, 1024ex) are non_comparable and should not be used as mainnet evidence.

Binance Futures data is listed as unavailable, limiting the mainnet funding comparison.

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison

**ETH — price (USD-equivalent)**: consensus **1,423.45** (median of 5 fresh mainnet instruments (one value each); dispersion 7.1 bps; tolerance 50 bps)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| chainlink | mainnet | oracle_price | 1,422.76 | -4.8 | agrees | 12m | fixture |
| riverbit | testnet | mark_price | 1,422.00 | -10.2 | non_comparable (not counted) | 29s | fixture |
| riverbit | testnet | oracle_price | 1,422.71 | -5.2 | non_comparable (not counted) | 29s | fixture |
| 1024ex | mainnet | mark_price | 1,423.52 | 0.5 | agrees | 30s | fixture |
| 1024ex | mainnet | index_price | 1,423.52 | 0.5 | agrees (not counted) | 30s | fixture |
| 1024ex | testnet | mark_price | 1,423.52 | 0.5 | non_comparable (not counted) | 30s | fixture |
| 1024ex | testnet | index_price | 1,423.52 | 0.5 | non_comparable (not counted) | 30s | fixture |
| okx | mainnet | index_price | 1,423.45 | 0.0 | agrees | 30s | fixture |
| okx | mainnet | mark_price | 1,422.72 | -5.1 | agrees | 30s | fixture |
| binance | mainnet | book_mid | 1,423.72 | 1.9 | agrees | 29s | fixture |

**ETH — annualised funding**: consensus **0.38% APR** (median of 2 fresh mainnet venues; tolerance 1000 bps of APR, absolute)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| riverbit | testnet | funding_apr | 10.95% APR | 1,056.7 | non_comparable (not counted) | 29s | fixture |
| 1024ex | mainnet | funding_apr | 5.47% APR | 509.2 | agrees | 30s | fixture |
| 1024ex | testnet | funding_apr | 5.47% APR | 509.2 | non_comparable (not counted) | 29s | fixture |
| okx | mainnet | funding_apr | -4.71% APR | -509.2 | agrees | 90s | fixture |

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | ETH-USD:perp:riverbit-testnet | -10.19 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | ETH-USDC:perp:1024ex-mainnet | 0.4570 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | ETH-USDC:perp:1024ex-testnet | 0.4570 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | ETH-USDT:perp:okx | -5.1280 | bps | (mark / consensus - 1) * 1e4 |  |
| ETH consensus price |  | 1,423.45 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | ETH-USD:perp:riverbit-testnet | 89,265.35 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 50 bps of mid | ETH-USD:perp:riverbit-testnet | 115,820.80 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) |  |
| funding normalised to 8h | ETH-USD:perp:riverbit-testnet | 0.0001 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | ETH-USDC:perp:1024ex-mainnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | ETH-USDC:perp:1024ex-testnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | ETH-USDT:perp:okx | -4.30e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| annualised funding rate | ETH-USD:perp:riverbit-testnet | 0.1095 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | ETH-USDC:perp:1024ex-mainnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | ETH-USDC:perp:1024ex-testnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | ETH-USDT:perp:okx | -0.0471 | fraction per year | rate * (8760 / interval_hours) |  |
| seconds since last oracle update | ETH-USD:oracle:chainlink-ethereum | 708.00 | seconds | as_of - updatedAt |  |
| oracle deviation from consensus | ETH-USD:oracle:chainlink-ethereum | -4.8470 | bps | (oracle / consensus - 1) * 1e4 |  |
| mark premium to own index/oracle | ETH-USD:perp:riverbit-testnet | -4.9900 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | ETH-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | ETH-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| market buy slippage for 10,000 USD | ETH-USD:perp:riverbit-testnet | 3.0510 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 10,000 USD | ETH-USD:perp:riverbit-testnet | 2.7120 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| bid/ask spread | ETH-USD:perp:riverbit-testnet | 2.8110 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | ETH-USDC:perp:1024ex-mainnet | 4.2160 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | ETH-USDC:perp:1024ex-testnet | 4.6370 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | ETH-USDT:perp:okx | 0.0700 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | ETH-USDT:spot:binance | 0.0700 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet ETH-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet ETH-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `unavailable_source` binance-futures premiumIndex:ETHUSDT unavailable: no fixture recorded for this resource (data mode: fixture)
- **info** `non_comparable` riverbit testnet mark_price for ETH is -10.2 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for ETH is -5.2 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for ETH is +0.5 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for ETH is +0.5 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
- **funding_divergence** (warning): ETH funding disagrees across mainnet venues (opposite signs)
  - possible: different funding formulas, caps and intervals
  - possible: venue-specific positioning and leverage
  - possible: rates sampled at different points of their funding periods

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| ETH consensus leaves [1,419.89, 1,427.01] (±25 bps (no volatility estimate)) | outside | [1,419.89, 1,427.01] | 1,423.45 |  |
| ETH-USD:oracle:chainlink-ethereum oracle_price becomes stale at 2026-12-18T11:00:47Z (tolerance 3900s) | age_exceeds | 3,900.00 | 708.00 | 2026-12-18T11:00:47Z |
| ETH-USD:perp:riverbit-testnet mark_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.26 | 2026-12-18T10:09:05Z |
| ETH-USDC:perp:1024ex-mainnet last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.70 | 2026-12-18T10:09:05Z |
| ETH-USDC:perp:1024ex-testnet last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.64 | 2026-12-18T10:09:05Z |
| ETH-USDT:index:okx index_price becomes stale at 2026-12-18T11:12:04Z (tolerance 3900s) | age_exceeds | 3,900.00 | 30.23 | 2026-12-18T11:12:04Z |
| ETH-USDT:perp:okx last_price becomes stale at 2026-12-18T10:09:04Z (tolerance 120s) | age_exceeds | 120.00 | 30.43 | 2026-12-18T10:09:04Z |
| ETH-USDT:spot:binance last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.99 | 2026-12-18T10:09:05Z |
| ETH-USDC:perp:1024ex-mainnet funding changes sign (now +0.0548 APR) | < | 0 | 0.0548 |  |
| ETH-USDT:perp:okx funding changes sign (now -0.0471 APR) | > | 0 | -0.0471 |  |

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
| 1024ex | mainnet:perp:funding:ETH-USDC | fixture | 2026-12-18T10:07:05.650823Z |  |  |
| 1024ex | mainnet:perp:index:ETH-USDC | fixture | 2026-12-18T10:07:05.431901Z |  |  |
| 1024ex | mainnet:perp:ticker:ETH-USDC | fixture | 2026-12-18T10:07:05.350083Z |  |  |
| 1024ex | testnet:perp:funding:ETH-USDC | fixture | 2026-12-18T10:07:05.745989Z |  |  |
| 1024ex | testnet:perp:index:ETH-USDC | fixture | 2026-12-18T10:07:05.654739Z |  |  |
| 1024ex | testnet:perp:ticker:ETH-USDC | fixture | 2026-12-18T10:07:05.410867Z |  |  |
| binance | spot:24hr:ETHUSDT | fixture | 2026-12-18T10:07:05.658483Z |  |  |
| binance | spot:bookTicker:ETHUSDT | fixture | 2026-12-18T10:07:05.804907Z |  |  |
| binance-futures | premiumIndex:ETHUSDT | unavailable | n/a |  | no fixture recorded for this resource (data mode: fixture) |
| chainlink | ethereum:0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419:decimals | fixture | 2026-12-18T10:07:05.376593Z |  |  |
| chainlink | ethereum:0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419:description | fixture | 2026-12-18T10:07:05.265757Z |  |  |
| chainlink | ethereum:0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419:latestRoundData | fixture | 2026-12-18T10:07:05.774611Z |  |  |
| okx | funding:ETH-USDT-SWAP | fixture | 2026-12-18T10:07:05.653032Z |  |  |
| okx | index:ETH-USDT | fixture | 2026-12-18T10:07:05.806221Z |  |  |
| okx | mark:ETH-USDT-SWAP | fixture | 2026-12-18T10:07:05.408610Z |  |  |
| okx | ticker:ETH-USDT-SWAP | fixture | 2026-12-18T10:07:05.258186Z |  |  |
| riverbit | testnet:l2Book:ETH | fixture | 2026-12-18T10:07:06.408751Z |  |  |
| riverbit | testnet:metaAndAssetCtxs | fixture | 2026-12-18T10:07:05.744035Z |  |  |

## Notices
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T10:07:05.258186Z … 2026-12-18T10:07:06.408751Z; nothing here is live
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus
- ℹ️ **intent_note**: 'is the testnet funding usable as evidence' is answered by per-value confidence, stale/conflict/non-comparable flags and the evidence verdict

## Provenance
- `obs:ETH-USD:oracle:chainlink-ethereum:oracle_price` = 1,422.7600 USD · fresh (12m) · conf 0.80 · chainlink [FIXTURE] · POST https://ethereum-rpc.publicnode.com {"id":1,"jsonrpc":"2.0","method":"eth_call","params":[{"data":"0xfeaf968c","to":"0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419"},"latest"]} · source ts 2026-12-18T09:55:47Z · retrieved 2026-12-18T10:07:05.774611Z · fixture chainlink/ethereum_0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419_latestRoundData.json · raw `latestRoundData.answer`=142276000000
- `obs:ETH-USD:perp:riverbit-testnet:best_ask` = 1,423.3000 USD (testnet collateral) · fresh (29s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"ETH","type":"l2Book"} · source ts 2026-12-18T10:07:05.937000Z · retrieved 2026-12-18T10:07:06.408751Z · fixture riverbit/testnet_l2Book_ETH.json · raw `levels[1][0].px`=1423.3
- `obs:ETH-USD:perp:riverbit-testnet:best_bid` = 1,422.9000 USD (testnet collateral) · fresh (29s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"ETH","type":"l2Book"} · source ts 2026-12-18T10:07:05.937000Z · retrieved 2026-12-18T10:07:06.408751Z · fixture riverbit/testnet_l2Book_ETH.json · raw `levels[0][0].px`=1422.9
- `obs:ETH-USD:perp:riverbit-testnet:funding_rate` = 1.25e-05 rate per 1.0h interval · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].funding`=0.0000125
- `obs:ETH-USD:perp:riverbit-testnet:mark_price` = 1,422.0000 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].markPx`=1422.00
- `obs:ETH-USD:perp:riverbit-testnet:mid_price` = 1,423.0000 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].midPx`=1423.00
- `obs:ETH-USD:perp:riverbit-testnet:open_interest` = 1,135.9084 ETH (contracts) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].openInterest`=1135.9084
- `obs:ETH-USD:perp:riverbit-testnet:oracle_price` = 1,422.7100 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].oraclePx`=1422.71
- `obs:ETH-USD:perp:riverbit-testnet:volume_24h_notional` = 4,068,232.1126 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][2].dayNtlVlm`=4068232.11259
- `obs:ETH-USDC:perp:1024ex-mainnet:best_ask` = 1,423.4000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.304000Z · retrieved 2026-12-18T10:07:05.350083Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.ask`=1423.4
- `obs:ETH-USDC:perp:1024ex-mainnet:best_bid` = 1,422.8000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.304000Z · retrieved 2026-12-18T10:07:05.350083Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.bid`=1422.8
- `obs:ETH-USDC:perp:1024ex-mainnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/funding-rate · source ts 2026-12-18T10:07:05.466000Z · retrieved 2026-12-18T10:07:05.650823Z · fixture 1024ex/mainnet_perp_funding_ETH-USDC.json · raw `data.fundingRate`=0.00005
- `obs:ETH-USDC:perp:1024ex-mainnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/funding-rate · source ts 2026-12-18T10:07:05.466000Z · retrieved 2026-12-18T10:07:05.650823Z · fixture 1024ex/mainnet_perp_funding_ETH-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:ETH-USDC:perp:1024ex-mainnet:index_price` = 1,423.5150 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.304000Z · retrieved 2026-12-18T10:07:05.350083Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.indexPrice`=1423.515
- `obs:ETH-USDC:perp:1024ex-mainnet:last_price` = 1,427.6000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.304000Z · retrieved 2026-12-18T10:07:05.350083Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.lastPrice`=1427.6
- `obs:ETH-USDC:perp:1024ex-mainnet:mark_price` = 1,423.5150 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.304000Z · retrieved 2026-12-18T10:07:05.350083Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.markPrice`=1423.515
- `obs:ETH-USDC:perp:1024ex-mainnet:open_interest` = 5.2685 ETH (base) · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.304000Z · retrieved 2026-12-18T10:07:05.350083Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.openInterest`=5.2685
- `obs:ETH-USDC:perp:1024ex-mainnet:volume_24h` = 10.1446 ETH (base) · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.304000Z · retrieved 2026-12-18T10:07:05.350083Z · fixture 1024ex/mainnet_perp_ticker_ETH-USDC.json · raw `data.volume24h`=10.1446
- `obs:ETH-USDC:perp:1024ex-testnet:best_ask` = 1,423.5600 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.410867Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.ask`=1423.56
- `obs:ETH-USDC:perp:1024ex-testnet:best_bid` = 1,422.9000 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.410867Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.bid`=1422.9
- `obs:ETH-USDC:perp:1024ex-testnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (29s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/funding-rate · source ts 2026-12-18T10:07:05.698000Z · retrieved 2026-12-18T10:07:05.745989Z · fixture 1024ex/testnet_perp_funding_ETH-USDC.json · raw `data.fundingRate`=0.00005
- `obs:ETH-USDC:perp:1024ex-testnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (29s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/funding-rate · source ts 2026-12-18T10:07:05.698000Z · retrieved 2026-12-18T10:07:05.745989Z · fixture 1024ex/testnet_perp_funding_ETH-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:ETH-USDC:perp:1024ex-testnet:index_price` = 1,423.5150 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.410867Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.indexPrice`=1423.515
- `obs:ETH-USDC:perp:1024ex-testnet:last_price` = 1,429.8300 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.410867Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.lastPrice`=1429.83
- `obs:ETH-USDC:perp:1024ex-testnet:mark_price` = 1,423.5150 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.410867Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.markPrice`=1423.515
- `obs:ETH-USDC:perp:1024ex-testnet:open_interest` = 0.2656 ETH (base) · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.410867Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.openInterest`=0.265633
- `obs:ETH-USDC:perp:1024ex-testnet:volume_24h` = 0.0200 ETH (base) · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/ETH-USDC/ticker · source ts 2026-12-18T10:07:05.361000Z · retrieved 2026-12-18T10:07:05.410867Z · fixture 1024ex/testnet_perp_ticker_ETH-USDC.json · raw `data.volume24h`=0.02
- `obs:ETH-USDT:index:okx:index_price` = 1,423.4500 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/index-tickers?instId=ETH-USDT · source ts 2026-12-18T10:07:04.767000Z · retrieved 2026-12-18T10:07:05.806221Z · fixture okx/index_ETH-USDT.json · raw `data[0].idxPx`=1423.45
- `obs:ETH-USDT:perp:okx:best_ask` = 1,422.7300 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:07:04.566000Z · retrieved 2026-12-18T10:07:05.258186Z · fixture okx/ticker_ETH-USDT-SWAP.json · raw `data[0].askPx`=1422.73
- `obs:ETH-USDT:perp:okx:best_bid` = 1,422.7200 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:07:04.566000Z · retrieved 2026-12-18T10:07:05.258186Z · fixture okx/ticker_ETH-USDT-SWAP.json · raw `data[0].bidPx`=1422.72
- `obs:ETH-USDT:perp:okx:funding_rate` = -4.30e-05 rate per 8.0h interval · fresh (90s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/funding-rate?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:06:04.799000Z · retrieved 2026-12-18T10:07:05.653032Z · fixture okx/funding_ETH-USDT-SWAP.json · raw `data[0].fundingRate`=-0.0000430042794230
- `obs:ETH-USDT:perp:okx:last_price` = 1,422.7200 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:07:04.566000Z · retrieved 2026-12-18T10:07:05.258186Z · fixture okx/ticker_ETH-USDT-SWAP.json · raw `data[0].last`=1422.72
- `obs:ETH-USDT:perp:okx:mark_price` = 1,422.7200 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/mark-price?instType=SWAP&instId=ETH-USDT-SWAP · source ts 2026-12-18T10:07:05.338000Z · retrieved 2026-12-18T10:07:05.408610Z · fixture okx/mark_ETH-USDT-SWAP.json · raw `data[0].markPx`=1422.72
- `obs:ETH-USDT:perp:okx:volume_24h_base` = 5,542,770.0770 ETH (base) · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=ETH-USDT-SWAP · source ts 2026-12-18T10:07:04.566000Z · retrieved 2026-12-18T10:07:05.258186Z · fixture okx/ticker_ETH-USDT-SWAP.json · raw `data[0].volCcy24h`=5542770.077
- `obs:ETH-USDT:spot:binance:best_ask` = 1,423.7300 USDT · fresh (29s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=ETHUSDT · retrieved 2026-12-18T10:07:05.804907Z · fixture binance/spot_bookTicker_ETHUSDT.json · raw `askPrice`=1423.73000000
- `obs:ETH-USDT:spot:binance:best_bid` = 1,423.7200 USDT · fresh (29s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=ETHUSDT · retrieved 2026-12-18T10:07:05.804907Z · fixture binance/spot_bookTicker_ETHUSDT.json · raw `bidPrice`=1423.72000000
- `obs:ETH-USDT:spot:binance:last_price` = 1,423.4700 USDT · fresh (30s) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=ETHUSDT · source ts 2026-12-18T10:07:05.007000Z · retrieved 2026-12-18T10:07:05.658483Z · fixture binance/spot_24hr_ETHUSDT.json · raw `lastPrice`=1423.47000000
- `obs:ETH-USDT:spot:binance:volume_24h_quote` = 709,248,098.7378 USDT · fresh (30s) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=ETHUSDT · source ts 2026-12-18T10:07:05.007000Z · retrieved 2026-12-18T10:07:05.658483Z · fixture binance/spot_24hr_ETHUSDT.json · raw `quoteVolume`=709248098.73778000

## Run metadata
- Request `mar-fdab6a4e517b40c2a379` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:07:35Z · started 2026-12-18T10:26:16.097950Z · 6 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=2)
- Code `b87d2ffc0079-dirty` · config `502be25d844af9e2` · input sha256 `4764bf6f0b18eca9…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:05:53.199902Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:25:51.203723Z
