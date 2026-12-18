# MarketGrid snapshot 🟡 partial
> **Question:** yo whats btc doing on riverbit vs binance rn?? funding looking crazy?? also what are kalshi odds btc closes above 45k today, need an answer before 4pm ET. should i long?
As of **2026-12-18T10:34:19Z** · valid until **2026-12-18T10:36:03Z** · data `fixture` · inference `fixture` · request `mar-8141f9546c614366b94b`
**Evidence:** Sufficient evidence: 5 requirement(s) met, 0 weak, 0 missing

## Answer
BTC near 44277 with Kalshi contracts pricing ~29.5% chance of closing above $45K today

As of 2026-12-18T10:34:19Z, the cross-venue mainnet BTC consensus price is 44277.2 USD. Binance spot book-mid sits at 44279.215 (+0.5 bps from consensus), while Riverbit testnet mark price is 44305.7 (+6.4 bps), flagged as non-comparable testnet data. Chainlink's mainnet oracle reads 44170.5822, lagging consensus by -24.1 bps with 1640 seconds since its last update. On Kalshi, the contract for BTC ≥ $45,000 (KXBTCD-26DEC1817-T44999.99) has a yes-mid of 0.295 versus a lognormal reference of 0.2584, settling at 2026-12-18T22:00:00Z via CF Benchmarks BRTI with a 60-second averaging window. Mainnet funding runs at 5.475% APR on 1024ex and 3.41% APR on OKX, with consensus at 4.442% APR; Riverbit testnet funding is elevated at 10.95% APR but is non-comparable. Evidence is flagged as sufficient, though Binance futures data is unavailable.

Chainlink oracle is 1640 seconds old and deviates -24.08 bps from consensus; treat it as stale.

1024ex index on both mainnet and testnet is self-referential (single internal component), not an independent external reference price.

All three Kalshi contracts note ambiguities: early-closure conditions are unspecified, latest_expiration_time (2026-12-25T22:00:00Z) differs from expected settlement (2026-12-18T22:00:00Z) allowing up to a week extension, and CF Benchmarks outage handling is undefined.

Binance futures feed is listed as unavailable, and Riverbit data is testnet-only (non-comparable to mainnet); trade-advice requests are unsupported.

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison

**BTC — price (USD-equivalent)**: consensus **44,277.20** (median of 5 fresh mainnet instruments (one value each); dispersion 24.5 bps; tolerance 50 bps)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| chainlink | mainnet | oracle_price | 44,170.58 | -24.1 | agrees | 27m | fixture |
| riverbit | testnet | mark_price | 44,305.70 | 6.4 | non_comparable (not counted) | 14s | fixture |
| riverbit | testnet | oracle_price | 44,277.00 | -0.0 | non_comparable (not counted) | 14s | fixture |
| 1024ex | mainnet | mark_price | 44,277.85 | 0.1 | agrees | 15s | fixture |
| 1024ex | mainnet | index_price | 44,277.85 | 0.1 | agrees (not counted) | 15s | fixture |
| 1024ex | testnet | mark_price | 44,277.85 | 0.1 | non_comparable (not counted) | 15s | fixture |
| 1024ex | testnet | index_price | 44,277.85 | 0.1 | non_comparable (not counted) | 15s | fixture |
| okx | mainnet | index_price | 44,277.20 | 0.0 | agrees | 15s | fixture |
| okx | mainnet | mark_price | 44,257.60 | -4.4 | agrees | 15s | fixture |
| binance | mainnet | book_mid | 44,279.21 | 0.5 | agrees | 14s | fixture |

**BTC — annualised funding**: consensus **4.44% APR** (median of 2 fresh mainnet venues; tolerance 1000 bps of APR, absolute)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| riverbit | testnet | funding_apr | 10.95% APR | 650.8 | non_comparable (not counted) | 14s | fixture |
| 1024ex | mainnet | funding_apr | 5.47% APR | 103.2 | agrees | 15s | fixture |
| 1024ex | testnet | funding_apr | 5.47% APR | 103.2 | non_comparable (not counted) | 14s | fixture |
| okx | mainnet | funding_apr | 3.41% APR | -103.2 | agrees | 68s | fixture |

## Event contracts
| venue | contract | condition | settles | source | bid | ask | mid | ref P | buy b/e |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| kalshi | KXBTCD-26DEC1817-T44499.99 | above 44,499.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.4300 | 0.4400 | 0.4350 | 0.4169 | 0.4573 |
| kalshi | KXBTCD-26DEC1817-T44999.99 | above 44,999.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.2900 | 0.3000 | 0.2950 | 0.2584 | 0.3147 |
| kalshi | KXBTCD-26DEC1817-T45499.99 | above 45,499.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.1700 | 0.1800 | 0.1750 | 0.1396 | 0.1904 |

_ref P is a driftless lognormal reference from consensus spot and realized volatility, not a market quote._

## Settlement interpretation

**kalshi KXBTCD-26DEC1817-T44499.99** — Bitcoin price on Dec 18, 2026? — $44,500 or above
- Pays YES if: The contract pays YES if the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST on Dec 18, 2026 is above 44499.99.
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract can close early (can_close_early is true) but the rules_text does not specify the conditions or mechanism for early closure.
  - ⚠ The latest_expiration_time (2026-12-25T22:00:00Z) differs from the expected close time (2026-12-18T22:00:00Z), suggesting the contract could be extended up to a week, but the rules_text does not describe conditions for such an extension.
  - ⚠ The rules_text does not specify what happens in the event of a CF Benchmarks data-source outage or if fewer than 60 RTI prices are available during the averaging window.
  - ⚠ The rules_text notes that sources like Google or Coinbase may differ from the official settlement value, but does not specify a fallback source if CF Benchmarks BRTI is unavailable.

**kalshi KXBTCD-26DEC1817-T44999.99** — Bitcoin price on Dec 18, 2026? — $45,000 or above
- Pays YES if: Pays YES if the 60-second average of CF Benchmarks BRTI at 2026-12-18T22:00:00Z is above 44,999.99 (assembled from venue fields; not model text)
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract can close early (can_close_early is true) but the rules_text does not specify the conditions or mechanism for early closure.
  - ⚠ The latest_expiration_time (2026-12-25T22:00:00Z) differs from the expected close time (2026-12-18T22:00:00Z), suggesting the contract could be extended up to a week, but the rules_text does not describe conditions for such an extension.
  - ⚠ The rules_text does not specify what happens in the event of a CF Benchmarks data-source outage or if fewer than 60 RTI prices are available during the averaging window.
  - ⚠ The rules_text notes that sources like Google or Coinbase may differ from the official settlement value, but does not specify a fallback source if CF Benchmarks BRTI is unavailable.

**kalshi KXBTCD-26DEC1817-T45499.99** — Bitcoin price on Dec 18, 2026? — $45,500 or above
- Pays YES if: Pays YES if the 60-second average of CF Benchmarks BRTI at 2026-12-18T22:00:00Z is above 45,499.99 (assembled from venue fields; not model text)
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract can close early (can_close_early is true) but the rules_text does not specify the conditions or mechanism for early closure.
  - ⚠ The latest_expiration_time (2026-12-25T22:00:00Z) differs from the expected close time (2026-12-18T22:00:00Z), suggesting the contract could be extended up to a week, but the rules_text does not describe conditions for such an extension.
  - ⚠ The rules_text does not specify what happens in the event of a CF Benchmarks data-source outage or if fewer than 60 RTI prices are available during the averaging window.
  - ⚠ The rules_text notes that sources like Google or Coinbase may differ from the official settlement value, but does not specify a fallback source if CF Benchmarks BRTI is unavailable.

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | BTC-USD:perp:riverbit-testnet | 6.4370 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-mainnet | 0.1470 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-testnet | 0.1470 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDT:perp:okx | -4.4270 | bps | (mark / consensus - 1) * 1e4 |  |
| BTC consensus price |  | 44,277.20 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | BTC-USD:perp:riverbit-testnet | 1,877.33 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 50 bps of mid | BTC-USD:perp:riverbit-testnet | 75,713.14 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) |  |
| funding normalised to 8h | BTC-USD:perp:riverbit-testnet | 0.0001 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDC:perp:1024ex-mainnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDC:perp:1024ex-testnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDT:perp:okx | 3.11e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| annualised funding rate | BTC-USD:perp:riverbit-testnet | 0.1095 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDC:perp:1024ex-mainnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDC:perp:1024ex-testnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDT:perp:okx | 0.0341 | fraction per year | rate * (8760 / interval_hours) |  |
| seconds since last oracle update | BTC-USD:oracle:chainlink-ethereum | 1,640.00 | seconds | as_of - updatedAt |  |
| oracle deviation from consensus | BTC-USD:oracle:chainlink-ethereum | -24.08 | bps | (oracle / consensus - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USD:perp:riverbit-testnet | 6.4820 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| 48-candle realized volatility | BTC-USD:perp:riverbit-testnet | 0.6988 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| 48-candle realized volatility | BTC-USDT:spot:binance | 0.7053 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| market buy slippage for 10,000 USD | BTC-USD:perp:riverbit-testnet | 22.90 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0131 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0113 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0123 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell slippage for 10,000 USD | BTC-USD:perp:riverbit-testnet | 18.18 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0106 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0134 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0131 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | BTC-USD:perp:riverbit-testnet | 0.2250 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-mainnet | 4.2030 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-testnet | 4.4550 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDT:perp:okx | 0.0230 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDT:spot:binance | 0.002 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `unavailable_source` binance-futures premiumIndex:BTCUSDT unavailable: no fixture recorded for this resource (data mode: fixture)
- **info** `non_comparable` riverbit testnet mark_price for BTC is +6.4 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for BTC is -0.0 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for BTC is +0.1 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for BTC is +0.1 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
_No anomalies detected._

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| BTC consensus leaves [43,609.86, 44,944.54] (±2σ of a 60-minute move at realized vol 0.7053) | outside | [43,609.86, 44,944.54] | 44,277.20 |  |
| BTC-USD:oracle:chainlink-ethereum oracle_price becomes stale at 2026-12-18T11:11:59Z (tolerance 3900s) | age_exceeds | 3,900.00 | 1,640.00 | 2026-12-18T11:11:59Z |
| BTC-USD:perp:riverbit-testnet best_bid becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.57 | 2026-12-18T10:36:04Z |
| BTC-USDC:perp:1024ex-mainnet last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.68 | 2026-12-18T10:36:04Z |
| BTC-USDC:perp:1024ex-testnet last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.62 | 2026-12-18T10:36:04Z |
| BTC-USDT:index:okx index_price becomes stale at 2026-12-18T11:39:03Z (tolerance 3900s) | age_exceeds | 3,900.00 | 15.46 | 2026-12-18T11:39:03Z |
| BTC-USDT:perp:okx last_price becomes stale at 2026-12-18T10:36:03Z (tolerance 120s) | age_exceeds | 120.00 | 15.43 | 2026-12-18T10:36:03Z |
| BTC-USDT:spot:binance last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 15.00 | 2026-12-18T10:36:04Z |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 yes_bid becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.45 | 2026-12-18T10:39:05Z |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 yes_bid becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.45 | 2026-12-18T10:39:05Z |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 yes_bid becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.45 | 2026-12-18T10:39:05Z |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 implied probability moves outside [0.385, 0.485] | outside | [0.3850, 0.4850] | 0.4350 |  |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 published rules change (sha256 4a20b8766055…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 implied probability moves outside [0.245, 0.345] | outside | [0.2450, 0.3450] | 0.2950 |  |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 published rules change (sha256 9b7013004e2d…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 implied probability moves outside [0.125, 0.225] | outside | [0.1250, 0.2250] | 0.1750 |  |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 published rules change (sha256 bd60c3e0cbd3…) | changes | — | — |  |
| BTC-USDC:perp:1024ex-mainnet funding changes sign (now +0.0548 APR) | < | 0 | 0.0548 |  |
| BTC-USDT:perp:okx funding changes sign (now +0.0341 APR) | < | 0 | 0.0341 |  |

## Evidence verdict
**Sufficient** — Sufficient evidence: 5 requirement(s) met, 0 weak, 0 missing
- ✓ BTC: 5 agreeing mainnet prices across 4 venues
- ✓ BTC: 2 fresh mainnet funding rate(s)
- ✓ BTC: realized volatility computed
- ✓ 3 event contract(s) with fresh quotes
- ✓ settlement source and time established for all 3 contracts

## Instruments
| id | status | resolution | requested by | note |
| --- | --- | --- | --- | --- |
| BTC-USD:oracle:chainlink-ethereum | resolved | registry | asset BTC | Chainlink BTC / USD (Ethereum mainnet, 0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c) |
| BTC-USD:perp:riverbit-testnet | resolved | registry | asset BTC | BTC perpetual (Riverbit testnet, max leverage 40x) |
| BTC-USDC:perp:1024ex-mainnet | resolved | registry | asset BTC | BTC-USDC perpetual (1024EX mainnet) |
| BTC-USDC:perp:1024ex-testnet | resolved | registry | asset BTC | BTC-USDC perpetual (1024EX testnet) |
| BTC-USDT:index:okx | resolved | registry | asset BTC | BTC-USDT index (OKX) |
| BTC-USDT:perp:binance | unavailable | registry | asset BTC | no fixture recorded for this resource (data mode: fixture); fapi.binance.com returned HTTP 451 (location restriction) when verified on 2026-12-18, so Binance funding is unavailable from this deployment |
| BTC-USDT:perp:okx | resolved | registry | asset BTC | BTC-USDT-SWAP perpetual swap (OKX) |
| BTC-USDT:spot:binance | resolved | registry | asset BTC | BTCUSDT spot (Binance, via data-api.binance.vision) |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $44,500 or above |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $45,000 or above |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $45,500 or above |

## Sources
| source | resource | status | retrieved | latency | note |
| --- | --- | --- | --- | --- | --- |
| 1024ex | mainnet:perp:funding:BTC-USDC | fixture | 2026-12-18T10:34:04.543793Z |  |  |
| 1024ex | mainnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:34:04.449450Z |  |  |
| 1024ex | mainnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:34:04.360691Z |  |  |
| 1024ex | testnet:perp:funding:BTC-USDC | fixture | 2026-12-18T10:34:04.606186Z |  |  |
| 1024ex | testnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:34:04.516036Z |  |  |
| 1024ex | testnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:34:04.421242Z |  |  |
| binance | spot:24hr:BTCUSDT | fixture | 2026-12-18T10:34:04.664478Z |  |  |
| binance | spot:bookTicker:BTCUSDT | fixture | 2026-12-18T10:34:04.802681Z |  |  |
| binance | spot:klines:BTCUSDT:1h:49 | fixture | 2026-12-18T10:34:05.366267Z |  |  |
| binance-futures | premiumIndex:BTCUSDT | unavailable | n/a |  | no fixture recorded for this resource (data mode: fixture) |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:decimals | fixture | 2026-12-18T10:34:04.385145Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:description | fixture | 2026-12-18T10:34:04.257916Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:latestRoundData | fixture | 2026-12-18T10:34:04.496601Z |  |  |
| kalshi | event:KXBTCD-26DEC1817 | fixture | 2026-12-18T10:34:05.729223Z |  |  |
| kalshi | markets:KXBTCD:open | fixture | 2026-12-18T10:34:05.551094Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T44499.99 | fixture | 2026-12-18T10:34:05.714807Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T44999.99 | fixture | 2026-12-18T10:34:05.699991Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T45499.99 | fixture | 2026-12-18T10:34:05.712118Z |  |  |
| okx | funding:BTC-USDT-SWAP | fixture | 2026-12-18T10:34:04.567961Z |  |  |
| okx | index:BTC-USDT | fixture | 2026-12-18T10:34:04.635934Z |  |  |
| okx | mark:BTC-USDT-SWAP | fixture | 2026-12-18T10:34:04.422976Z |  |  |
| okx | ticker:BTC-USDT-SWAP | fixture | 2026-12-18T10:34:04.260494Z |  |  |
| riverbit | testnet:candles:BTC:1h:48h | fixture | 2026-12-18T10:34:05.123087Z |  |  |
| riverbit | testnet:l2Book:BTC | fixture | 2026-12-18T10:34:04.917942Z |  |  |
| riverbit | testnet:metaAndAssetCtxs | fixture | 2026-12-18T10:34:04.677541Z |  |  |

## Notices
- ℹ️ **discovery_scope**: event discovery limited to the venues named in the request; not searched: 1024ex, polymarket
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T10:34:04.257916Z … 2026-12-18T10:34:05.729223Z; nothing here is live
- ℹ️ **intent_note**: added 'volatility' because 'odds' analysis depends on it
- ℹ️ **intent_note**: decision deadline read from the question: 'before 4pm ET'
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus
- ℹ️ **unsupported_request**: outside MarketGrid's scope: should i long? (trade advice)

## Provenance
- `obs:BTC-USD:oracle:chainlink-ethereum:oracle_price` = 44,170.5822 USD · fresh (27m) · conf 0.80 · chainlink [FIXTURE] · POST https://ethereum-rpc.publicnode.com {"id":1,"jsonrpc":"2.0","method":"eth_call","params":[{"data":"0xfeaf968c","to":"0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c"},"latest"]} · source ts 2026-12-18T10:06:59Z · retrieved 2026-12-18T10:34:04.496601Z · fixture chainlink/ethereum_0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c_latestRoundData.json · raw `latestRoundData.answer`=4417058220000
- `obs:BTC-USD:perp:riverbit-testnet:best_ask` = 44,350.0000 USD (testnet collateral) · fresh (15s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:34:04.433000Z · retrieved 2026-12-18T10:34:04.917942Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[1][0].px`=44350.0
- `obs:BTC-USD:perp:riverbit-testnet:best_bid` = 44,349.0000 USD (testnet collateral) · fresh (15s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:34:04.433000Z · retrieved 2026-12-18T10:34:04.917942Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[0][0].px`=44349.0
- `obs:BTC-USD:perp:riverbit-testnet:candle_last_close_1h` = 44,449.0000 USD · fresh (34m) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"req":{"coin":"BTC","endTime":1797590059000,"interval":"1h","startTime":1797417259000},"type":"candleSnapshot"} · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:34:05.123087Z · fixture riverbit/testnet_candles_BTC_1h_48h.json · raw `[47].c`=44449.0
- `obs:BTC-USD:perp:riverbit-testnet:funding_rate` = 1.25e-05 rate per 1.0h interval · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].funding`=0.0000125
- `obs:BTC-USD:perp:riverbit-testnet:mark_price` = 44,305.7000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].markPx`=44305.7
- `obs:BTC-USD:perp:riverbit-testnet:mid_price` = 44,349.5000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].midPx`=44349.5
- `obs:BTC-USD:perp:riverbit-testnet:oracle_price` = 44,277.0000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].oraclePx`=44277.0
- `obs:BTC-USDC:perp:1024ex-mainnet:best_ask` = 44,267.8000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44267.8
- `obs:BTC-USDC:perp:1024ex-mainnet:best_bid` = 44,249.2000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44249.2
- `obs:BTC-USDC:perp:1024ex-mainnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:34:04.499000Z · retrieved 2026-12-18T10:34:04.543793Z · fixture 1024ex/mainnet_perp_funding_BTC-USDC.json · raw `data.fundingRate`=0.00005
- `obs:BTC-USDC:perp:1024ex-mainnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:34:04.499000Z · retrieved 2026-12-18T10:34:04.543793Z · fixture 1024ex/mainnet_perp_funding_BTC-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:BTC-USDC:perp:1024ex-mainnet:index_price` = 44,277.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-mainnet:last_price` = 44,263.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44263.85
- `obs:BTC-USDC:perp:1024ex-mainnet:mark_price` = 44,277.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-testnet:best_ask` = 44,274.5810 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44274.581
- `obs:BTC-USDC:perp:1024ex-testnet:best_bid` = 44,254.8610 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44254.861
- `obs:BTC-USDC:perp:1024ex-testnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (14s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:34:04.561000Z · retrieved 2026-12-18T10:34:04.606186Z · fixture 1024ex/testnet_perp_funding_BTC-USDC.json · raw `data.fundingRate`=0.00005
- `obs:BTC-USDC:perp:1024ex-testnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (14s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:34:04.561000Z · retrieved 2026-12-18T10:34:04.606186Z · fixture 1024ex/testnet_perp_funding_BTC-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:BTC-USDC:perp:1024ex-testnet:index_price` = 44,277.8500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-testnet:last_price` = 44,276.6500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44276.65
- `obs:BTC-USDC:perp:1024ex-testnet:mark_price` = 44,277.8500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44277.85
- `obs:BTC-USDT:index:okx:index_price` = 44,277.2000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/index-tickers?instId=BTC-USDT · source ts 2026-12-18T10:34:03.542000Z · retrieved 2026-12-18T10:34:04.635934Z · fixture okx/index_BTC-USDT.json · raw `data[0].idxPx`=44277.2
- `obs:BTC-USDT:perp:okx:best_ask` = 44,259.2000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].askPx`=44259.2
- `obs:BTC-USDT:perp:okx:best_bid` = 44,259.1000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].bidPx`=44259.1
- `obs:BTC-USDT:perp:okx:funding_rate` = 3.11e-05 rate per 8.0h interval · fresh (68s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:33:10.769000Z · retrieved 2026-12-18T10:34:04.567961Z · fixture okx/funding_BTC-USDT-SWAP.json · raw `data[0].fundingRate`=0.0000311409027688
- `obs:BTC-USDT:perp:okx:last_price` = 44,259.1000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].last`=44259.1
- `obs:BTC-USDT:perp:okx:mark_price` = 44,257.6000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/mark-price?instType=SWAP&instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:04.357000Z · retrieved 2026-12-18T10:34:04.422976Z · fixture okx/mark_BTC-USDT-SWAP.json · raw `data[0].markPx`=44257.6
- `obs:BTC-USDT:spot:binance:best_ask` = 44,279.2200 USDT · fresh (14s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T10:34:04.802681Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `askPrice`=44279.22000000
- `obs:BTC-USDT:spot:binance:best_bid` = 44,279.2100 USDT · fresh (14s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T10:34:04.802681Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `bidPrice`=44279.21000000
- `obs:BTC-USDT:spot:binance:candle_last_close_1h` = 44,414.9500 USDT · fresh (34m) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=49&endTime=1797590059000 · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:34:05.366267Z · fixture binance/spot_klines_BTCUSDT_1h_49.json · raw `[47].4`=44414.95
- `obs:BTC-USDT:spot:binance:last_price` = 44,279.2200 USDT · fresh (15s) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=BTCUSDT · source ts 2026-12-18T10:34:04.004000Z · retrieved 2026-12-18T10:34:04.664478Z · fixture binance/spot_24hr_BTCUSDT.json · raw `lastPrice`=44279.22000000
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:last_price` = 0.4300 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].last_price_dollars`=0.4300
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:open_interest` = 54,410.4300 contracts · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].open_interest_fp`=54410.43
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:volume_24h` = 106,590.9700 contracts · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].volume_24h_fp`=106590.97
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:yes_ask` = 0.4400 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].yes_ask_dollars`=0.4400
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:yes_bid` = 0.4300 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].yes_bid_dollars`=0.4300
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:last_price` = 0.3000 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].last_price_dollars`=0.3000
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:open_interest` = 42,543.6100 contracts · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].open_interest_fp`=42543.61
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:volume_24h` = 68,296.4900 contracts · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].volume_24h_fp`=68296.49
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:yes_ask` = 0.3000 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].yes_ask_dollars`=0.3000
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:yes_bid` = 0.2900 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].yes_bid_dollars`=0.2900
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:last_price` = 0.1700 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].last_price_dollars`=0.1700
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:open_interest` = 43,138.6600 contracts · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].open_interest_fp`=43138.66
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:volume_24h` = 75,352.8700 contracts · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].volume_24h_fp`=75352.87
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:yes_ask` = 0.1800 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].yes_ask_dollars`=0.1800
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:yes_bid` = 0.1700 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].yes_bid_dollars`=0.1700

## Run metadata
- Request `mar-8141f9546c614366b94b` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:34:19Z · started 2026-12-18T10:37:22.072132Z · 10 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=3)
- Code `a77a844ae6ce-dirty` · config `502be25d844af9e2` · input sha256 `eca431eff882a5f6…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:32:46.682736Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:09:38.647984Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:35:12.823744Z
