# MarketGrid snapshot ✅ complete
> **Question:** Compare Kalshi and Polymarket pricing for Bitcoin finishing above $45,000. Are these the same bet once settlement source, time and averaging are accounted for?
As of **2026-12-18T10:34:19Z** · valid until **2026-12-18T10:35:12Z** · data `fixture` · inference `fixture` · request `mar-3eeeee2cb82e4aecafaa`
**Evidence:** Sufficient evidence: 5 requirement(s) met, 0 weak, 0 missing

## Answer
Kalshi and Polymarket BTC contracts differ materially in settlement source, time, strike, and averaging

As of 2026-12-18T10:34:19Z, BTC cross-venue consensus is 44277.2 USD with a dispersion of 24.54 bps across feeds. The Kalshi contract KXBTCD-26DEC1817-T44999.99 (strike 44999.99, settlement via CF Benchmarks BRTI at 2026-12-18T22:00:00Z with a 60s averaging window) shows a yes_mid of 0.295 versus a lognormal reference probability of 0.2584. The closest Polymarket contract (7775524, strike 44000.0, settlement via Binance BTC/USDT single-print at 2026-12-19T17:00:00Z) has a yes_mid of 0.585 versus a reference probability of 0.5518. These are not the same bet: settlement sources differ (CF Benchmarks BRTI vs Binance BTC/USDT), observation times are 19 hours apart, averaging windows differ (60s vs single prints), and strikes differ by 999.99. Evidence is flagged as sufficient.

Settlement terms differ substantially: source (CF Benchmarks BRTI vs Binance BTC/USDT), time (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z), averaging (60s vs single prints), and strike (44999.99 vs 44000.0) — these are not equivalent bets.

Chainlink oracle price (44170.5822) deviates -24.08 bps from consensus and is 1640 seconds old, making it notably stale.

Polymarket contract 7775526 has a thin book flag: only 1708.81 USD available against a 2500 USD sell; liquidity data for both Polymarket contracts is stale beyond tolerance.

1024EX index on both mainnet and testnet is self-referential (single internal component), so it does not provide independent price confirmation.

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

## Event contracts
| venue | contract | condition | settles | source | bid | ask | mid | ref P | buy b/e |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| kalshi | KXBTCD-26DEC1817-T44999.99 | above 44,999.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.2900 | 0.3000 | 0.2950 | 0.2584 | 0.3147 |
| kalshi | KXBTCD-26DEC1817-T45499.99 | above 45,499.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.1700 | 0.1800 | 0.1750 | 0.1396 | 0.1904 |
| polymarket | 7775524 | above 44,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.5800 | 0.5900 | 0.5850 | 0.5518 | 0.6490 |
| polymarket | 7775526 | above 46,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.1400 | 0.1500 | 0.1450 | 0.1739 | 0.1650 |

_ref P is a driftless lognormal reference from consensus spot and realized volatility, not a market quote._

## Settlement interpretation

**kalshi KXBTCD-26DEC1817-T44999.99** — Bitcoin price on Dec 18, 2026? — $45,000 or above
- Pays YES if: The contract resolves to YES if the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) prices collected in the last minute before 5 PM EST on Dec 18, 2026 is above 44999.99.
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract can close early (can_close_early is true), but the rules_text does not specify the conditions under which early close may occur.
  - ⚠ The latest_expiration_time (2026-12-25T22:00:00Z) differs from the expected close_time (2026-12-18T22:00:00Z), suggesting possible delayed settlement, but the rules_text does not describe this scenario.
  - ⚠ The rules_text does not specify what happens if CF Benchmarks' BRTI data is unavailable, delayed, or revised during the settlement window.
  - ⚠ The rules_text states 'Not all cryptocurrency price data is the same. While checking a source like Google or Coinbase may help guide your decision, the price used to determine this market is based on CF Benchmarks' corresponding Real Time Index (RTI)' — indicating other sources may diverge from the settlement price.

**kalshi KXBTCD-26DEC1817-T45499.99** — Bitcoin price on Dec 18, 2026? — $45,500 or above
- Pays YES if: Pays YES if the 60-second average of CF Benchmarks BRTI at 2026-12-18T22:00:00Z is above 45,499.99 (assembled from venue fields; not model text)
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract can close early (can_close_early is true), but the rules_text does not specify the conditions under which early close may occur.
  - ⚠ The latest_expiration_time (2026-12-25T22:00:00Z) differs from the expected close_time (2026-12-18T22:00:00Z), suggesting possible delayed settlement, but the rules_text does not describe this scenario.
  - ⚠ The rules_text does not specify what happens if CF Benchmarks' BRTI data is unavailable, delayed, or revised during the settlement window.
  - ⚠ The rules_text states 'Not all cryptocurrency price data is the same. While checking a source like Google or Coinbase may help guide your decision, the price used to determine this market is based on CF Benchmarks' corresponding Real Time Index (RTI)' — indicating other sources may diverge from the settlement price.

**polymarket 7775524** — Will the price of Bitcoin be above $44,000 on December 19?
- Pays YES if: The Binance 1-minute candle for BTC/USDT closing at 12:00 ET (noon) on December 19, 2026 has a final "Close" price higher than $44,000.
- Source **Binance BTC/USDT** · observation **2026-12-19T17:00:00Z** · window single print / not stated · extraction `structured+model` (fixture)
  - ✓ settlement_source: “The resolution source for this market is Binance, specifically the BTC/USDT "Close" prices currently available at https://www.binance.com/en/trade/BTC_USDT with "1m" and "Candles" selected on the top bar.”
  - ✓ settlement_time: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon) on the date specified in the title”
  - ✓ strike: “higher than the price specified in the title”
  - ✗ unverified strike: “44,000”
  - ⚠ No explicit procedure is stated for resolution if Binance experiences an outage, data unavailability, or retroactive price revision at the settlement time.
  - ⚠ Price precision is stated to be determined by the number of decimal places in the source, but the exact precision of the Binance BTC/USDT close price is not specified in the rules.
  - ⚠ The settlement is based on a single 1-minute candle close price, not an averaged window, but the candle itself represents a 1-minute interval (11:59–12:00 ET). It is unclear whether the 'Close' price could be affected by thin liquidity or anomalous prints within that specific candle.

**polymarket 7775526** — Will the price of Bitcoin be above $46,000 on December 19?
- Pays YES if: Pays YES if Binance BTC/USDT at 2026-12-19T17:00:00Z is above 46,000.00 (assembled from venue fields; not model text)
- Source **Binance BTC/USDT** · observation **2026-12-19T17:00:00Z** · window single print / not stated · extraction `structured+model` (fixture)
  - ✓ settlement_source: “The resolution source for this market is Binance, specifically the BTC/USDT "Close" prices currently available at https://www.binance.com/en/trade/BTC_USDT with "1m" and "Candles" selected on the top bar.”
  - ✓ settlement_time: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon) on the date specified in the title”
  - ✓ averaging_window: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon)”
  - ⚠ No explicit procedure is stated for resolution if Binance experiences an outage, data unavailability, or retroactive price revision at the settlement time.
  - ⚠ Price precision is stated to be determined by the number of decimal places in the source, but the exact precision of the Binance BTC/USDT close price is not specified in the rules.
  - ⚠ The settlement is based on a single 1-minute candle close price, not an averaged window, but the candle itself represents a 1-minute interval (11:59–12:00 ET). It is unclear whether the 'Close' price could be affected by thin liquidity or anomalous prints within that specific candle.

**Cross-venue settlement comparison**
- event:kalshi:KXBTCD-26DEC1817-T44999.99 vs event:polymarket:7775524: **related with differences** — settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT; observation times differ by 19.00 h (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints; strikes differ by 999.99

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | BTC-USD:perp:riverbit-testnet | 6.4370 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-mainnet | 0.1470 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-testnet | 0.1470 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDT:perp:okx | -4.4270 | bps | (mark / consensus - 1) * 1e4 |  |
| BTC consensus price |  | 44,277.20 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | BTC-USD:perp:riverbit-testnet | 1,877.33 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDC:perp:1024ex-mainnet | 6,357.77 | USDC notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDC:perp:1024ex-testnet | 6,227.47 | USDC notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDT:spot:binance | 1,456,712.28 | USDT notional | sum(price*size) for levels within mid*(1±10/1e4) | lower bound: the visible snapshot (100x100 levels) reaches only 3.0 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USD:perp:riverbit-testnet | 75,713.14 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) |  |
| two-sided depth within 50 bps of mid | BTC-USDC:perp:1024ex-mainnet | 30,384.16 | USDC notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (20x20 levels) reaches only 21.2 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USDC:perp:1024ex-testnet | 30,757.70 | USDC notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (20x20 levels) reaches only 21.4 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USDT:spot:binance | 1,456,712.28 | USDT notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (100x100 levels) reaches only 3.0 bps from mid |
| seconds since last oracle update | BTC-USD:oracle:chainlink-ethereum | 1,640.00 | seconds | as_of - updatedAt |  |
| oracle deviation from consensus | BTC-USD:oracle:chainlink-ethereum | -24.08 | bps | (oracle / consensus - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USD:perp:riverbit-testnet | 6.4820 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| 48-candle realized volatility | BTC-USD:perp:riverbit-testnet | 0.6988 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| 48-candle realized volatility | BTC-USDT:spot:binance | 0.7053 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| market buy slippage for 10,000 USD | BTC-USD:perp:riverbit-testnet | 22.90 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy slippage for 10,000 USD | BTC-USDC:perp:1024ex-mainnet | 11.78 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy slippage for 10,000 USD | BTC-USDC:perp:1024ex-testnet | 11.97 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy slippage for 10,000 USD | BTC-USDT:spot:binance | 0.5970 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy cost for 2,500 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0135 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 2,500 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0202 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 2,500 USD (shares × price) | event:polymarket:7775524 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 2,500 USD (shares × price) | event:polymarket:7775526 | 0.0253 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell slippage for 10,000 USD | BTC-USD:perp:riverbit-testnet | 18.18 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 10,000 USD | BTC-USDC:perp:1024ex-mainnet | 11.47 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 10,000 USD | BTC-USDC:perp:1024ex-testnet | 11.31 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 10,000 USD | BTC-USDT:spot:binance | 0.001 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell cost for 2,500 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0199 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 2,500 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0197 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 2,500 USD (shares × price) | event:polymarket:7775524 | 0.0233 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 2,500 USD (shares × price) | event:polymarket:7775526 | 0.0642 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap | book exhausted after 1,708.81 of 2,500.00; cost is for the visible part only |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775524 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775526 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | BTC-USD:perp:riverbit-testnet | 0.2250 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-mainnet | 4.5640 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-testnet | 4.5870 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDT:perp:okx | 0.0230 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDT:spot:binance | 0.002 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `thin_book` visible polymarket book for event:polymarket:7775526 cannot fill a 2,500 USD sell: only 1,708.81 USD available
- **info** `stale` event:polymarket:7775524: liquidity older than tolerance (worst liquidity: 247s > 120s); quotes used for pricing are fresh (last_price, yes_ask, yes_bid)
- **info** `stale` event:polymarket:7775526: liquidity older than tolerance (worst liquidity: 126s > 120s); quotes used for pricing are fresh (last_price, yes_ask, yes_bid)
- **info** `non_comparable` riverbit testnet mark_price for BTC is +6.4 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for BTC is -0.0 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for BTC is +0.1 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for BTC is +0.1 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
- **settlement_terms_differ** (info): event contracts on the same asset settle on different sources/times: settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT; observation times differ by 19.00 h (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints
  - possible: the venues reference different price indices (e.g. BRTI vs Binance BTC/USDT)
  - possible: different observation times make the probabilities non-comparable without adjustment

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
| event:kalshi:KXBTCD-26DEC1817-T44999.99 yes_bid becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.45 | 2026-12-18T10:39:05Z |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 yes_bid becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.45 | 2026-12-18T10:39:05Z |
| event:polymarket:7775524 gamma_best_bid becomes stale at 2026-12-18T10:35:12Z (tolerance 300s) | age_exceeds | 300.00 | 246.90 | 2026-12-18T10:35:12Z |
| event:polymarket:7775526 gamma_best_bid becomes stale at 2026-12-18T10:37:13Z (tolerance 300s) | age_exceeds | 300.00 | 125.95 | 2026-12-18T10:37:13Z |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 implied probability moves outside [0.245, 0.345] | outside | [0.2450, 0.3450] | 0.2950 |  |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 published rules change (sha256 9b7013004e2d…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 implied probability moves outside [0.125, 0.225] | outside | [0.1250, 0.2250] | 0.1750 |  |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 published rules change (sha256 bd60c3e0cbd3…) | changes | — | — |  |
| event:polymarket:7775524 implied probability moves outside [0.535, 0.635] | outside | [0.5350, 0.6350] | 0.5850 |  |
| event:polymarket:7775524 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| event:polymarket:7775526 implied probability moves outside [0.095, 0.195] | outside | [0.0950, 0.1950] | 0.1450 |  |
| event:polymarket:7775526 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| decision deadline 2026-12-19T16:00:00Z passes | at_or_after | — | — | 2026-12-19T16:00:00Z |

## Evidence verdict
**Sufficient** — Sufficient evidence: 5 requirement(s) met, 0 weak, 0 missing
- ✓ BTC: 5 agreeing mainnet prices across 4 venues
- ✓ BTC: realized volatility computed
- ✓ BTC: 4 two-sided order book(s)
- ✓ 4 event contract(s) with fresh quotes
- ✓ settlement source and time established for all 4 contracts

## Instruments
| id | status | resolution | requested by | note |
| --- | --- | --- | --- | --- |
| BTC-USD:oracle:chainlink-ethereum | resolved | registry | asset BTC | Chainlink BTC / USD (Ethereum mainnet, 0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c) |
| BTC-USD:perp:riverbit-testnet | resolved | registry | asset BTC | BTC perpetual (Riverbit testnet, max leverage 40x) |
| BTC-USDC:perp:1024ex-mainnet | resolved | registry | asset BTC | BTC-USDC perpetual (1024EX mainnet) |
| BTC-USDC:perp:1024ex-testnet | resolved | registry | asset BTC | BTC-USDC perpetual (1024EX testnet) |
| BTC-USDT:index:okx | resolved | registry | asset BTC | BTC-USDT index (OKX) |
| BTC-USDT:perp:okx | resolved | registry | asset BTC | BTC-USDT-SWAP perpetual swap (OKX) |
| BTC-USDT:spot:binance | resolved | registry | asset BTC | BTCUSDT spot (Binance, via data-api.binance.vision) |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 | resolved | explicit_request | instruments[0] | Bitcoin price on Dec 18, 2026? — $45,000 or above |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 | resolved | explicit_request | instruments[0] | Bitcoin price on Dec 18, 2026? — $45,500 or above |
| event:polymarket:7775524 | resolved | explicit_request | instruments[1] | Will the price of Bitcoin be above $44,000 on December 19? |
| event:polymarket:7775526 | resolved | explicit_request | instruments[1] | Will the price of Bitcoin be above $46,000 on December 19? |

## Sources
| source | resource | status | retrieved | latency | note |
| --- | --- | --- | --- | --- | --- |
| 1024ex | mainnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:34:04.449450Z |  |  |
| 1024ex | mainnet:perp:orderbook:BTC-USDC | fixture | 2026-12-18T10:34:04.780042Z |  |  |
| 1024ex | mainnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:34:04.360691Z |  |  |
| 1024ex | testnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:34:04.516036Z |  |  |
| 1024ex | testnet:perp:orderbook:BTC-USDC | fixture | 2026-12-18T10:34:04.918068Z |  |  |
| 1024ex | testnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:34:04.421242Z |  |  |
| binance | spot:24hr:BTCUSDT | fixture | 2026-12-18T10:34:04.664478Z |  |  |
| binance | spot:bookTicker:BTCUSDT | fixture | 2026-12-18T10:34:04.802681Z |  |  |
| binance | spot:depth:BTCUSDT:100 | fixture | 2026-12-18T10:34:04.943314Z |  |  |
| binance | spot:klines:BTCUSDT:1h:49 | fixture | 2026-12-18T10:34:05.366267Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:decimals | fixture | 2026-12-18T10:34:04.385145Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:description | fixture | 2026-12-18T10:34:04.257916Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:latestRoundData | fixture | 2026-12-18T10:34:04.496601Z |  |  |
| kalshi | event:KXBTCD-26DEC1817 | fixture | 2026-12-18T10:34:05.729223Z |  |  |
| kalshi | markets:KXBTCD:open | fixture | 2026-12-18T10:34:05.551094Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T44999.99 | fixture | 2026-12-18T10:34:05.699991Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T45499.99 | fixture | 2026-12-18T10:34:05.712118Z |  |  |
| okx | index:BTC-USDT | fixture | 2026-12-18T10:34:04.635934Z |  |  |
| okx | mark:BTC-USDT-SWAP | fixture | 2026-12-18T10:34:04.422976Z |  |  |
| okx | ticker:BTC-USDT-SWAP | fixture | 2026-12-18T10:34:04.260494Z |  |  |
| polymarket | event:bitcoin-above-on-december-19-2026 | fixture | 2026-12-18T10:34:05.665399Z |  |  |
| polymarket-clob | book:563560148952658309325922657671352202769142260973791674001257860872726904832 | fixture | 2026-12-18T10:34:06.008588Z |  |  |
| polymarket-clob | book:792317291715857945154508108866708154890870486342069224929778135575639883776 | fixture | 2026-12-18T10:34:06.015292Z |  |  |
| riverbit | testnet:candles:BTC:1h:48h | fixture | 2026-12-18T10:34:05.123087Z |  |  |
| riverbit | testnet:l2Book:BTC | fixture | 2026-12-18T10:34:04.917942Z |  |  |
| riverbit | testnet:metaAndAssetCtxs | fixture | 2026-12-18T10:34:04.677541Z |  |  |

## Notices
- ℹ️ **discovery_scope**: event discovery limited to the venues named in the request; not searched: 1024ex
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T10:34:04.257916Z … 2026-12-18T10:34:06.015292Z; nothing here is live
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus

## Provenance
- `obs:BTC-USD:oracle:chainlink-ethereum:oracle_price` = 44,170.5822 USD · fresh (27m) · conf 0.80 · chainlink [FIXTURE] · POST https://ethereum-rpc.publicnode.com {"id":1,"jsonrpc":"2.0","method":"eth_call","params":[{"data":"0xfeaf968c","to":"0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c"},"latest"]} · source ts 2026-12-18T10:06:59Z · retrieved 2026-12-18T10:34:04.496601Z · fixture chainlink/ethereum_0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c_latestRoundData.json · raw `latestRoundData.answer`=4417058220000
- `obs:BTC-USD:perp:riverbit-testnet:best_ask` = 44,350.0000 USD (testnet collateral) · fresh (15s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:34:04.433000Z · retrieved 2026-12-18T10:34:04.917942Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[1][0].px`=44350.0
- `obs:BTC-USD:perp:riverbit-testnet:best_bid` = 44,349.0000 USD (testnet collateral) · fresh (15s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:34:04.433000Z · retrieved 2026-12-18T10:34:04.917942Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[0][0].px`=44349.0
- `obs:BTC-USD:perp:riverbit-testnet:candle_last_close_1h` = 44,449.0000 USD · fresh (34m) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"req":{"coin":"BTC","endTime":1797590059000,"interval":"1h","startTime":1797417259000},"type":"candleSnapshot"} · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:34:05.123087Z · fixture riverbit/testnet_candles_BTC_1h_48h.json · raw `[47].c`=44449.0
- `obs:BTC-USD:perp:riverbit-testnet:mark_price` = 44,305.7000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].markPx`=44305.7
- `obs:BTC-USD:perp:riverbit-testnet:mid_price` = 44,349.5000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].midPx`=44349.5
- `obs:BTC-USD:perp:riverbit-testnet:oracle_price` = 44,277.0000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].oraclePx`=44277.0
- `obs:BTC-USDC:perp:1024ex-mainnet:best_ask` = 44,267.8000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44267.8
- `obs:BTC-USDC:perp:1024ex-mainnet:best_bid` = 44,249.2000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44249.2
- `obs:BTC-USDC:perp:1024ex-mainnet:index_price` = 44,277.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-mainnet:last_price` = 44,263.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44263.85
- `obs:BTC-USDC:perp:1024ex-mainnet:mark_price` = 44,277.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-testnet:best_ask` = 44,274.5810 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44274.581
- `obs:BTC-USDC:perp:1024ex-testnet:best_bid` = 44,254.8610 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44254.861
- `obs:BTC-USDC:perp:1024ex-testnet:index_price` = 44,277.8500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-testnet:last_price` = 44,276.6500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44276.65
- `obs:BTC-USDC:perp:1024ex-testnet:mark_price` = 44,277.8500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44277.85
- `obs:BTC-USDT:index:okx:index_price` = 44,277.2000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/index-tickers?instId=BTC-USDT · source ts 2026-12-18T10:34:03.542000Z · retrieved 2026-12-18T10:34:04.635934Z · fixture okx/index_BTC-USDT.json · raw `data[0].idxPx`=44277.2
- `obs:BTC-USDT:perp:okx:best_ask` = 44,259.2000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].askPx`=44259.2
- `obs:BTC-USDT:perp:okx:best_bid` = 44,259.1000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].bidPx`=44259.1
- `obs:BTC-USDT:perp:okx:last_price` = 44,259.1000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].last`=44259.1
- `obs:BTC-USDT:perp:okx:mark_price` = 44,257.6000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/mark-price?instType=SWAP&instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:04.357000Z · retrieved 2026-12-18T10:34:04.422976Z · fixture okx/mark_BTC-USDT-SWAP.json · raw `data[0].markPx`=44257.6
- `obs:BTC-USDT:spot:binance:best_ask` = 44,279.2200 USDT · fresh (14s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T10:34:04.802681Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `askPrice`=44279.22000000
- `obs:BTC-USDT:spot:binance:best_bid` = 44,279.2100 USDT · fresh (14s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T10:34:04.802681Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `bidPrice`=44279.21000000
- `obs:BTC-USDT:spot:binance:candle_last_close_1h` = 44,414.9500 USDT · fresh (34m) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=49&endTime=1797590059000 · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:34:05.366267Z · fixture binance/spot_klines_BTCUSDT_1h_49.json · raw `[47].4`=44414.95
- `obs:BTC-USDT:spot:binance:last_price` = 44,279.2200 USDT · fresh (15s) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=BTCUSDT · source ts 2026-12-18T10:34:04.004000Z · retrieved 2026-12-18T10:34:04.664478Z · fixture binance/spot_24hr_BTCUSDT.json · raw `lastPrice`=44279.22000000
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
- `obs:event:polymarket:7775524:gamma_best_ask` = 0.5800 probability (USDC per share) · fresh (4m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].bestAsk`=0.58
- `obs:event:polymarket:7775524:gamma_best_bid` = 0.5700 probability (USDC per share) · fresh (4m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].bestBid`=0.57
- `obs:event:polymarket:7775524:last_price` = 0.5900 probability (USDC per share) · fresh (4m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].lastTradePrice`=0.59
- `obs:event:polymarket:7775524:liquidity` = 33,914.2547 USDC · stale (4m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].liquidity`=33914.2547
- `obs:event:polymarket:7775524:volume_24h` = 25,994.1176 USDC · fresh (4m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].volume24hr`=25994.117584
- `obs:event:polymarket:7775524:yes_ask` = 0.5900 probability (USDC per share) · fresh (20s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=563560148952658309325922657671352202769142260973791674001257860872726904832 · source ts 2026-12-18T10:33:58.592000Z · retrieved 2026-12-18T10:34:06.008588Z · fixture polymarket-clob/book_563560148952658309325922657671352202769142260973791674001257860872726904832.json · raw `asks[best].price`=0.59
- `obs:event:polymarket:7775524:yes_bid` = 0.5800 probability (USDC per share) · fresh (20s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=563560148952658309325922657671352202769142260973791674001257860872726904832 · source ts 2026-12-18T10:33:58.592000Z · retrieved 2026-12-18T10:34:06.008588Z · fixture polymarket-clob/book_563560148952658309325922657671352202769142260973791674001257860872726904832.json · raw `bids[best].price`=0.58
- `obs:event:polymarket:7775526:gamma_best_ask` = 0.1600 probability (USDC per share) · fresh (2m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:32:13.048013Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].bestAsk`=0.16
- `obs:event:polymarket:7775526:gamma_best_bid` = 0.1500 probability (USDC per share) · fresh (2m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:32:13.048013Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].bestBid`=0.15
- `obs:event:polymarket:7775526:last_price` = 0.1500 probability (USDC per share) · fresh (2m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:32:13.048013Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].lastTradePrice`=0.15
- `obs:event:polymarket:7775526:liquidity` = 35,222.0274 USDC · stale (2m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:32:13.048013Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].liquidity`=35222.0274
- `obs:event:polymarket:7775526:volume_24h` = 27,287.2333 USDC · fresh (2m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:32:13.048013Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].volume24hr`=27287.233295
- `obs:event:polymarket:7775526:yes_ask` = 0.1500 probability (USDC per share) · fresh (15s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=792317291715857945154508108866708154890870486342069224929778135575639883776 · source ts 2026-12-18T10:34:04.468000Z · retrieved 2026-12-18T10:34:06.015292Z · fixture polymarket-clob/book_792317291715857945154508108866708154890870486342069224929778135575639883776.json · raw `asks[best].price`=0.15
- `obs:event:polymarket:7775526:yes_bid` = 0.1400 probability (USDC per share) · fresh (15s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=792317291715857945154508108866708154890870486342069224929778135575639883776 · source ts 2026-12-18T10:34:04.468000Z · retrieved 2026-12-18T10:34:06.015292Z · fixture polymarket-clob/book_792317291715857945154508108866708154890870486342069224929778135575639883776.json · raw `bids[best].price`=0.14

## Run metadata
- Request `mar-3eeeee2cb82e4aecafaa` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:34:19Z · started 2026-12-18T10:37:21.837756Z · 13 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=4)
- Code `a77a844ae6ce-dirty` · config `502be25d844af9e2` · input sha256 `4194b9d5ab6f758e…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:32:39.710764Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:08:39.102314Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:08:55.525951Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:34:55.709244Z
