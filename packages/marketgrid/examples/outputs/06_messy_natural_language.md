# MarketGrid snapshot 🟡 partial
> **Question:** yo whats btc doing on riverbit vs binance rn?? funding looking crazy?? also what are kalshi odds btc closes above 45k today, need an answer before 4pm ET. should i long?
As of **2026-12-18T10:07:35Z** · valid until **2026-12-18T10:09:04Z** · data `fixture` · inference `fixture` · request `mar-eb9cc4cd07164f8581a0`
**Evidence:** Sufficient evidence: 5 requirement(s) met, 0 weak, 0 missing

## Answer
BTC ~$44,261 across venues; funding elevated on 1024ex; Kalshi ≥$45k mid at 0.275

As of 2026-12-18T10:07:35Z, BTC cross-venue consensus price is 44261.15 USD with a dispersion of 21.64 bps. Mainnet feeds from 1024ex, OKX, Binance, and Chainlink all agree within that range, while Riverbit testnet prices (mark 44254.8, oracle 44231.8) are flagged as non-comparable. Annualised funding on mainnet runs at 5.475% APR on 1024ex and 2.933% APR on OKX, against a consensus of 4.204% APR; Riverbit testnet shows 10.95% APR but is not mainnet evidence. Kalshi's contract for BTC ≥$45,000 (KXBTCD-26DEC1817-T44999.99) settling at 2026-12-18T22:00:00Z via CF Benchmarks BRTI shows a yes_mid of 0.275. Polymarket's ≥$44,000 contract (7775524) settling at 2026-12-19T17:00:00Z via Binance BTC/USDT has a yes_mid of 0.585. The decision deadline is 2026-12-18T21:00:00Z, and evidence is flagged as sufficient.

Event contracts settle on different sources and times: Kalshi uses CF Benchmarks BRTI with a 60s averaging window at 2026-12-18T22:00:00Z while Polymarket uses Binance BTC/USDT single prints at 2026-12-19T17:00:00Z — a 19-hour gap.

Polymarket contracts (7775521, 7775524, 7775526) have stale gamma_best_ask, gamma_best_bid, last_price, and liquidity fields (worst 429s vs 120s tolerance), though yes_ask/yes_bid quotes are fresh.

1024ex mainnet and testnet BTC-USDC indexes are self-referential (single component '1024_internal'), not an external reference price; and the 1024ex testnet event book for 990276060 is thin — only 821.34 USD visible on the buy side vs a 1,000 USD fill.

Chainlink oracle deviates -20.5 bps from consensus (44170.58 vs 44261.15); Riverbit testnet data is non-comparable to mainnet. Binance-futures feed is unavailable.

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison

**BTC — price (USD-equivalent)**: consensus **44,261.15** (median of 5 fresh mainnet instruments (one value each); dispersion 21.6 bps; tolerance 50 bps)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| chainlink | mainnet | oracle_price | 44,170.58 | -20.5 | agrees | 36s | fixture |
| riverbit | testnet | mark_price | 44,254.80 | -1.4 | non_comparable (not counted) | 29s | fixture |
| riverbit | testnet | oracle_price | 44,231.80 | -6.6 | non_comparable (not counted) | 29s | fixture |
| 1024ex | mainnet | mark_price | 44,261.15 | 0.0 | agrees | 30s | fixture |
| 1024ex | mainnet | index_price | 44,261.15 | 0.0 | agrees (not counted) | 30s | fixture |
| 1024ex | testnet | mark_price | 44,261.15 | 0.0 | non_comparable (not counted) | 30s | fixture |
| 1024ex | testnet | index_price | 44,261.15 | 0.0 | non_comparable (not counted) | 30s | fixture |
| okx | mainnet | index_price | 44,264.40 | 0.7 | agrees | 30s | fixture |
| okx | mainnet | mark_price | 44,244.60 | -3.7 | agrees | 30s | fixture |
| binance | mainnet | book_mid | 44,266.38 | 1.2 | agrees | 29s | fixture |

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
| 1024ex-testnet | 990276060 | up_or_down | 2026-12-18T10:10:00Z | Chainlink | 0.2740 | 0.3080 | 0.2910 | — | 0.3080 |
| 1024ex-testnet | 990276061 | up_or_down | 2026-12-18T10:15:00Z | Chainlink | 0.4970 | 0.5020 | 0.4995 | — | 0.5020 |
| kalshi | KXBTCD-26DEC1817-T44499.99 | above 44,499.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.4200 | 0.4300 | 0.4250 | 0.4128 | 0.4472 |
| kalshi | KXBTCD-26DEC1817-T44999.99 | above 44,999.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.2700 | 0.2800 | 0.2750 | 0.2577 | 0.2942 |
| kalshi | KXBTCD-26DEC1817-T45499.99 | above 45,499.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.1700 | 0.1800 | 0.1750 | 0.1410 | 0.1904 |
| polymarket | 7775521 | above 42,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.8800 | 0.8900 | 0.8850 | 0.8909 | 0.9790 |
| polymarket | 7775524 | above 44,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.5800 | 0.5900 | 0.5850 | 0.5479 | 0.6490 |
| polymarket | 7775526 | above 46,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.1400 | 0.1500 | 0.1450 | 0.1733 | 0.1650 |

_ref P is a driftless lognormal reference from consensus spot and realized volatility, not a market quote._

## Settlement interpretation

**1024ex 990276060** — Bitcoin Up or Down - December 18, 5:05AM-5:10AM ET
- Pays YES if: The contract resolves to "Up" (YES for Up) if the 60-second TWAP of Bitcoin (BTC/USD) from Chainlink at the end of the specified time range (5:10 AM ET) is greater than or equal to the 60-second TWAP at the beginning of that range (5:05 AM ET); otherwise it resolves to "Down".
- Source **Chainlink** · observation **2026-12-18T10:10:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “The resolution source for this market is information from Chainlink, specifically the BTC/USD TWAP data stream available at https://data.chain.link/streams/btc-usd-twap-60s-streams.”
  - ✓ averaging_window: “the 60-second time-weighted average price (TWAP) of Bitcoin, generated by Chainlink”
  - ✓ outcome_condition: “This market will resolve to "Up" if the 60-second time-weighted average price (TWAP) of Bitcoin, generated by Chainlink, at the end of the specified time range is greater than or equal to the 60-second TWAP at the beginn”
  - ✗ unverified settlement_time: “Bitcoin Up or Down - December 18, 5:05AM-5:10AM ET”
  - ⚠ Rules do not specify exact behavior if the Chainlink data stream is unavailable or experiences an outage during the settlement window.
  - ⚠ Rules do not specify how data revisions or corrections to the Chainlink TWAP stream would be handled after initial resolution.
  - ⚠ The exact timestamps at which the 'beginning' and 'end' TWAPs are sampled are implied by the description (5:05 AM and 5:10 AM ET) but not explicitly stated in the rules_text itself.
  - ⚠ The strike is not a fixed numeric value; it is determined dynamically by the 60-second TWAP at the beginning of the time range (5:05 AM ET on December 18, 2026).

**1024ex 990276061** — Bitcoin Up or Down - December 18, 5:10AM-5:15AM ET
- Pays YES if: The contract resolves to "Up" (YES for Up) if the 60-second TWAP of Bitcoin (BTC/USD) from Chainlink at the end of the specified time range (5:15 AM ET) is greater than or equal to the 60-second TWAP at the beginning of that range (5:10 AM ET); otherwise it resolves to "Down".
- Source **Chainlink** · observation **2026-12-18T10:15:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “The resolution source for this market is information from Chainlink, specifically the BTC/USD TWAP data stream available at https://data.chain.link/streams/btc-usd-twap-60s-streams.”
  - ✓ averaging_window: “the 60-second time-weighted average price (TWAP) of Bitcoin, generated by Chainlink”
  - ✓ outcome_condition: “This market will resolve to "Up" if the 60-second time-weighted average price (TWAP) of Bitcoin, generated by Chainlink, at the end of the specified time range is greater than or equal to the 60-second TWAP at the beginn”
  - ✗ unverified settlement_time: “Bitcoin Up or Down - December 18, 5:10AM-5:15AM ET”
  - ⚠ It is unclear whether the 60-second TWAP is centered on or ends at the boundary timestamps (5:10 AM and 5:15 AM ET).
  - ⚠ No explicit handling is described for Chainlink data stream outages or delayed/revised data.
  - ⚠ The rules do not specify an explicit numeric strike; the comparison is between two TWAP readings at the beginning and end of the time range.
  - ⚠ The rules text refers to 'the specified time range' but does not explicitly define the start (5:10 AM ET) and end (5:15 AM ET) times — these are only inferred from the description/title in structured_fields.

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
- event:1024ex-testnet:990276060 vs event:kalshi:KXBTCD-26DEC1817-T44499.99: **not comparable** — settlement sources differ: Chainlink vs CF Benchmarks BRTI; observation times differ by 11.83 h (2026-12-18T10:10:00Z vs 2026-12-18T22:00:00Z); payoff conditions differ (up_or_down vs above)
- event:1024ex-testnet:990276060 vs event:polymarket:7775524: **not comparable** — settlement sources differ: Chainlink vs Binance BTC/USDT; observation times differ by 30.83 h (2026-12-18T10:10:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints; payoff conditions differ (up_or_down vs above)
- event:kalshi:KXBTCD-26DEC1817-T44499.99 vs event:polymarket:7775524: **related with differences** — settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT; observation times differ by 19.00 h (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints; strikes differ by 499.99

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | BTC-USD:perp:riverbit-testnet | -1.4350 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-mainnet | 0 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-testnet | 0 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDT:perp:okx | -3.7390 | bps | (mark / consensus - 1) * 1e4 |  |
| BTC consensus price |  | 44,261.15 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | BTC-USD:perp:riverbit-testnet | 245.47 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 50 bps of mid | BTC-USD:perp:riverbit-testnet | 71,086.90 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) |  |
| funding normalised to 8h | BTC-USD:perp:riverbit-testnet | 0.0001 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDC:perp:1024ex-mainnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDC:perp:1024ex-testnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDT:perp:okx | 2.68e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| annualised funding rate | BTC-USD:perp:riverbit-testnet | 0.1095 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDC:perp:1024ex-mainnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDC:perp:1024ex-testnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDT:perp:okx | 0.0293 | fraction per year | rate * (8760 / interval_hours) |  |
| seconds since last oracle update | BTC-USD:oracle:chainlink-ethereum | 36.00 | seconds | as_of - updatedAt |  |
| oracle deviation from consensus | BTC-USD:oracle:chainlink-ethereum | -20.46 | bps | (oracle / consensus - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USD:perp:riverbit-testnet | 5.2000 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| 48-candle realized volatility | BTC-USD:perp:riverbit-testnet | 0.6988 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| 48-candle realized volatility | BTC-USDT:spot:binance | 0.7053 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| market buy slippage for 10,000 USD | BTC-USD:perp:riverbit-testnet | 20.80 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy cost for 1,000 USD (shares × price) | event:1024ex-testnet:990276060 | 0.0378 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap | book exhausted after 821.34 of 1,000.00; cost is for the visible part only |
| market buy cost for 1,000 USD (shares × price) | event:1024ex-testnet:990276061 | 0.0182 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0130 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0210 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0089 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775521 | 0.0121 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775524 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775526 | 0.0142 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell slippage for 10,000 USD | BTC-USD:perp:riverbit-testnet | 14.96 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell cost for 1,000 USD (shares × price) | event:1024ex-testnet:990276060 | 0.0281 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:1024ex-testnet:990276061 | 0.0207 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0149 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775521 | 0.0055 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775524 | 0.0312 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775526 | 0.0232 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| bid/ask spread | event:1024ex-testnet:990276060 | 0.0340 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:1024ex-testnet:990276061 | 0.005 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T45499.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775521 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775524 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775526 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | BTC-USD:perp:riverbit-testnet | 0.2260 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-mainnet | 4.2950 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-testnet | 4.5350 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDT:perp:okx | 0.0230 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDT:spot:binance | 0.002 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `thin_book` visible 1024ex book for event:1024ex-testnet:990276060 cannot fill a 1,000 USD buy: only 821.34 USD available
- **warning** `unavailable_source` binance-futures premiumIndex:BTCUSDT unavailable: no fixture recorded for this resource (data mode: fixture)
- **info** `stale` event:polymarket:7775521: gamma_best_ask, gamma_best_bid, last_price, liquidity older than tolerance (worst liquidity: 429s > 120s); quotes used for pricing are fresh (yes_ask, yes_bid)
- **info** `stale` event:polymarket:7775524: gamma_best_ask, gamma_best_bid, last_price, liquidity older than tolerance (worst liquidity: 429s > 120s); quotes used for pricing are fresh (yes_ask, yes_bid)
- **info** `stale` event:polymarket:7775526: gamma_best_ask, gamma_best_bid, last_price, liquidity older than tolerance (worst liquidity: 429s > 120s); quotes used for pricing are fresh (yes_ask, yes_bid)
- **info** `non_comparable` riverbit testnet mark_price for BTC is -1.4 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for BTC is -6.6 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for BTC is +0.0 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for BTC is +0.0 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
- **settlement_terms_differ** (info): event contracts on the same asset settle on different sources/times: settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT; observation times differ by 19.00 h (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints
  - possible: the venues reference different price indices (e.g. BRTI vs Binance BTC/USDT)
  - possible: different observation times make the probabilities non-comparable without adjustment

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| BTC consensus leaves [43,594.05, 44,928.25] (±2σ of a 60-minute move at realized vol 0.7053) | outside | [43,594.05, 44,928.25] | 44,261.15 |  |
| BTC-USD:oracle:chainlink-ethereum oracle_price becomes stale at 2026-12-18T11:11:59Z (tolerance 3900s) | age_exceeds | 3,900.00 | 36.00 | 2026-12-18T11:11:59Z |
| BTC-USD:perp:riverbit-testnet best_bid becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.66 | 2026-12-18T10:09:05Z |
| BTC-USDC:perp:1024ex-mainnet last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.68 | 2026-12-18T10:09:05Z |
| BTC-USDC:perp:1024ex-testnet last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.69 | 2026-12-18T10:09:05Z |
| BTC-USDT:index:okx index_price becomes stale at 2026-12-18T11:12:05Z (tolerance 3900s) | age_exceeds | 3,900.00 | 29.90 | 2026-12-18T11:12:05Z |
| BTC-USDT:perp:okx last_price becomes stale at 2026-12-18T10:09:04Z (tolerance 120s) | age_exceeds | 120.00 | 30.13 | 2026-12-18T10:09:04Z |
| BTC-USDT:spot:binance last_price becomes stale at 2026-12-18T10:09:05Z (tolerance 120s) | age_exceeds | 120.00 | 29.99 | 2026-12-18T10:09:05Z |
| event:1024ex-testnet:990276060 outcome_price:Up becomes stale at 2026-12-18T10:12:13Z (tolerance 300s) | age_exceeds | 300.00 | 21.47 | 2026-12-18T10:12:13Z |
| event:1024ex-testnet:990276061 outcome_price:Up becomes stale at 2026-12-18T10:12:13Z (tolerance 300s) | age_exceeds | 300.00 | 21.60 | 2026-12-18T10:12:13Z |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 yes_bid becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.46 | 2026-12-18T10:12:06Z |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 yes_bid becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.46 | 2026-12-18T10:12:06Z |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 yes_bid becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.46 | 2026-12-18T10:12:06Z |
| event:polymarket:7775521 yes_bid becomes stale at 2026-12-18T10:12:07Z (tolerance 300s) | age_exceeds | 300.00 | 27.94 | 2026-12-18T10:12:07Z |
| event:polymarket:7775524 yes_bid becomes stale at 2026-12-18T10:12:05Z (tolerance 300s) | age_exceeds | 300.00 | 29.18 | 2026-12-18T10:12:05Z |
| event:polymarket:7775526 yes_bid becomes stale at 2026-12-18T10:12:06Z (tolerance 300s) | age_exceeds | 300.00 | 28.60 | 2026-12-18T10:12:06Z |
| event:1024ex-testnet:990276060 implied probability moves outside [0.241, 0.341] | outside | [0.2410, 0.3410] | 0.2910 |  |
| event:1024ex-testnet:990276060 published rules change (sha256 86af274cb992…) | changes | — | — |  |
| event:1024ex-testnet:990276061 implied probability moves outside [0.450, 0.549] | outside | [0.4495, 0.5495] | 0.4995 |  |
| event:1024ex-testnet:990276061 published rules change (sha256 86af274cb992…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 implied probability moves outside [0.375, 0.475] | outside | [0.3750, 0.4750] | 0.4250 |  |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 published rules change (sha256 4a20b8766055…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 implied probability moves outside [0.225, 0.325] | outside | [0.2250, 0.3250] | 0.2750 |  |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 published rules change (sha256 9b7013004e2d…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 implied probability moves outside [0.125, 0.225] | outside | [0.1250, 0.2250] | 0.1750 |  |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 published rules change (sha256 bd60c3e0cbd3…) | changes | — | — |  |
| event:polymarket:7775521 implied probability moves outside [0.835, 0.935] | outside | [0.8350, 0.9350] | 0.8850 |  |
| event:polymarket:7775521 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| event:polymarket:7775524 implied probability moves outside [0.535, 0.635] | outside | [0.5350, 0.6350] | 0.5850 |  |
| event:polymarket:7775524 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| event:polymarket:7775526 implied probability moves outside [0.095, 0.195] | outside | [0.0950, 0.1950] | 0.1450 |  |
| event:polymarket:7775526 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| BTC-USDC:perp:1024ex-mainnet funding changes sign (now +0.0548 APR) | < | 0 | 0.0548 |  |
| BTC-USDT:perp:okx funding changes sign (now +0.0293 APR) | < | 0 | 0.0293 |  |

## Evidence verdict
**Sufficient** — Sufficient evidence: 5 requirement(s) met, 0 weak, 0 missing
- ✓ BTC: 5 agreeing mainnet prices across 4 venues
- ✓ BTC: 2 fresh mainnet funding rate(s)
- ✓ BTC: realized volatility computed
- ✓ 8 event contract(s) with fresh quotes
- ✓ settlement source and time established for all 8 contracts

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
| event:1024ex-testnet:990276060 | resolved | model_validated | asset BTC (event discovery) | Bitcoin Up or Down - December 18, 5:05AM-5:10AM ET (1024EX testnet) |
| event:1024ex-testnet:990276061 | resolved | model_validated | asset BTC (event discovery) | Bitcoin Up or Down - December 18, 5:10AM-5:15AM ET (1024EX testnet) |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $44,500 or above |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $45,000 or above |
| event:kalshi:KXBTCD-26DEC1817-T45499.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $45,500 or above |
| event:polymarket:7775521 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $42,000 on December 19? |
| event:polymarket:7775524 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $44,000 on December 19? |
| event:polymarket:7775526 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $46,000 on December 19? |

## Sources
| source | resource | status | retrieved | latency | note |
| --- | --- | --- | --- | --- | --- |
| 1024ex | mainnet:perp:funding:BTC-USDC | fixture | 2026-12-18T10:07:05.660473Z |  |  |
| 1024ex | mainnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:07:05.458027Z |  |  |
| 1024ex | mainnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:07:05.366870Z |  |  |
| 1024ex | mainnet:prediction:search:bitcoin | fixture | 2026-12-18T10:07:07.117514Z |  |  |
| 1024ex | testnet:perp:funding:BTC-USDC | fixture | 2026-12-18T10:07:05.655941Z |  |  |
| 1024ex | testnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:07:05.442595Z |  |  |
| 1024ex | testnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:07:05.359863Z |  |  |
| 1024ex | testnet:prediction:market:990276060 | fixture | 2026-12-18T10:07:13.297794Z |  |  |
| 1024ex | testnet:prediction:market:990276061 | fixture | 2026-12-18T10:07:13.279459Z |  |  |
| 1024ex | testnet:prediction:orderbook:990276060:0 | fixture | 2026-12-18T10:07:13.970697Z |  |  |
| 1024ex | testnet:prediction:orderbook:990276061:0 | fixture | 2026-12-18T10:07:13.813680Z |  |  |
| 1024ex | testnet:prediction:outcomes:990276060 | fixture | 2026-12-18T10:07:13.579254Z |  |  |
| 1024ex | testnet:prediction:outcomes:990276061 | fixture | 2026-12-18T10:07:13.443539Z |  |  |
| 1024ex | testnet:prediction:search:bitcoin | fixture | 2026-12-18T10:07:07.804113Z |  |  |
| 1024ex | testnet:prediction:stats:990276060 | fixture | 2026-12-18T10:07:14.237771Z |  |  |
| 1024ex | testnet:prediction:stats:990276061 | fixture | 2026-12-18T10:07:14.337117Z |  |  |
| binance | spot:24hr:BTCUSDT | fixture | 2026-12-18T10:07:05.651677Z |  |  |
| binance | spot:bookTicker:BTCUSDT | fixture | 2026-12-18T10:07:05.801043Z |  |  |
| binance | spot:klines:BTCUSDT:1h:49 | fixture | 2026-12-18T10:07:06.337808Z |  |  |
| binance-futures | premiumIndex:BTCUSDT | unavailable | n/a |  | no fixture recorded for this resource (data mode: fixture) |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:decimals | fixture | 2026-12-18T10:07:05.369763Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:description | fixture | 2026-12-18T10:07:05.229169Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:latestRoundData | fixture | 2026-12-18T10:07:05.642572Z |  |  |
| kalshi | event:KXBTCD-26DEC1817 | fixture | 2026-12-18T10:07:06.915092Z |  |  |
| kalshi | markets:KXBTCD:open | fixture | 2026-12-18T10:07:06.535032Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T44499.99 | fixture | 2026-12-18T10:07:06.833818Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T44999.99 | fixture | 2026-12-18T10:07:06.832264Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T45499.99 | fixture | 2026-12-18T10:07:13.013681Z |  |  |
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
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T10:07:05.229169Z … 2026-12-18T10:07:14.337117Z; nothing here is live
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus
- ℹ️ **unsupported_request**: outside MarketGrid's scope: should i long? (trade advice)
- ℹ️ **intent_note**: decision deadline read from the question: 'before 4pm ET'
- ℹ️ **intent_note**: added 'volatility' because 'odds' analysis depends on it

## Provenance
- `obs:BTC-USD:oracle:chainlink-ethereum:oracle_price` = 44,170.5822 USD · fresh (36s) · conf 0.80 · chainlink [FIXTURE] · POST https://ethereum-rpc.publicnode.com {"id":1,"jsonrpc":"2.0","method":"eth_call","params":[{"data":"0xfeaf968c","to":"0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c"},"latest"]} · source ts 2026-12-18T10:06:59Z · retrieved 2026-12-18T10:07:05.642572Z · fixture chainlink/ethereum_0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c_latestRoundData.json · raw `latestRoundData.answer`=4417058220000
- `obs:BTC-USD:perp:riverbit-testnet:best_ask` = 44,308.0000 USD (testnet collateral) · fresh (30s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:07:05.335000Z · retrieved 2026-12-18T10:07:05.958065Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[1][0].px`=44308.0
- `obs:BTC-USD:perp:riverbit-testnet:best_bid` = 44,307.0000 USD (testnet collateral) · fresh (30s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:07:05.335000Z · retrieved 2026-12-18T10:07:05.958065Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[0][0].px`=44307.0
- `obs:BTC-USD:perp:riverbit-testnet:candle_last_close_1h` = 44,449.0000 USD · fresh (8m) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"req":{"coin":"BTC","endTime":1797588455000,"interval":"1h","startTime":1797415655000},"type":"candleSnapshot"} · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:07:06.170653Z · fixture riverbit/testnet_candles_BTC_1h_48h.json · raw `[47].c`=44449.0
- `obs:BTC-USD:perp:riverbit-testnet:funding_rate` = 1.25e-05 rate per 1.0h interval · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].funding`=0.0000125
- `obs:BTC-USD:perp:riverbit-testnet:mark_price` = 44,254.8000 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].markPx`=44254.8
- `obs:BTC-USD:perp:riverbit-testnet:mid_price` = 44,307.5000 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].midPx`=44307.5
- `obs:BTC-USD:perp:riverbit-testnet:oracle_price` = 44,231.8000 USD (testnet collateral) · fresh (29s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:07:05.744035Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].oraclePx`=44231.8
- `obs:BTC-USDC:perp:1024ex-mainnet:best_ask` = 44,250.6000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44250.6
- `obs:BTC-USDC:perp:1024ex-mainnet:best_bid` = 44,231.6000 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44231.6
- `obs:BTC-USDC:perp:1024ex-mainnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (29s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:07:05.501000Z · retrieved 2026-12-18T10:07:05.660473Z · fixture 1024ex/mainnet_perp_funding_BTC-USDC.json · raw `data.fundingRate`=0.00005
- `obs:BTC-USDC:perp:1024ex-mainnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (29s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:07:05.501000Z · retrieved 2026-12-18T10:07:05.660473Z · fixture 1024ex/mainnet_perp_funding_BTC-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:BTC-USDC:perp:1024ex-mainnet:index_price` = 44,261.1500 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44261.15
- `obs:BTC-USDC:perp:1024ex-mainnet:last_price` = 44,233.2500 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44233.25
- `obs:BTC-USDC:perp:1024ex-mainnet:mark_price` = 44,261.1500 USDC · fresh (30s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.319000Z · retrieved 2026-12-18T10:07:05.366870Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44261.15
- `obs:BTC-USDC:perp:1024ex-testnet:best_ask` = 44,256.6710 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44256.671
- `obs:BTC-USDC:perp:1024ex-testnet:best_bid` = 44,236.6060 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44236.606
- `obs:BTC-USDC:perp:1024ex-testnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:07:05.496000Z · retrieved 2026-12-18T10:07:05.655941Z · fixture 1024ex/testnet_perp_funding_BTC-USDC.json · raw `data.fundingRate`=0.00005
- `obs:BTC-USDC:perp:1024ex-testnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:07:05.496000Z · retrieved 2026-12-18T10:07:05.655941Z · fixture 1024ex/testnet_perp_funding_BTC-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:BTC-USDC:perp:1024ex-testnet:index_price` = 44,261.1500 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44261.15
- `obs:BTC-USDC:perp:1024ex-testnet:last_price` = 44,275.3500 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44275.35
- `obs:BTC-USDC:perp:1024ex-testnet:mark_price` = 44,261.1500 USDC · fresh (30s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:07:05.312000Z · retrieved 2026-12-18T10:07:05.359863Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44261.15
- `obs:BTC-USDT:index:okx:index_price` = 44,264.4000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/index-tickers?instId=BTC-USDT · source ts 2026-12-18T10:07:05.101000Z · retrieved 2026-12-18T10:07:05.684540Z · fixture okx/index_BTC-USDT.json · raw `data[0].idxPx`=44264.4
- `obs:BTC-USDT:perp:okx:best_ask` = 44,244.0000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:07:04.866000Z · retrieved 2026-12-18T10:07:05.260165Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].askPx`=44244
- `obs:BTC-USDT:perp:okx:best_bid` = 44,243.9000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:07:04.866000Z · retrieved 2026-12-18T10:07:05.260165Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].bidPx`=44243.9
- `obs:BTC-USDT:perp:okx:funding_rate` = 2.68e-05 rate per 8.0h interval · fresh (90s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:06:04.754000Z · retrieved 2026-12-18T10:07:05.648738Z · fixture okx/funding_BTC-USDT-SWAP.json · raw `data[0].fundingRate`=0.0000267831043466
- `obs:BTC-USDT:perp:okx:last_price` = 44,244.0000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:07:04.866000Z · retrieved 2026-12-18T10:07:05.260165Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].last`=44244
- `obs:BTC-USDT:perp:okx:mark_price` = 44,244.6000 USDT · fresh (30s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/mark-price?instType=SWAP&instId=BTC-USDT-SWAP · source ts 2026-12-18T10:07:05.340000Z · retrieved 2026-12-18T10:07:05.409155Z · fixture okx/mark_BTC-USDT-SWAP.json · raw `data[0].markPx`=44244.6
- `obs:BTC-USDT:spot:binance:best_ask` = 44,266.3800 USDT · fresh (29s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T10:07:05.801043Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `askPrice`=44266.38000000
- `obs:BTC-USDT:spot:binance:best_bid` = 44,266.3700 USDT · fresh (29s) · conf 0.68 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T10:07:05.801043Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `bidPrice`=44266.37000000
- `obs:BTC-USDT:spot:binance:candle_last_close_1h` = 44,414.9500 USDT · fresh (8m) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=49&endTime=1797588455000 · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:07:06.337808Z · fixture binance/spot_klines_BTCUSDT_1h_49.json · raw `[47].4`=44414.95
- `obs:BTC-USDT:spot:binance:last_price` = 44,266.3800 USDT · fresh (30s) · conf 0.80 · binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=BTCUSDT · source ts 2026-12-18T10:07:05.010000Z · retrieved 2026-12-18T10:07:05.651677Z · fixture binance/spot_24hr_BTCUSDT.json · raw `lastPrice`=44266.38000000
- `obs:event:1024ex-testnet:990276060:outcome_price:Down` = 0.5000 probability · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276060/outcomes · source ts 2026-12-18T10:07:13.532000Z · retrieved 2026-12-18T10:07:13.579254Z · fixture 1024ex/testnet_prediction_outcomes_990276060.json · raw `data[outcomeIndex=1].priceE6`=500000
- `obs:event:1024ex-testnet:990276060:outcome_price:Up` = 0.5000 probability · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276060/outcomes · source ts 2026-12-18T10:07:13.532000Z · retrieved 2026-12-18T10:07:13.579254Z · fixture 1024ex/testnet_prediction_outcomes_990276060.json · raw `data[outcomeIndex=0].priceE6`=500000
- `obs:event:1024ex-testnet:990276060:total_volume` = 0 USDC · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276060/stats · source ts 2026-12-18T10:07:14.190000Z · retrieved 2026-12-18T10:07:14.237771Z · fixture 1024ex/testnet_prediction_stats_990276060.json · raw `data.totalVolumeE6`=0
- `obs:event:1024ex-testnet:990276060:volume_24h` = 0 USDC · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276060/stats · source ts 2026-12-18T10:07:14.190000Z · retrieved 2026-12-18T10:07:14.237771Z · fixture 1024ex/testnet_prediction_stats_990276060.json · raw `data.volume24hE6`=0
- `obs:event:1024ex-testnet:990276060:yes_ask` = 0.3080 probability (Up) · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276060/orderbook?outcomeIndex=0 · source ts 2026-12-18T10:07:13.923408Z · retrieved 2026-12-18T10:07:13.970697Z · fixture 1024ex/testnet_prediction_orderbook_990276060_0.json · raw `data.asks[0].price`=0.308
- `obs:event:1024ex-testnet:990276060:yes_bid` = 0.2740 probability (Up) · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276060/orderbook?outcomeIndex=0 · source ts 2026-12-18T10:07:13.923408Z · retrieved 2026-12-18T10:07:13.970697Z · fixture 1024ex/testnet_prediction_orderbook_990276060_0.json · raw `data.bids[0].price`=0.274
- `obs:event:1024ex-testnet:990276061:outcome_price:Down` = 0.5000 probability · fresh (22s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276061/outcomes · source ts 2026-12-18T10:07:13.396000Z · retrieved 2026-12-18T10:07:13.443539Z · fixture 1024ex/testnet_prediction_outcomes_990276061.json · raw `data[outcomeIndex=1].priceE6`=500000
- `obs:event:1024ex-testnet:990276061:outcome_price:Up` = 0.5000 probability · fresh (22s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276061/outcomes · source ts 2026-12-18T10:07:13.396000Z · retrieved 2026-12-18T10:07:13.443539Z · fixture 1024ex/testnet_prediction_outcomes_990276061.json · raw `data[outcomeIndex=0].priceE6`=500000
- `obs:event:1024ex-testnet:990276061:total_volume` = 0 USDC · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276061/stats · source ts 2026-12-18T10:07:14.266000Z · retrieved 2026-12-18T10:07:14.337117Z · fixture 1024ex/testnet_prediction_stats_990276061.json · raw `data.totalVolumeE6`=0
- `obs:event:1024ex-testnet:990276061:volume_24h` = 0 USDC · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276061/stats · source ts 2026-12-18T10:07:14.266000Z · retrieved 2026-12-18T10:07:14.337117Z · fixture 1024ex/testnet_prediction_stats_990276061.json · raw `data.volume24hE6`=0
- `obs:event:1024ex-testnet:990276061:yes_ask` = 0.5020 probability (Up) · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276061/orderbook?outcomeIndex=0 · source ts 2026-12-18T10:07:13.765675Z · retrieved 2026-12-18T10:07:13.813680Z · fixture 1024ex/testnet_prediction_orderbook_990276061_0.json · raw `data.asks[0].price`=0.502
- `obs:event:1024ex-testnet:990276061:yes_bid` = 0.4970 probability (Up) · fresh (21s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990276061/orderbook?outcomeIndex=0 · source ts 2026-12-18T10:07:13.765675Z · retrieved 2026-12-18T10:07:13.813680Z · fixture 1024ex/testnet_prediction_orderbook_990276061_0.json · raw `data.bids[0].price`=0.497
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:last_price` = 0.4700 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].last_price_dollars`=0.4700
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:open_interest` = 54,391.6500 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].open_interest_fp`=54391.65
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:volume_24h` = 106,466.6200 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].volume_24h_fp`=106466.62
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:yes_ask` = 0.4300 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].yes_ask_dollars`=0.4300
- `obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:yes_bid` = 0.4200 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44499.99].yes_bid_dollars`=0.4200
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:last_price` = 0.3100 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].last_price_dollars`=0.3100
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:open_interest` = 42,878.4200 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].open_interest_fp`=42878.42
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:volume_24h` = 67,999.6600 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].volume_24h_fp`=67999.66
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:yes_ask` = 0.2800 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].yes_ask_dollars`=0.2800
- `obs:event:kalshi:KXBTCD-26DEC1817-T44999.99:yes_bid` = 0.2700 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T44999.99].yes_bid_dollars`=0.2700
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:last_price` = 0.1900 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].last_price_dollars`=0.1900
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:open_interest` = 43,190.4100 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].open_interest_fp`=43190.41
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:volume_24h` = 71,996.8000 contracts · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].volume_24h_fp`=71996.80
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:yes_ask` = 0.1800 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].yes_ask_dollars`=0.1800
- `obs:event:kalshi:KXBTCD-26DEC1817-T45499.99:yes_bid` = 0.1700 probability (USD per $1 contract) · fresh (28s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:07:06.535032Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T45499.99].yes_bid_dollars`=0.1700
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
- Request `mar-eb9cc4cd07164f8581a0` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:07:35Z · started 2026-12-18T10:26:16.185683Z · 16 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=7)
- Code `b87d2ffc0079-dirty` · config `502be25d844af9e2` · input sha256 `777c0ac3504019b1…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:05:57.604572Z
  - inference `marketgrid.match_contracts` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:07:12.804829Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:08:17.748075Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:09:38.647984Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:07:33.265806Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:08:29.244092Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:23:21.658310Z
