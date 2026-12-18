# MarketGrid snapshot 🟡 partial
> **Question:** Show my BTC exposure picture across the Riverbit testnet perp, Binance spot and the Kalshi, Polymarket and 1024EX event contracts before my decision deadline. Is event pricing consistent with spot, and which feeds can I trust?
As of **2026-12-18T10:07:35Z** · valid until **2026-12-18T10:09:04Z** · data `fixture` · inference `fixture` · request `scenario-stale-binance`
**Evidence:** Sufficient evidence: 7 requirement(s) met, 0 weak, 0 missing

## Answer
BTC ~$44,252 consensus; event contracts split across venues with different settlement terms and stale feeds

As of 2026-12-18T10:07:35Z, the cross-venue BTC price consensus is $44,252.88 with dispersion of 21.2 bps. Mainnet feeds from Chainlink (oracle at $44,170.58, −18.6 bps), 1024ex (mark/index at $44,261.15, +1.9 bps), and OKX (index $44,264.4, mark $44,244.6) all agree, while the Binance spot book mid of $44,266.375 is flagged stale (7230 seconds old). Mainnet funding consensus is 4.204% APR, with 1024ex at 5.475% APR and OKX at 2.933% APR. Kalshi contracts settling at 2026-12-18T22:00:00Z via CF Benchmarks BRTI (60s averaging) price the $44,000 strike at 0.565 mid probability (reference 0.5823), while the comparable Polymarket $44,000 strike settling at 2026-12-19T17:00:00Z via Binance BTC/USDT single prints shows 0.585 mid probability (reference 0.5461). The 1024ex all-time-high contract trades at 0.003 mid with very thin liquidity. No agent reliability metrics are present in this snapshot.

Binance spot feed is stale by 7230 seconds (tolerance 120s); its book_mid and derived data should not be treated as live.

Kalshi and Polymarket contracts with similar $44,000 strikes settle on different sources (CF Benchmarks BRTI vs Binance BTC/USDT), different times (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z, 19 hours apart), and different averaging windows (60s vs single prints)—they are not fungible.

1024ex BTC-USDC perp books on both mainnet and testnet are thin, unable to fill a $25,000 order on either side; the 1024ex event contract book cannot fill a $1,000 order. The 1024ex index is self-referential (single internal component, not an external reference price).

Testnet prices from Riverbit and 1024ex are flagged non_comparable and are not usable as mainnet evidence; binance-futures and kalshi direct feeds are listed as unavailable.

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison

**BTC — price (USD-equivalent)**: consensus **44,252.88** (median of 4 fresh mainnet instruments (one value each); dispersion 21.2 bps; tolerance 50 bps)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| chainlink | mainnet | oracle_price | 44,170.58 | -18.6 | agrees | 36s | fixture |
| riverbit | testnet | mark_price | 44,254.80 | 0.4 | non_comparable (not counted) | 29s | fixture |
| riverbit | testnet | oracle_price | 44,231.80 | -4.8 | non_comparable (not counted) | 29s | fixture |
| 1024ex | mainnet | mark_price | 44,261.15 | 1.9 | agrees | 30s | fixture |
| 1024ex | mainnet | index_price | 44,261.15 | 1.9 | agrees (not counted) | 30s | fixture |
| 1024ex | testnet | mark_price | 44,261.15 | 1.9 | non_comparable (not counted) | 30s | fixture |
| 1024ex | testnet | index_price | 44,261.15 | 1.9 | non_comparable (not counted) | 30s | fixture |
| okx | mainnet | index_price | 44,264.40 | 2.6 | agrees | 30s | fixture |
| okx | mainnet | mark_price | 44,244.60 | -1.9 | agrees | 30s | fixture |
| binance | mainnet | book_mid | 44,266.38 | 3.1 | stale (not counted) | 120m | fixture |

**BTC — annualised funding**: consensus **4.20% APR** (median of 2 fresh mainnet venues; tolerance 1000 bps of APR, absolute)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| riverbit | testnet | funding_apr | 10.95% APR | 674.6 | non_comparable (not counted) | 29s | fixture |
| 1024ex | mainnet | funding_apr | 5.47% APR | 127.1 | agrees | 29s | fixture |
| 1024ex | testnet | funding_apr | 5.47% APR | 127.1 | non_comparable (not counted) | 30s | fixture |
| okx | mainnet | funding_apr | 2.93% APR | -127.1 | agrees | 90s | fixture |

## Event contracts
| venue | contract | condition | settles | source | bid | ask | mid | ref P | buy b/e |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1024ex-mainnet | 28357 | above | 2027-01-01T23:59:59Z | Binance BTC/USDT | 0.002 | 0.004 | 0.003 | — | 0.00402 |
| kalshi | KXBTCD-26DEC1817-T43499.99 | above 43,499.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.6900 | 0.7000 | 0.6950 | 0.7415 | 0.7147 |
| kalshi | KXBTCD-26DEC1817-T43999.99 | above 43,999.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.5600 | 0.5700 | 0.5650 | 0.5823 | 0.5872 |
| kalshi | KXBTCD-26DEC1817-T44499.99 | above 44,499.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.4200 | 0.4300 | 0.4250 | 0.4100 | 0.4472 |
| polymarket | 7775521 | above 42,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.8800 | 0.8900 | 0.8850 | 0.8901 | 0.9790 |
| polymarket | 7775524 | above 44,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.5800 | 0.5900 | 0.5850 | 0.5461 | 0.6490 |
| polymarket | 7775526 | above 46,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.1400 | 0.1500 | 0.1450 | 0.1722 | 0.1650 |

_ref P is a driftless lognormal reference from consensus spot and realized volatility, not a market quote._

## Settlement interpretation

**1024ex 28357** — Bitcoin all time high by December 31, 2026?
- Pays YES if: The contract pays YES if any Binance 1-minute candle for BTC/USDT between 16 December 2025 10:30 ET and 11:59 PM ET on December 31, 2026 has a final "High" price that is higher than any previous Binance 1-minute candle's "High" price on any prior date (i.e., BTC/USDT sets a new all-time high on Binance).
- Source **Binance BTC/USDT** · observation **2027-01-01T23:59:59Z** · window single print / not stated · extraction `structured+model` (fixture)
  - ✓ settlement_source: “The resolution source for this market is Binance, specifically the BTC/USDT "High" prices currently available at https://www.binance.com/en/trade/BTC_USDT with "1m" and "Candles" selected on the top bar.”
  - ✓ settlement_source: “Please note that this market is about the price according to Binance BTC/USDT, not according to other sources or spot markets.”
  - ✓ settlement_time: “any Binance 1 minute candle for BTC/USDT between 16 December '25 10:30 and 11:59PM ET on the date specified in the title”
  - ✓ outcome_condition: “This market will resolve to "Yes" if any Binance 1 minute candle for BTC/USDT between 16 December '25 10:30 and 11:59PM ET on the date specified in the title has a final "High" price that is higher than any previous Bina”
  - ⚠ Binance data-source outages, delistings, or maintenance windows are not addressed by the rules.
  - ⚠ No averaging window is specified; resolution is based on individual 1-minute candle high prints.
  - ⚠ No fixed numeric strike is specified; the threshold is a dynamic all-time high based on all prior Binance BTC/USDT 1-minute candle "High" prices, which is not determinable from the rules text alone.
  - ⚠ The rules reference 'any prior date' for the all-time high comparison but do not specify how far back or the exact starting candle for prior history.

**kalshi KXBTCD-26DEC1817-T43499.99** — Bitcoin price on Dec 18, 2026? — $43,500 or above
- Pays YES if: The contract resolves to YES if the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST on Dec 18, 2026 is above 43499.99.
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “at 5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract indicates can_close_early is true, but the rules_text does not specify the conditions or mechanics of early closure.
  - ⚠ The latest_expiration_time (2026-12-25T22:00:00Z) differs from the expected expiration, suggesting the contract could be delayed, but the rules_text does not describe conditions for delayed settlement.
  - ⚠ The rules_text does not address whether revised or corrected BRTI values after initial publication would affect settlement.
  - ⚠ The rules_text does not specify how the contract resolves in the event of a CF Benchmarks data-source outage or if fewer than 60 RTI prices are available during the averaging window.

**kalshi KXBTCD-26DEC1817-T43999.99** — Bitcoin price on Dec 18, 2026? — $44,000 or above
- Pays YES if: Pays YES if the 60-second average of CF Benchmarks BRTI at 2026-12-18T22:00:00Z is above 43,999.99 (assembled from venue fields; not model text)
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “at 5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract indicates can_close_early is true, but the rules_text does not specify the conditions or mechanics of early closure.
  - ⚠ The latest_expiration_time (2026-12-25T22:00:00Z) differs from the expected expiration, suggesting the contract could be delayed, but the rules_text does not describe conditions for delayed settlement.
  - ⚠ The rules_text does not address whether revised or corrected BRTI values after initial publication would affect settlement.
  - ⚠ The rules_text does not specify how the contract resolves in the event of a CF Benchmarks data-source outage or if fewer than 60 RTI prices are available during the averaging window.

**kalshi KXBTCD-26DEC1817-T44499.99** — Bitcoin price on Dec 18, 2026? — $44,500 or above
- Pays YES if: Pays YES if the 60-second average of CF Benchmarks BRTI at 2026-12-18T22:00:00Z is above 44,499.99 (assembled from venue fields; not model text)
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “at 5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract indicates can_close_early is true, but the rules_text does not specify the conditions or mechanics of early closure.
  - ⚠ The latest_expiration_time (2026-12-25T22:00:00Z) differs from the expected expiration, suggesting the contract could be delayed, but the rules_text does not describe conditions for delayed settlement.
  - ⚠ The rules_text does not address whether revised or corrected BRTI values after initial publication would affect settlement.
  - ⚠ The rules_text does not specify how the contract resolves in the event of a CF Benchmarks data-source outage or if fewer than 60 RTI prices are available during the averaging window.

**polymarket 7775521** — Will the price of Bitcoin be above $42,000 on December 19?
- Pays YES if: The Binance 1-minute candle for BTC/USDT closing at 12:00 ET (noon) on December 19, 2026 has a final "Close" price higher than $42,000.
- Source **Binance BTC/USDT** · observation **2026-12-19T17:00:00Z** · window single print / not stated · extraction `structured+model` (fixture)
  - ✓ settlement_source: “The resolution source for this market is Binance, specifically the BTC/USDT "Close" prices currently available at https://www.binance.com/en/trade/BTC_USDT with "1m" and "Candles" selected on the top bar.”
  - ✓ settlement_time: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon) on the date specified in the title”
  - ✓ strike: “higher than the price specified in the title”
  - ✗ unverified strike: “42,000”
  - ⚠ No explicit rule addresses what happens if Binance is down, the BTC/USDT pair is delisted, or the candle data is revised after initial publication.
  - ⚠ Price precision is stated to be determined by the number of decimal places in the source, but the exact precision of Binance BTC/USDT close prices is not specified in the rules.
  - ⚠ The settlement price is based on a single 1-minute candle close, not an averaging window, but the candle itself aggregates 60 seconds of trading; it is unclear whether the exact close print or some candle aggregation logic applies.

**polymarket 7775524** — Will the price of Bitcoin be above $44,000 on December 19?
- Pays YES if: Pays YES if Binance BTC/USDT at 2026-12-19T17:00:00Z is above 44,000.00 (assembled from venue fields; not model text)
- Source **Binance BTC/USDT** · observation **2026-12-19T17:00:00Z** · window single print / not stated · extraction `structured+model` (fixture)
  - ✓ settlement_source: “The resolution source for this market is Binance, specifically the BTC/USDT "Close" prices currently available at https://www.binance.com/en/trade/BTC_USDT with "1m" and "Candles" selected on the top bar.”
  - ✓ settlement_time: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon) on the date specified in the title”
  - ✓ averaging_window: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon)”
  - ⚠ No explicit rule addresses what happens if Binance is down, the BTC/USDT pair is delisted, or the candle data is revised after initial publication.
  - ⚠ Price precision is stated to be determined by the number of decimal places in the source, but the exact precision of Binance BTC/USDT close prices is not specified in the rules.
  - ⚠ The settlement price is based on a single 1-minute candle close, not an averaging window, but the candle itself aggregates 60 seconds of trading; it is unclear whether the exact close print or some candle aggregation logic applies.

**polymarket 7775526** — Will the price of Bitcoin be above $46,000 on December 19?
- Pays YES if: Pays YES if Binance BTC/USDT at 2026-12-19T17:00:00Z is above 46,000.00 (assembled from venue fields; not model text)
- Source **Binance BTC/USDT** · observation **2026-12-19T17:00:00Z** · window single print / not stated · extraction `structured+model` (fixture)
  - ✓ settlement_source: “The resolution source for this market is Binance, specifically the BTC/USDT "Close" prices currently available at https://www.binance.com/en/trade/BTC_USDT with "1m" and "Candles" selected on the top bar.”
  - ✓ settlement_time: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon) on the date specified in the title”
  - ✓ averaging_window: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon)”
  - ⚠ No explicit rule addresses what happens if Binance is down, the BTC/USDT pair is delisted, or the candle data is revised after initial publication.
  - ⚠ Price precision is stated to be determined by the number of decimal places in the source, but the exact precision of Binance BTC/USDT close prices is not specified in the rules.
  - ⚠ The settlement price is based on a single 1-minute candle close, not an averaging window, but the candle itself aggregates 60 seconds of trading; it is unclear whether the exact close print or some candle aggregation logic applies.

**Cross-venue settlement comparison**
- event:kalshi:KXBTCD-26DEC1817-T43999.99 vs event:polymarket:7775524: **related with differences** — settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT; observation times differ by 19.00 h (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | BTC-USD:perp:riverbit-testnet | 0.4350 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-mainnet | 1.8700 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-testnet | 1.8700 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDT:perp:okx | -1.8700 | bps | (mark / consensus - 1) * 1e4 |  |
| BTC consensus price |  | 44,252.88 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | BTC-USD:perp:riverbit-testnet | 245.47 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDC:perp:1024ex-mainnet | 6,748.62 | USDC notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDC:perp:1024ex-testnet | 6,211.55 | USDC notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDT:spot:binance | 1,862,177.43 | USDT notional | sum(price*size) for levels within mid*(1±10/1e4) | lower bound: the visible snapshot (100x100 levels) reaches only 3.7 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USD:perp:riverbit-testnet | 71,086.90 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) |  |
| two-sided depth within 50 bps of mid | BTC-USDC:perp:1024ex-mainnet | 29,264.94 | USDC notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (20x20 levels) reaches only 21.3 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USDC:perp:1024ex-testnet | 31,596.21 | USDC notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (20x20 levels) reaches only 21.2 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USDT:spot:binance | 1,862,177.43 | USDT notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (100x100 levels) reaches only 3.7 bps from mid |
| funding normalised to 8h | BTC-USD:perp:riverbit-testnet | 0.0001 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDC:perp:1024ex-mainnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDC:perp:1024ex-testnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDT:perp:okx | 2.68e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| annualised funding rate | BTC-USD:perp:riverbit-testnet | 0.1095 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDC:perp:1024ex-mainnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDC:perp:1024ex-testnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDT:perp:okx | 0.0293 | fraction per year | rate * (8760 / interval_hours) |  |
| seconds since last oracle update | BTC-USD:oracle:chainlink-ethereum | 36.00 | seconds | as_of - updatedAt |  |
| oracle deviation from consensus | BTC-USD:oracle:chainlink-ethereum | -18.60 | bps | (oracle / consensus - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USD:perp:riverbit-testnet | 5.2000 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| 48-candle realized volatility | BTC-USD:perp:riverbit-testnet | 0.6988 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| 48-candle realized volatility | BTC-USDT:spot:binance | 0.7053 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| market buy slippage for 25,000 USD | BTC-USD:perp:riverbit-testnet | 82.41 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy slippage for 25,000 USD | BTC-USDC:perp:1024ex-mainnet | 14.12 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 | book exhausted after 14,149.78 of 25,000.00; cost is for the visible part only |
| market buy slippage for 25,000 USD | BTC-USDC:perp:1024ex-testnet | 14.82 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 | book exhausted after 17,349.35 of 25,000.00; cost is for the visible part only |
| market buy slippage for 25,000 USD | BTC-USDT:spot:binance | 0.1350 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy cost for 1,000 USD (shares × price) | event:1024ex-mainnet:28357 | 0.0056 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap | book exhausted after 755.66 of 1,000.00; cost is for the visible part only |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T43999.99 | 0.0077 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0130 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775521 | 0.0121 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775524 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775526 | 0.0142 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell slippage for 25,000 USD | BTC-USD:perp:riverbit-testnet | 16.80 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 25,000 USD | BTC-USDC:perp:1024ex-mainnet | 14.50 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 | book exhausted after 15,115.16 of 25,000.00; cost is for the visible part only |
| market sell slippage for 25,000 USD | BTC-USDC:perp:1024ex-testnet | 13.99 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 | book exhausted after 14,246.87 of 25,000.00; cost is for the visible part only |
| market sell slippage for 25,000 USD | BTC-USDT:spot:binance | 0.001 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell cost for 1,000 USD (shares × price) | event:1024ex-mainnet:28357 | 0.002 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap | book exhausted after 218.56 of 1,000.00; cost is for the visible part only |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T43999.99 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775521 | 0.0055 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775524 | 0.0312 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775526 | 0.0232 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| bid/ask spread | event:1024ex-mainnet:28357 | 0.002 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T43999.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775521 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775524 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775526 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | BTC-USD:perp:riverbit-testnet | 0.2260 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-mainnet | 4.2940 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-testnet | 4.6270 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDT:perp:okx | 0.0230 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDT:spot:binance | 0.002 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `stale` BTC-USDT:spot:binance: best_ask, best_bid, candle_last_close_1h, last_price older than tolerance (worst last_price: 7230s > 120s)
- **warning** `synthetic_data` binance spot:24hr:BTCUSDT comes from a synthetic fixture, not a recording
- **warning** `synthetic_data` binance spot:bookTicker:BTCUSDT comes from a synthetic fixture, not a recording
- **warning** `synthetic_data` binance spot:depth:BTCUSDT:100 comes from a synthetic fixture, not a recording
- **warning** `synthetic_data` binance spot:klines:BTCUSDT:1h:49 comes from a synthetic fixture, not a recording
- **warning** `thin_book` visible 1024ex book for BTC-USDC:perp:1024ex-mainnet cannot fill a 25,000 USD buy: only 14,149.78 USD available
- **warning** `thin_book` visible 1024ex book for BTC-USDC:perp:1024ex-mainnet cannot fill a 25,000 USD sell: only 15,115.16 USD available
- **warning** `thin_book` visible 1024ex book for BTC-USDC:perp:1024ex-testnet cannot fill a 25,000 USD buy: only 17,349.35 USD available
- **warning** `thin_book` visible 1024ex book for BTC-USDC:perp:1024ex-testnet cannot fill a 25,000 USD sell: only 14,246.87 USD available
- **warning** `thin_book` visible 1024ex book for event:1024ex-mainnet:28357 cannot fill a 1,000 USD buy: only 755.66 USD available
- **warning** `thin_book` visible 1024ex book for event:1024ex-mainnet:28357 cannot fill a 1,000 USD sell: only 218.56 USD available
- **warning** `unavailable_source` binance-futures premiumIndex:BTCUSDT unavailable: no fixture recorded for this resource (data mode: fixture)
- **warning** `unavailable_source` kalshi orderbook:KXBTCD-26DEC1817-T43499.99 unavailable: no fixture recorded for this resource (data mode: fixture)
- **info** `stale` event:polymarket:7775521: gamma_best_ask, gamma_best_bid, last_price, liquidity older than tolerance (worst liquidity: 429s > 120s); quotes used for pricing are fresh (yes_ask, yes_bid)
- **info** `stale` event:polymarket:7775524: gamma_best_ask, gamma_best_bid, last_price, liquidity older than tolerance (worst liquidity: 429s > 120s); quotes used for pricing are fresh (yes_ask, yes_bid)
- **info** `stale` event:polymarket:7775526: gamma_best_ask, gamma_best_bid, last_price, liquidity older than tolerance (worst liquidity: 429s > 120s); quotes used for pricing are fresh (yes_ask, yes_bid)
- **info** `non_comparable` riverbit testnet mark_price for BTC is +0.4 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for BTC is -4.8 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for BTC is +1.9 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for BTC is +1.9 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
- **settlement_terms_differ** (info): event contracts on the same asset settle on different sources/times: settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT; observation times differ by 19.00 h (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints
  - possible: the venues reference different price indices (e.g. BRTI vs Binance BTC/USDT)
  - possible: different observation times make the probabilities non-comparable without adjustment

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| BTC consensus leaves [43,585.90, 44,919.85] (±2σ of a 60-minute move at realized vol 0.7053) | outside | [43,585.90, 44,919.85] | 44,252.88 |  |
| BTC-USD:oracle:chainlink-ethereum oracle_price becomes stale at 2026-12-18T11:11:59Z (tolerance 3900s) | age_exceeds | 3,900.00 | 36.00 | 2026-12-18T11:11:59Z |
| BTC-USD:perp:riverbit-testnet best_bid becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.66 | 2026-12-18T10:09:05Z |
| BTC-USDC:perp:1024ex-mainnet last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.68 | 2026-12-18T10:09:05Z |
| BTC-USDC:perp:1024ex-testnet last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.69 | 2026-12-18T10:09:05Z |
| BTC-USDT:index:okx index_price becomes stale at 2026-12-18T11:12:05Z (tolerance 3900s) | age_exceeds | 3,900.00 | 29.90 | 2026-12-18T11:12:05Z |
| BTC-USDT:perp:okx last_price becomes stale at 2026-12-18T10:09:04Z (tolerance 120s) | age_exceeds | 120.00 | 30.13 | 2026-12-18T10:09:04Z |
| event:1024ex-mainnet:28357 outcome_price:Yes becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.10 | 2026-12-18T10:12:06Z |
| event:kalshi:KXBTCD-26DEC1817-T43499.99 yes_bid becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.46 | 2026-12-18T10:12:06Z |
| event:kalshi:KXBTCD-26DEC1817-T43999.99 yes_bid becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.46 | 2026-12-18T10:12:06Z |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 yes_bid becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.46 | 2026-12-18T10:12:06Z |
| event:polymarket:7775521 yes_bid becomes stale at 2026-12-18T10:12:07Z (tolerance 300s) | age_exceeds | 300.00 | 27.94 | 2026-12-18T10:12:07Z |
| event:polymarket:7775524 yes_bid becomes stale at 2026-12-18T10:12:05Z (tolerance 300s) | age_exceeds | 300.00 | 29.18 | 2026-12-18T10:12:05Z |
| event:polymarket:7775526 yes_bid becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.60 | 2026-12-18T10:12:06Z |
| event:1024ex-mainnet:28357 implied probability moves outside [0.000, 0.053] | outside | [0, 0.0530] | 0.003 |  |
| event:1024ex-mainnet:28357 published rules change (sha256 3223acc7af0e…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T43499.99 implied probability moves outside [0.645, 0.745] | outside | [0.6450, 0.7450] | 0.6950 |  |
| event:kalshi:KXBTCD-26DEC1817-T43499.99 published rules change (sha256 e22305eeaab2…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T43999.99 implied probability moves outside [0.515, 0.615] | outside | [0.5150, 0.6150] | 0.5650 |  |
| event:kalshi:KXBTCD-26DEC1817-T43999.99 published rules change (sha256 fba41e8b27ce…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 implied probability moves outside [0.375, 0.475] | outside | [0.3750, 0.4750] | 0.4250 |  |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 published rules change (sha256 4a20b8766055…) | changes | — | — |  |
| event:polymarket:7775521 implied probability moves outside [0.835, 0.935] | outside | [0.8350, 0.9350] | 0.8850 |  |
| event:polymarket:7775521 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| event:polymarket:7775524 implied probability moves outside [0.535, 0.635] | outside | [0.5350, 0.6350] | 0.5850 |  |
| event:polymarket:7775524 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| event:polymarket:7775526 implied probability moves outside [0.095, 0.195] | outside | [0.0950, 0.1950] | 0.1450 |  |
| event:polymarket:7775526 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| BTC-USDC:perp:1024ex-mainnet funding changes sign (now +0.0548 APR) | < | 0 | 0.0548 |  |
| BTC-USDT:perp:okx funding changes sign (now +0.0293 APR) | < | 0 | 0.0293 |  |
| decision deadline 2026-12-18T21:00:00Z passes | at_or_after | — | — | 2026-12-18T21:00:00Z |

## Evidence verdict
**Sufficient** — Sufficient evidence: 7 requirement(s) met, 0 weak, 0 missing
- ✓ BTC: 4 agreeing mainnet prices across 3 venues
- ✓ BTC: fresh external mainnet oracle/index price
- ✓ BTC: 2 fresh mainnet funding rate(s)
- ✓ BTC: realized volatility computed
- ✓ BTC: 4 two-sided order book(s)
- ✓ 7 event contract(s) with fresh quotes
- ✓ settlement source and time established for all 7 contracts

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
| event:1024ex-mainnet:28357 | resolved | explicit_request | instruments[0] | Bitcoin all time high by December 31, 2026? (1024EX mainnet) |
| event:kalshi:KXBTCD-26DEC1817-T43499.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $43,500 or above |
| event:kalshi:KXBTCD-26DEC1817-T43999.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $44,000 or above |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $44,500 or above |
| event:polymarket:7775521 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $42,000 on December 19? |
| event:polymarket:7775524 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $44,000 on December 19? |
| event:polymarket:7775526 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $46,000 on December 19? |

## Sources
| source | resource | status | retrieved | latency | note |
| --- | --- | --- | --- | --- | --- |
| 1024ex | mainnet:perp:funding:BTC-USDC | fixture | 2026-12-18T10:07:05.660473Z |  |  |
| 1024ex | mainnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:07:05.458027Z |  |  |
| 1024ex | mainnet:perp:orderbook:BTC-USDC | fixture | 2026-12-18T10:07:05.844853Z |  |  |
| 1024ex | mainnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:07:05.366870Z |  |  |
| 1024ex | mainnet:prediction:market:28357 | fixture | 2026-12-18T10:07:06.822461Z |  |  |
| 1024ex | mainnet:prediction:orderbook:28357:0 | fixture | 2026-12-18T10:07:07.115982Z |  |  |
| 1024ex | mainnet:prediction:outcomes:28357 | fixture | 2026-12-18T10:07:06.942899Z |  |  |
| 1024ex | mainnet:prediction:stats:28357 | fixture | 2026-12-18T10:07:07.362711Z |  |  |
| 1024ex | testnet:perp:funding:BTC-USDC | fixture | 2026-12-18T10:07:05.655941Z |  |  |
| 1024ex | testnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:07:05.442595Z |  |  |
| 1024ex | testnet:perp:orderbook:BTC-USDC | fixture | 2026-12-18T10:07:05.835229Z |  |  |
| 1024ex | testnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:07:05.359863Z |  |  |
| binance | spot:24hr:BTCUSDT | fixture (synthetic) | 2026-12-18T08:07:05.651677Z |  |  |
| binance | spot:bookTicker:BTCUSDT | fixture (synthetic) | 2026-12-18T08:07:05.801043Z |  |  |
| binance | spot:depth:BTCUSDT:100 | fixture (synthetic) | 2026-12-18T08:07:05.928677Z |  |  |
| binance | spot:klines:BTCUSDT:1h:49 | fixture (synthetic) | 2026-12-18T08:07:06.337808Z |  |  |
| binance-futures | premiumIndex:BTCUSDT | unavailable | n/a |  | no fixture recorded for this resource (data mode: fixture) |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:decimals | fixture | 2026-12-18T10:07:05.369763Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:description | fixture | 2026-12-18T10:07:05.229169Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:latestRoundData | fixture | 2026-12-18T10:07:05.642572Z |  |  |
| kalshi | event:KXBTCD-26DEC1817 | fixture | 2026-12-18T10:07:06.915092Z |  |  |
| kalshi | markets:KXBTCD:open | fixture | 2026-12-18T10:07:06.535032Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T43499.99 | unavailable | n/a |  | no fixture recorded for this resource (data mode: fixture) |
| kalshi | orderbook:KXBTCD-26DEC1817-T43999.99 | fixture | 2026-12-18T10:07:06.832852Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T44499.99 | fixture | 2026-12-18T10:07:06.833818Z |  |  |
| okx | funding:BTC-USDT-SWAP | fixture | 2026-12-18T10:07:05.648738Z |  |  |
| okx | index:BTC-USDT | fixture | 2026-12-18T10:07:05.684540Z |  |  |
| okx | mark:BTC-USDT-SWAP | fixture | 2026-12-18T10:07:05.409155Z |  |  |
| okx | ticker:BTC-USDT-SWAP | fixture | 2026-12-18T10:07:05.260165Z |  |  |
| polymarket | event:bitcoin-above-on-december-18-2026 | fixture | 2026-12-18T10:07:06.687335Z |  |  |
| polymarket | event:bitcoin-above-on-december-19-2026 | fixture | 2026-12-18T10:07:06.688397Z |  |  |
| polymarket-clob | book:563560148952658309325922657671352202769142260973791674001257860872726904832 | fixture | 2026-12-18T10:07:06.947355Z |  |  |
| polymarket-clob | book:792317291715857945154508108866708154890870486342069224929778135575639883776 | fixture | 2026-12-18T10:07:06.939029Z |  |  |
| polymarket-clob | book:847503108774103564295670492822277485023119408734497100983737724999741472768 | fixture | 2026-12-18T10:07:07.176798Z |  |  |
| riverbit | testnet:candles:BTC:1h:48h | fixture | 2026-12-18T10:07:06.170653Z |  |  |
| riverbit | testnet:l2Book:BTC | fixture | 2026-12-18T10:07:05.958065Z |  |  |
| riverbit | testnet:metaAndAssetCtxs | fixture | 2026-12-18T10:07:05.744035Z |  |  |

## Notices
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T08:07:05.651677Z … 2026-12-18T10:07:07.362711Z; nothing here is live
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus
- ℹ️ **intent_note**: 'which feeds can I trust' is answered by per-value confidence, stale/conflict/non-comparable flags and the evidence verdict

## Provenance
- `obs:BTC-USD:oracle:chainlink-ethereum:oracle_price` = 44,170.5822 USD · fresh (36s) · conf 0.80 · chainlink [FIXTURE] · POST https://ethereum-rpc.publicnode.com {"id":1,"jsonrpc":"2.0","method":"eth_call","params":[{"data":"0xfeaf968c","to":"0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c"},"latest"]} · source ts 2026-12-18T10:06:59Z · retrieved 2026-12-18T10:07:05.642572Z · fixture chainlink/ethereum_0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c_latestRoundData.json · raw `latestRoundData.answer`=4417058220000
- `obs:BTC-USD:perp:riverbit-testnet:best_ask` = 44,308.0000 USD (testnet collateral) · fresh (30s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:07:05.335000Z · retrieved 2026-12-18T10:07:05.958065Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[1][0].px`=44308.0
- `obs:BTC-USD:perp:riverbit-testnet:best_bid` = 44,307.0000 USD (testnet collateral) · fresh (30s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:07:05.335000Z · retrieved 2026-12-18T10:07:05.958065Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[0][0].px`=44307.0
- `obs:BTC-USD:perp:riverbit-testnet:candle_last_close_1h` = 44,449.0000 USD · fresh (8m) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"req":{"coin":"BTC","endTime":1797588455000,"interval":"1h","startTime":1797415655000},"type":"candleSnapshot"} · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:07:06.170653Z · fixture riverbit/testnet_candles_BTC_1h_48h.json · raw `[47].c`=44449.0
- `obs:BTC-USD:perp:riverbit-testnet:funding_rate` = 1.25e-05 rate per 1.0h interval · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].funding`=0.0000125
- `obs:BTC-USD:perp:riverbit-testnet:mark_price` = 44,254.8000 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].markPx`=44254.8
- `obs:BTC-USD:perp:riverbit-testnet:mid_price` = 44,307.5000 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].midPx`=44307.5
- `obs:BTC-USD:perp:riverbit-testnet:open_interest` = 723.1712 BTC (contracts) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].openInterest`=723.17121
- `obs:BTC-USD:perp:riverbit-testnet:oracle_price` = 44,231.8000 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].oraclePx`=44231.8
- `obs:BTC-USDC:perp:1024ex-mainnet:best_ask` = 44,250.6000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44250.6
- `obs:BTC-USDC:perp:1024ex-mainnet:best_bid` = 44,231.6000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44231.6
- `obs:BTC-USDC:perp:1024ex-mainnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (29s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:07:05.501000Z · retrieved 2026-12-18T10:07:05.660473Z · fixture 1024ex/mainnet_perp_funding_BTC-USDC.json · raw `data.fundingRate`=0.00005
- `obs:BTC-USDC:perp:1024ex-mainnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (29s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:07:05.501000Z · retrieved 2026-12-18T10:07:05.660473Z · fixture 1024ex/mainnet_perp_funding_BTC-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:BTC-USDC:perp:1024ex-mainnet:index_price` = 44,261.1500 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44261.15
- `obs:BTC-USDC:perp:1024ex-mainnet:last_price` = 44,233.2500 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44233.25
- `obs:BTC-USDC:perp:1024ex-mainnet:mark_price` = 44,261.1500 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44261.15
- `obs:BTC-USDC:perp:1024ex-mainnet:open_interest` = 0.5953 BTC (base) · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.openInterest`=0.5953
- `obs:BTC-USDC:perp:1024ex-testnet:best_ask` = 44,256.6710 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44256.671
- `obs:BTC-USDC:perp:1024ex-testnet:best_bid` = 44,236.6060 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44236.606
- `obs:BTC-USDC:perp:1024ex-testnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:07:05.496000Z · retrieved 2026-12-18T10:07:05.655941Z · fixture 1024ex/testnet_perp_funding_BTC-USDC.json · raw `data.fundingRate`=0.00005
- `obs:BTC-USDC:perp:1024ex-testnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:07:05.496000Z · retrieved 2026-12-18T10:07:05.655941Z · fixture 1024ex/testnet_perp_funding_BTC-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:BTC-USDC:perp:1024ex-testnet:index_price` = 44,261.1500 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44261.15
- `obs:BTC-USDC:perp:1024ex-testnet:last_price` = 44,275.3500 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44275.35
- `obs:BTC-USDC:perp:1024ex-testnet:mark_price` = 44,261.1500 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44261.15
- `obs:BTC-USDC:perp:1024ex-testnet:open_interest` = 0.0084 BTC (base) · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.openInterest`=0.0084
- `obs:BTC-USDT:index:okx:index_price` = 44,264.4000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/index-tickers?instId=BTC-USDT · source ts 2026-12-18T10:07:05.101000Z · retrieved 2026-12-18T10:07:05.684540Z · fixture okx/index_BTC-USDT.json · raw `data[0].idxPx`=44264.4
- `obs:BTC-USDT:perp:okx:best_ask` = 44,244.0000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:07:04.866000Z · retrieved 2026-12-18T10:07:05.260165Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].askPx`=44244
- `obs:BTC-USDT:perp:okx:best_bid` = 44,243.9000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:07:04.866000Z · retrieved 2026-12-18T10:07:05.260165Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].bidPx`=44243.9
- `obs:BTC-USDT:perp:okx:funding_rate` = 2.68e-05 rate per 8.0h interval · fresh (90s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:06:04.754000Z · retrieved 2026-12-18T10:07:05.648738Z · fixture okx/funding_BTC-USDT-SWAP.json · raw `data[0].fundingRate`=0.0000267831043466
- `obs:BTC-USDT:perp:okx:last_price` = 44,244.0000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:07:04.866000Z · retrieved 2026-12-18T10:07:05.260165Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].last`=44244
- `obs:BTC-USDT:perp:okx:mark_price` = 44,244.6000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/mark-price?instType=SWAP&instId=BTC-USDT-SWAP · source ts 2026-12-18T10:07:05.340000Z · retrieved 2026-12-18T10:07:05.409155Z · fixture okx/mark_BTC-USDT-SWAP.json · raw `data[0].markPx`=44244.6
- `obs:BTC-USDT:spot:binance:best_ask` = 44,266.3800 USDT · stale (2.0h) · conf 0.10 · binance [FIXTURE, synthetic] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T08:07:05.801043Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `askPrice`=44266.38000000
- `obs:BTC-USDT:spot:binance:best_bid` = 44,266.3700 USDT · stale (2.0h) · conf 0.10 · binance [FIXTURE, synthetic] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T08:07:05.801043Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `bidPrice`=44266.37000000
- `obs:BTC-USDT:spot:binance:candle_last_close_1h` = 44,414.9500 USDT · stale (2.1h) · conf 0.11 · binance [FIXTURE, synthetic] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=49&endTime=1797588455000 · source ts 2026-12-18T07:59:59.999000Z · retrieved 2026-12-18T08:07:06.337808Z · fixture binance/spot_klines_BTCUSDT_1h_49.json · raw `[47].4`=44414.95
- `obs:BTC-USDT:spot:binance:last_price` = 44,266.3800 USDT · stale (2.0h) · conf 0.11 · binance [FIXTURE, synthetic] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=BTCUSDT · source ts 2026-12-18T08:07:05.010000Z · retrieved 2026-12-18T08:07:05.651677Z · fixture binance/spot_24hr_BTCUSDT.json · raw `lastPrice`=44266.38000000
- `obs:event:1024ex-mainnet:28357:outcome_price:No` = 0.5000 probability · fresh (28s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/outcomes · source ts 2026-12-18T10:07:06.896000Z · retrieved 2026-12-18T10:07:06.942899Z · fixture 1024ex/mainnet_prediction_outcomes_28357.json · raw `data[outcomeIndex=1].priceE6`=500000
- `obs:event:1024ex-mainnet:28357:outcome_price:Yes` = 0.5000 probability · fresh (28s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/outcomes · source ts 2026-12-18T10:07:06.896000Z · retrieved 2026-12-18T10:07:06.942899Z · fixture 1024ex/mainnet_prediction_outcomes_28357.json · raw `data[outcomeIndex=0].priceE6`=500000
- `obs:event:1024ex-mainnet:28357:total_volume` = 0 USDC · fresh (28s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/stats · source ts 2026-12-18T10:07:07.253000Z · retrieved 2026-12-18T10:07:07.362711Z · fixture 1024ex/mainnet_prediction_stats_28357.json · raw `data.totalVolumeE6`=0
- `obs:event:1024ex-mainnet:28357:volume_24h` = 0 USDC · fresh (28s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/stats · source ts 2026-12-18T10:07:07.253000Z · retrieved 2026-12-18T10:07:07.362711Z · fixture 1024ex/mainnet_prediction_stats_28357.json · raw `data.volume24hE6`=0
- `obs:event:1024ex-mainnet:28357:yes_ask` = 0.004 probability (Yes) · fresh (28s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/orderbook?outcomeIndex=0 · source ts 2026-12-18T10:07:07.006297Z · retrieved 2026-12-18T10:07:07.115982Z · fixture 1024ex/mainnet_prediction_orderbook_28357_0.json · raw `data.asks[0].price`=0.004
- `obs:event:1024ex-mainnet:28357:yes_bid` = 0.002 probability (Yes) · fresh (28s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/orderbook?outcomeIndex=0 · source ts 2026-12-18T10:07:07.006297Z · retrieved 2026-12-18T10:07:07.115982Z · fixture 1024ex/mainnet_prediction_orderbook_28357_0.json · raw `data.bids[0].price`=0.002
- `obs:event:kalshi:KXBTCD-26DEC1817-T43499.99:last_price` = 0.7000 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43499.99].last_price_dollars`=0.7000
- `obs:event:kalshi:KXBTCD-26DEC1817-T43499.99:open_interest` = 59,047.5500 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43499.99].open_interest_fp`=59047.55
- `obs:event:kalshi:KXBTCD-26DEC1817-T43499.99:volume_24h` = 83,759.2100 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43499.99].volume_24h_fp`=83759.21
- `obs:event:kalshi:KXBTCD-26DEC1817-T43499.99:yes_ask` = 0.7000 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43499.99].yes_ask_dollars`=0.7000
- `obs:event:kalshi:KXBTCD-26DEC1817-T43499.99:yes_bid` = 0.6900 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43499.99].yes_bid_dollars`=0.6900
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:last_price` = 0.5900 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].last_price_dollars`=0.5900
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:open_interest` = 46,030.4600 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].open_interest_fp`=46030.46
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:volume_24h` = 40,473.1700 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].volume_24h_fp`=40473.17
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:yes_ask` = 0.5700 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].yes_ask_dollars`=0.5700
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:yes_bid` = 0.5600 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].yes_bid_dollars`=0.5600
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:last_price` = 0.4700 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].last_price_dollars`=0.4700
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:open_interest` = 54,391.6500 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].open_interest_fp`=54391.65
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:volume_24h` = 106,466.6200 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].volume_24h_fp`=106466.62
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:yes_ask` = 0.4300 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].yes_ask_dollars`=0.4300
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:yes_bid` = 0.4200 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].yes_bid_dollars`=0.4200
- `obs:event:polymarket:7775521:gamma_best_ask` = 0.9100 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].bestAsk`=0.91
- `obs:event:polymarket:7775521:gamma_best_bid` = 0.9000 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].bestBid`=0.9
- `obs:event:polymarket:7775521:last_price` = 0.9300 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].lastTradePrice`=0.93
- `obs:event:polymarket:7775521:liquidity` = 34,613.8932 USDC · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].liquidity`=34613.8932
- `obs:event:polymarket:7775521:volume_24h` = 11,827.0828 USDC · fresh (7m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].volume24hr`=11827.082801
- `obs:event:polymarket:7775521:yes_ask` = 0.8900 probability (USDC per share) · fresh (28s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=847503108774103564295670492822277485023119408734497100983737724999741472768 · source ts 2026-12-18T10:07:07.060000Z · retrieved 2026-12-18T10:07:07.176798Z · fixture polymarket-clob/book_847503108774103564295670492822277485023119408734497100983737724999741472768.json · raw `asks[best].price`=0.89
- `obs:event:polymarket:7775521:yes_bid` = 0.8800 probability (USDC per share) · fresh (28s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=847503108774103564295670492822277485023119408734497100983737724999741472768 · source ts 2026-12-18T10:07:07.060000Z · retrieved 2026-12-18T10:07:07.176798Z · fixture polymarket-clob/book_847503108774103564295670492822277485023119408734497100983737724999741472768.json · raw `bids[best].price`=0.88
- `obs:event:polymarket:7775524:gamma_best_ask` = 0.6200 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].bestAsk`=0.62
- `obs:event:polymarket:7775524:gamma_best_bid` = 0.6100 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].bestBid`=0.61
- `obs:event:polymarket:7775524:last_price` = 0.6200 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].lastTradePrice`=0.62
- `obs:event:polymarket:7775524:liquidity` = 31,849.8922 USDC · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].liquidity`=31849.8922
- `obs:event:polymarket:7775524:volume_24h` = 25,682.1176 USDC · fresh (7m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775524].volume24hr`=25682.117584
- `obs:event:polymarket:7775524:yes_ask` = 0.5900 probability (USDC per share) · fresh (29s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=563560148952658309325922657671352202769142260973791674001257860872726904832 · source ts 2026-12-18T10:07:05.819000Z · retrieved 2026-12-18T10:07:06.947355Z · fixture polymarket-clob/book_563560148952658309325922657671352202769142260973791674001257860872726904832.json · raw `asks[best].price`=0.59
- `obs:event:polymarket:7775524:yes_bid` = 0.5800 probability (USDC per share) · fresh (29s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=563560148952658309325922657671352202769142260973791674001257860872726904832 · source ts 2026-12-18T10:07:05.819000Z · retrieved 2026-12-18T10:07:06.947355Z · fixture polymarket-clob/book_563560148952658309325922657671352202769142260973791674001257860872726904832.json · raw `bids[best].price`=0.58
- `obs:event:polymarket:7775526:gamma_best_ask` = 0.1700 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].bestAsk`=0.17
- `obs:event:polymarket:7775526:gamma_best_bid` = 0.1600 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].bestBid`=0.16
- `obs:event:polymarket:7775526:last_price` = 0.1700 probability (USDC per share) · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].lastTradePrice`=0.17
- `obs:event:polymarket:7775526:liquidity` = 33,702.7317 USDC · stale (7m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].liquidity`=33702.7317
- `obs:event:polymarket:7775526:volume_24h` = 23,315.0259 USDC · fresh (7m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:00:25.714651Z · retrieved 2026-12-18T10:07:06.688397Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775526].volume24hr`=23315.025853
- `obs:event:polymarket:7775526:yes_ask` = 0.1500 probability (USDC per share) · fresh (29s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=792317291715857945154508108866708154890870486342069224929778135575639883776 · source ts 2026-12-18T10:07:06.397000Z · retrieved 2026-12-18T10:07:06.939029Z · fixture polymarket-clob/book_792317291715857945154508108866708154890870486342069224929778135575639883776.json · raw `asks[best].price`=0.15
- `obs:event:polymarket:7775526:yes_bid` = 0.1400 probability (USDC per share) · fresh (29s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=792317291715857945154508108866708154890870486342069224929778135575639883776 · source ts 2026-12-18T10:07:06.397000Z · retrieved 2026-12-18T10:07:06.939029Z · fixture polymarket-clob/book_792317291715857945154508108866708154890870486342069224929778135575639883776.json · raw `bids[best].price`=0.14

## Run metadata
- Request `scenario-stale-binance` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:07:35Z · started 2026-12-18T10:26:17.009258Z · 27 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=5)
- Code `b87d2ffc0079-dirty` · config `07695c8e053a3b1c` · input sha256 `63474c61f971e910…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:05:40.904567Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:07:33.265806Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:07:22.347841Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:10:41.039089Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:26:14.956274Z
