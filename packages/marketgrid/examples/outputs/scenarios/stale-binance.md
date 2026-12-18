# MarketGrid snapshot 🟡 partial
> **Question:** Show my BTC exposure picture across the Riverbit testnet perp, Binance spot and the Kalshi, Polymarket and 1024EX event contracts before my decision deadline. Is event pricing consistent with spot, and which feeds can I trust?
As of **2026-12-18T10:34:19Z** · valid until **2026-12-18T10:35:12Z** · data `fixture` · inference `fixture` · request `scenario-stale-binance`
**Evidence:** Sufficient evidence: 7 requirement(s) met, 0 weak, 0 missing

## Answer
BTC consensus ~44267.4 USD; event contracts span multiple venues with divergent settlement terms

As of 2026-12-18T10:34:19Z the cross-venue BTC price consensus is 44267.4 USD with a dispersion of 24.23 bps. Mainnet feeds from Chainlink (44170.5822, deviation −21.9 bps), 1024ex (mark and index both 44277.85, +2.4 bps), and OKX (index 44277.2, mark 44257.6) generally agree, while the Binance spot book mid of 44279.215 is flagged stale (7215 s beyond tolerance). Annualised funding on mainnet is 5.475% APR at 1024ex and 3.41% APR at OKX, with a consensus of 4.442% APR. Event contracts settle on different sources and times: Kalshi's BTC Dec 18 contracts (strikes 43999.99 / 44499.99 / 44999.99, yes-mids 0.575 / 0.435 / 0.295) settle via CF Benchmarks BRTI at 2026-12-18T22:00:00Z with a 60 s averaging window, while Polymarket's Dec 19 contracts (strikes 42000 / 44000 / 46000, yes-mids 0.895 / 0.585 / 0.145) settle on Binance BTC/USDT single prints at 2026-12-19T17:00:00Z — a 19.00 h gap. The 1024ex all-time-high contract (28357) has a yes-mid of only 0.002 and thin book depth. The decision deadline is 2026-12-18T21:00:00Z and overall evidence is marked sufficient.

Binance spot feed is stale (worst staleness 7215 s vs 120 s tolerance); Binance futures data is entirely unavailable, so the spot book mid cannot be fully trusted.

Settlement terms differ materially across venues: Kalshi uses CF Benchmarks BRTI with a 60 s averaging window at 2026-12-18T22:00:00Z, while Polymarket uses Binance BTC/USDT single prints at 2026-12-19T17:00:00Z — an observation-time gap of 19.00 h and different averaging methods.

1024ex mainnet and testnet BTC-USDC indexes are self-referential (single component '1024_internal'), not independent external references; books are thin (mainnet buy side only 15778.37 USD, sell side 14605.78 USD vs a 25000 USD benchmark).

Testnet prices from Riverbit and 1024ex are flagged non_comparable and should not be treated as mainnet evidence; Chainlink oracle deviation is −21.9 bps with an update age of 1640 s.

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison

**BTC — price (USD-equivalent)**: consensus **44,267.40** (median of 4 fresh mainnet instruments (one value each); dispersion 24.2 bps; tolerance 50 bps)
| venue | net | field | value | Δ bps | status | age | data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| chainlink | mainnet | oracle_price | 44,170.58 | -21.9 | agrees | 27m | fixture |
| riverbit | testnet | mark_price | 44,305.70 | 8.7 | non_comparable (not counted) | 14s | fixture |
| riverbit | testnet | oracle_price | 44,277.00 | 2.2 | non_comparable (not counted) | 14s | fixture |
| 1024ex | mainnet | mark_price | 44,277.85 | 2.4 | agrees | 15s | fixture |
| 1024ex | mainnet | index_price | 44,277.85 | 2.4 | agrees (not counted) | 15s | fixture |
| 1024ex | testnet | mark_price | 44,277.85 | 2.4 | non_comparable (not counted) | 15s | fixture |
| 1024ex | testnet | index_price | 44,277.85 | 2.4 | non_comparable (not counted) | 15s | fixture |
| okx | mainnet | index_price | 44,277.20 | 2.2 | agrees | 15s | fixture |
| okx | mainnet | mark_price | 44,257.60 | -2.2 | agrees | 15s | fixture |
| binance | mainnet | book_mid | 44,279.21 | 2.7 | stale (not counted) | 120m | fixture |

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
| 1024ex-mainnet | 28357 | above | 2027-01-01T23:59:59Z | Binance BTC/USDT | 0.001 | 0.003 | 0.002 | — | 0.00301 |
| kalshi | KXBTCD-26DEC1817-T43999.99 | above 43,999.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.5700 | 0.5800 | 0.5750 | 0.5890 | 0.5971 |
| kalshi | KXBTCD-26DEC1817-T44499.99 | above 44,499.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.4300 | 0.4400 | 0.4350 | 0.4135 | 0.4573 |
| kalshi | KXBTCD-26DEC1817-T44999.99 | above 44,999.99 | 2026-12-18T22:00:00Z | CF Benchmarks BRTI | 0.2900 | 0.3000 | 0.2950 | 0.2556 | 0.3147 |
| polymarket | 7775521 | above 42,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.8900 | 0.9000 | 0.8950 | 0.8933 | 0.9900 |
| polymarket | 7775524 | above 44,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.5800 | 0.5900 | 0.5850 | 0.5497 | 0.6490 |
| polymarket | 7775526 | above 46,000.00 | 2026-12-19T17:00:00Z | Binance BTC/USDT | 0.1400 | 0.1500 | 0.1450 | 0.1725 | 0.1650 |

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

**kalshi KXBTCD-26DEC1817-T43999.99** — Bitcoin price on Dec 18, 2026? — $44,000 or above
- Pays YES if: The contract pays YES if the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST on Dec 18, 2026 is above 43999.99.
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract indicates can_close_early is true with a latest_expiration_time of 2026-12-25T22:00:00Z, but the rules_text does not specify the conditions or consequences of early close.
  - ⚠ The rules_text does not specify a fallback or procedure in the event of a CF Benchmarks BRTI data-source outage or data revision.
  - ⚠ The rules_text notes that sources like Google or Coinbase may differ from BRTI, but does not specify an alternative source if BRTI is unavailable.
  - ⚠ the venue allows this market to close early

**kalshi KXBTCD-26DEC1817-T44499.99** — Bitcoin price on Dec 18, 2026? — $44,500 or above
- Pays YES if: Pays YES if the 60-second average of CF Benchmarks BRTI at 2026-12-18T22:00:00Z is above 44,499.99 (assembled from venue fields; not model text)
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract indicates can_close_early is true with a latest_expiration_time of 2026-12-25T22:00:00Z, but the rules_text does not specify the conditions or consequences of early close.
  - ⚠ The rules_text does not specify a fallback or procedure in the event of a CF Benchmarks BRTI data-source outage or data revision.
  - ⚠ The rules_text notes that sources like Google or Coinbase may differ from BRTI, but does not specify an alternative source if BRTI is unavailable.
  - ⚠ the venue allows this market to close early

**kalshi KXBTCD-26DEC1817-T44999.99** — Bitcoin price on Dec 18, 2026? — $45,000 or above
- Pays YES if: Pays YES if the 60-second average of CF Benchmarks BRTI at 2026-12-18T22:00:00Z is above 44,999.99 (assembled from venue fields; not model text)
- Source **CF Benchmarks BRTI** · observation **2026-12-18T22:00:00Z** · window 60s average · extraction `structured+model` (fixture)
  - ✓ settlement_source: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - ✓ settlement_time: “5 PM EST on Dec 18, 2026”
  - ✓ averaging_window: “the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST”
  - ✓ averaging_window: “At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices.”
  - ⚠ The contract indicates can_close_early is true with a latest_expiration_time of 2026-12-25T22:00:00Z, but the rules_text does not specify the conditions or consequences of early close.
  - ⚠ The rules_text does not specify a fallback or procedure in the event of a CF Benchmarks BRTI data-source outage or data revision.
  - ⚠ The rules_text notes that sources like Google or Coinbase may differ from BRTI, but does not specify an alternative source if BRTI is unavailable.
  - ⚠ the venue allows this market to close early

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
- event:kalshi:KXBTCD-26DEC1817-T44499.99 vs event:polymarket:7775524: **related with differences** — settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT; observation times differ by 19.00 h (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints; strikes differ by 499.99

## Derived metrics
| metric | instrument | value | units | formula | note |
| --- | --- | --- | --- | --- | --- |
| mark basis to cross-venue consensus | BTC-USD:perp:riverbit-testnet | 8.6520 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-mainnet | 2.3610 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDC:perp:1024ex-testnet | 2.3610 | bps | (mark / consensus - 1) * 1e4 |  |
| mark basis to cross-venue consensus | BTC-USDT:perp:okx | -2.2140 | bps | (mark / consensus - 1) * 1e4 |  |
| BTC consensus price |  | 44,267.40 | USD-equivalent | median(included comparison entries) |  |
| two-sided depth within 10 bps of mid | BTC-USD:perp:riverbit-testnet | 1,877.33 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDC:perp:1024ex-mainnet | 6,357.77 | USDC notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDC:perp:1024ex-testnet | 6,227.47 | USDC notional | sum(price*size) for levels within mid*(1±10/1e4) |  |
| two-sided depth within 10 bps of mid | BTC-USDT:spot:binance | 1,456,712.28 | USDT notional | sum(price*size) for levels within mid*(1±10/1e4) | lower bound: the visible snapshot (100x100 levels) reaches only 3.0 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USD:perp:riverbit-testnet | 75,713.14 | USD (testnet collateral) notional | sum(price*size) for levels within mid*(1±50/1e4) |  |
| two-sided depth within 50 bps of mid | BTC-USDC:perp:1024ex-mainnet | 30,384.16 | USDC notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (20x20 levels) reaches only 21.2 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USDC:perp:1024ex-testnet | 30,757.70 | USDC notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (20x20 levels) reaches only 21.4 bps from mid |
| two-sided depth within 50 bps of mid | BTC-USDT:spot:binance | 1,456,712.28 | USDT notional | sum(price*size) for levels within mid*(1±50/1e4) | lower bound: the visible snapshot (100x100 levels) reaches only 3.0 bps from mid |
| funding normalised to 8h | BTC-USD:perp:riverbit-testnet | 0.0001 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDC:perp:1024ex-mainnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDC:perp:1024ex-testnet | 5.00e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| funding normalised to 8h | BTC-USDT:perp:okx | 3.11e-05 | rate per 8h | rate * (8 / interval_hours) |  |
| annualised funding rate | BTC-USD:perp:riverbit-testnet | 0.1095 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDC:perp:1024ex-mainnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDC:perp:1024ex-testnet | 0.0548 | fraction per year | rate * (8760 / interval_hours) |  |
| annualised funding rate | BTC-USDT:perp:okx | 0.0341 | fraction per year | rate * (8760 / interval_hours) |  |
| seconds since last oracle update | BTC-USD:oracle:chainlink-ethereum | 1,640.00 | seconds | as_of - updatedAt |  |
| oracle deviation from consensus | BTC-USD:oracle:chainlink-ethereum | -21.87 | bps | (oracle / consensus - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USD:perp:riverbit-testnet | 6.4820 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-mainnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| mark premium to own index/oracle | BTC-USDC:perp:1024ex-testnet | 0 | bps | (mark / index - 1) * 1e4 |  |
| 48-candle realized volatility | BTC-USD:perp:riverbit-testnet | 0.6988 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| 48-candle realized volatility | BTC-USDT:spot:binance | 0.7053 | annualised fraction | stdev(ln(c_t / c_{t-1})) * sqrt(periods per year) |  |
| market buy slippage for 25,000 USD | BTC-USD:perp:riverbit-testnet | 87.53 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy slippage for 25,000 USD | BTC-USDC:perp:1024ex-mainnet | 14.44 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 | book exhausted after 15,778.37 of 25,000.00; cost is for the visible part only |
| market buy slippage for 25,000 USD | BTC-USDC:perp:1024ex-testnet | 14.22 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 | book exhausted after 13,776.88 of 25,000.00; cost is for the visible part only |
| market buy slippage for 25,000 USD | BTC-USDT:spot:binance | 0.8160 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market buy cost for 1,000 USD (shares × price) | event:1024ex-mainnet:28357 | 0.0065 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap | book exhausted after 731.66 of 1,000.00; cost is for the visible part only |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T43999.99 | 0.0079 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0131 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0113 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775521 | 0.0101 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775524 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market buy cost for 1,000 USD (shares × price) | event:polymarket:7775526 | 0.0133 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell slippage for 25,000 USD | BTC-USD:perp:riverbit-testnet | 20.83 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell slippage for 25,000 USD | BTC-USDC:perp:1024ex-mainnet | 14.05 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 | book exhausted after 14,605.78 of 25,000.00; cost is for the visible part only |
| market sell slippage for 25,000 USD | BTC-USDC:perp:1024ex-testnet | 14.70 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 | book exhausted after 16,980.82 of 25,000.00; cost is for the visible part only |
| market sell slippage for 25,000 USD | BTC-USDT:spot:binance | 0.001 | bps vs mid | walk visible levels until notional filled; (vwap / mid - 1) * 1e4 |  |
| market sell cost for 1,000 USD (shares × price) | event:1024ex-mainnet:28357 | 0.001 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap | book exhausted after 178.00 of 1,000.00; cost is for the visible part only |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T43999.99 | 0.0141 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0106 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0134 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775521 | 0.005 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775524 | 0.0207 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| market sell cost for 1,000 USD (shares × price) | event:polymarket:7775526 | 0.0220 | probability points vs mid | walk visible levels until notional filled; buy: vwap - mid, sell: mid - vwap |  |
| bid/ask spread | event:1024ex-mainnet:28357 | 0.002 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T43999.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T44499.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:kalshi:KXBTCD-26DEC1817-T44999.99 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775521 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775524 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | event:polymarket:7775526 | 0.0100 | probability points | best_ask - best_bid |  |
| bid/ask spread | BTC-USD:perp:riverbit-testnet | 0.2250 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-mainnet | 4.5640 | bps | (best_ask - best_bid) / mid * 1e4 |  |
| bid/ask spread | BTC-USDC:perp:1024ex-testnet | 4.5870 | bps | (best_ask - best_bid) / mid * 1e4 |  |

## Flags
- **warning** `self_referential_index` 1024EX mainnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `self_referential_index` 1024EX testnet BTC-USDC index has a single component ['1024_internal']; it is not an external reference price
- **warning** `stale` BTC-USDT:spot:binance: best_ask, best_bid, candle_last_close_1h, last_price older than tolerance (worst last_price: 7215s > 120s)
- **warning** `synthetic_data` binance spot:24hr:BTCUSDT comes from a synthetic fixture, not a recording
- **warning** `synthetic_data` binance spot:bookTicker:BTCUSDT comes from a synthetic fixture, not a recording
- **warning** `synthetic_data` binance spot:depth:BTCUSDT:100 comes from a synthetic fixture, not a recording
- **warning** `synthetic_data` binance spot:klines:BTCUSDT:1h:49 comes from a synthetic fixture, not a recording
- **warning** `thin_book` visible 1024ex book for BTC-USDC:perp:1024ex-mainnet cannot fill a 25,000 USD buy: only 15,778.37 USD available
- **warning** `thin_book` visible 1024ex book for BTC-USDC:perp:1024ex-mainnet cannot fill a 25,000 USD sell: only 14,605.78 USD available
- **warning** `thin_book` visible 1024ex book for BTC-USDC:perp:1024ex-testnet cannot fill a 25,000 USD buy: only 13,776.88 USD available
- **warning** `thin_book` visible 1024ex book for BTC-USDC:perp:1024ex-testnet cannot fill a 25,000 USD sell: only 16,980.82 USD available
- **warning** `thin_book` visible 1024ex book for event:1024ex-mainnet:28357 cannot fill a 1,000 USD buy: only 731.66 USD available
- **warning** `thin_book` visible 1024ex book for event:1024ex-mainnet:28357 cannot fill a 1,000 USD sell: only 178.00 USD available
- **warning** `unavailable_source` binance-futures premiumIndex:BTCUSDT unavailable: no fixture recorded for this resource (data mode: fixture)
- **info** `stale` event:polymarket:7775521: liquidity older than tolerance (worst liquidity: 247s > 120s); quotes used for pricing are fresh (last_price, yes_ask, yes_bid)
- **info** `stale` event:polymarket:7775524: liquidity older than tolerance (worst liquidity: 247s > 120s); quotes used for pricing are fresh (last_price, yes_ask, yes_bid)
- **info** `stale` event:polymarket:7775526: liquidity older than tolerance (worst liquidity: 126s > 120s); quotes used for pricing are fresh (last_price, yes_ask, yes_bid)
- **info** `non_comparable` riverbit testnet mark_price for BTC is +8.7 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` riverbit testnet oracle_price for BTC is +2.2 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet index_price for BTC is +2.4 bps from the mainnet consensus; testnet prices are not mainnet evidence
- **info** `non_comparable` 1024ex testnet mark_price for BTC is +2.4 bps from the mainnet consensus; testnet prices are not mainnet evidence

## Anomalies
- **settlement_terms_differ** (info): event contracts on the same asset settle on different sources/times: settlement sources differ: CF Benchmarks BRTI vs Binance BTC/USDT; observation times differ by 19.00 h (2026-12-18T22:00:00Z vs 2026-12-19T17:00:00Z); averaging windows differ: 60s vs single prints
  - possible: the venues reference different price indices (e.g. BRTI vs Binance BTC/USDT)
  - possible: different observation times make the probabilities non-comparable without adjustment

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| BTC consensus leaves [43,600.20, 44,934.60] (±2σ of a 60-minute move at realized vol 0.7053) | outside | [43,600.20, 44,934.60] | 44,267.40 |  |
| BTC-USD:oracle:chainlink-ethereum oracle_price becomes stale at 2026-12-18T11:11:59Z (tolerance 3900s) | age_exceeds | 3,900.00 | 1,640.00 | 2026-12-18T11:11:59Z |
| BTC-USD:perp:riverbit-testnet best_bid becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.57 | 2026-12-18T10:36:04Z |
| BTC-USDC:perp:1024ex-mainnet last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.68 | 2026-12-18T10:36:04Z |
| BTC-USDC:perp:1024ex-testnet last_price becomes stale at 2026-12-18T10:36:04Z (tolerance 120s) | age_exceeds | 120.00 | 14.62 | 2026-12-18T10:36:04Z |
| BTC-USDT:index:okx index_price becomes stale at 2026-12-18T11:39:03Z (tolerance 3900s) | age_exceeds | 3,900.00 | 15.46 | 2026-12-18T11:39:03Z |
| BTC-USDT:perp:okx last_price becomes stale at 2026-12-18T10:36:03Z (tolerance 120s) | age_exceeds | 120.00 | 15.43 | 2026-12-18T10:36:03Z |
| event:1024ex-mainnet:28357 outcome_price:Yes becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.03 | 2026-12-18T10:39:05Z |
| event:kalshi:KXBTCD-26DEC1817-T43999.99 yes_bid becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.45 | 2026-12-18T10:39:05Z |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 yes_bid becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.45 | 2026-12-18T10:39:05Z |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 yes_bid becomes stale at 2026-12-18T10:39:05Z (tolerance 300s) | age_exceeds | 300.00 | 13.45 | 2026-12-18T10:39:05Z |
| event:polymarket:7775521 gamma_best_bid becomes stale at 2026-12-18T10:35:12Z (tolerance 300s) | age_exceeds | 300.00 | 246.90 | 2026-12-18T10:35:12Z |
| event:polymarket:7775524 gamma_best_bid becomes stale at 2026-12-18T10:35:12Z (tolerance 300s) | age_exceeds | 300.00 | 246.90 | 2026-12-18T10:35:12Z |
| event:polymarket:7775526 gamma_best_bid becomes stale at 2026-12-18T10:37:13Z (tolerance 300s) | age_exceeds | 300.00 | 125.95 | 2026-12-18T10:37:13Z |
| event:1024ex-mainnet:28357 implied probability moves outside [0.000, 0.052] | outside | [0, 0.0520] | 0.002 |  |
| event:1024ex-mainnet:28357 published rules change (sha256 3223acc7af0e…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T43999.99 implied probability moves outside [0.525, 0.625] | outside | [0.5250, 0.6250] | 0.5750 |  |
| event:kalshi:KXBTCD-26DEC1817-T43999.99 published rules change (sha256 fba41e8b27ce…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 implied probability moves outside [0.385, 0.485] | outside | [0.3850, 0.4850] | 0.4350 |  |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 published rules change (sha256 4a20b8766055…) | changes | — | — |  |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 implied probability moves outside [0.245, 0.345] | outside | [0.2450, 0.3450] | 0.2950 |  |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 published rules change (sha256 9b7013004e2d…) | changes | — | — |  |
| event:polymarket:7775521 implied probability moves outside [0.845, 0.945] | outside | [0.8450, 0.9450] | 0.8950 |  |
| event:polymarket:7775521 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| event:polymarket:7775524 implied probability moves outside [0.535, 0.635] | outside | [0.5350, 0.6350] | 0.5850 |  |
| event:polymarket:7775524 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| event:polymarket:7775526 implied probability moves outside [0.095, 0.195] | outside | [0.0950, 0.1950] | 0.1450 |  |
| event:polymarket:7775526 published rules change (sha256 1c27bfa87e1c…) | changes | — | — |  |
| BTC-USDC:perp:1024ex-mainnet funding changes sign (now +0.0548 APR) | < | 0 | 0.0548 |  |
| BTC-USDT:perp:okx funding changes sign (now +0.0341 APR) | < | 0 | 0.0341 |  |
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
| event:kalshi:KXBTCD-26DEC1817-T43999.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $44,000 or above |
| event:kalshi:KXBTCD-26DEC1817-T44499.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $44,500 or above |
| event:kalshi:KXBTCD-26DEC1817-T44999.99 | resolved | discovery | asset BTC (event discovery) | Bitcoin price on Dec 18, 2026? — $45,000 or above |
| event:polymarket:7775521 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $42,000 on December 19? |
| event:polymarket:7775524 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $44,000 on December 19? |
| event:polymarket:7775526 | resolved | discovery | asset BTC (event discovery) | Will the price of Bitcoin be above $46,000 on December 19? |

## Sources
| source | resource | status | retrieved | latency | note |
| --- | --- | --- | --- | --- | --- |
| 1024ex | mainnet:perp:funding:BTC-USDC | fixture | 2026-12-18T10:34:04.543793Z |  |  |
| 1024ex | mainnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:34:04.449450Z |  |  |
| 1024ex | mainnet:perp:orderbook:BTC-USDC | fixture | 2026-12-18T10:34:04.780042Z |  |  |
| 1024ex | mainnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:34:04.360691Z |  |  |
| 1024ex | mainnet:prediction:market:28357 | fixture | 2026-12-18T10:34:05.892843Z |  |  |
| 1024ex | mainnet:prediction:orderbook:28357:0 | fixture | 2026-12-18T10:34:06.155569Z |  |  |
| 1024ex | mainnet:prediction:outcomes:28357 | fixture | 2026-12-18T10:34:06.013889Z |  |  |
| 1024ex | mainnet:prediction:stats:28357 | fixture | 2026-12-18T10:34:06.430995Z |  |  |
| 1024ex | testnet:perp:funding:BTC-USDC | fixture | 2026-12-18T10:34:04.606186Z |  |  |
| 1024ex | testnet:perp:index:BTC-USDC | fixture | 2026-12-18T10:34:04.516036Z |  |  |
| 1024ex | testnet:perp:orderbook:BTC-USDC | fixture | 2026-12-18T10:34:04.918068Z |  |  |
| 1024ex | testnet:perp:ticker:BTC-USDC | fixture | 2026-12-18T10:34:04.421242Z |  |  |
| binance | spot:24hr:BTCUSDT | fixture (synthetic) | 2026-12-18T08:34:04.664478Z |  |  |
| binance | spot:bookTicker:BTCUSDT | fixture (synthetic) | 2026-12-18T08:34:04.802681Z |  |  |
| binance | spot:depth:BTCUSDT:100 | fixture (synthetic) | 2026-12-18T08:34:04.943314Z |  |  |
| binance | spot:klines:BTCUSDT:1h:49 | fixture (synthetic) | 2026-12-18T08:34:05.366267Z |  |  |
| binance-futures | premiumIndex:BTCUSDT | unavailable | n/a |  | no fixture recorded for this resource (data mode: fixture) |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:decimals | fixture | 2026-12-18T10:34:04.385145Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:description | fixture | 2026-12-18T10:34:04.257916Z |  |  |
| chainlink | ethereum:0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c:latestRoundData | fixture | 2026-12-18T10:34:04.496601Z |  |  |
| kalshi | event:KXBTCD-26DEC1817 | fixture | 2026-12-18T10:34:05.729223Z |  |  |
| kalshi | markets:KXBTCD:open | fixture | 2026-12-18T10:34:05.551094Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T43999.99 | fixture | 2026-12-18T10:34:05.909725Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T44499.99 | fixture | 2026-12-18T10:34:05.714807Z |  |  |
| kalshi | orderbook:KXBTCD-26DEC1817-T44999.99 | fixture | 2026-12-18T10:34:05.699991Z |  |  |
| okx | funding:BTC-USDT-SWAP | fixture | 2026-12-18T10:34:04.567961Z |  |  |
| okx | index:BTC-USDT | fixture | 2026-12-18T10:34:04.635934Z |  |  |
| okx | mark:BTC-USDT-SWAP | fixture | 2026-12-18T10:34:04.422976Z |  |  |
| okx | ticker:BTC-USDT-SWAP | fixture | 2026-12-18T10:34:04.260494Z |  |  |
| polymarket | event:bitcoin-above-on-december-18-2026 | fixture | 2026-12-18T10:34:05.681009Z |  |  |
| polymarket | event:bitcoin-above-on-december-19-2026 | fixture | 2026-12-18T10:34:05.665399Z |  |  |
| polymarket-clob | book:563560148952658309325922657671352202769142260973791674001257860872726904832 | fixture | 2026-12-18T10:34:06.008588Z |  |  |
| polymarket-clob | book:792317291715857945154508108866708154890870486342069224929778135575639883776 | fixture | 2026-12-18T10:34:06.015292Z |  |  |
| polymarket-clob | book:847503108774103564295670492822277485023119408734497100983737724999741472768 | fixture | 2026-12-18T10:34:06.154016Z |  |  |
| riverbit | testnet:candles:BTC:1h:48h | fixture | 2026-12-18T10:34:05.123087Z |  |  |
| riverbit | testnet:l2Book:BTC | fixture | 2026-12-18T10:34:04.917942Z |  |  |
| riverbit | testnet:metaAndAssetCtxs | fixture | 2026-12-18T10:34:04.677541Z |  |  |

## Notices
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T08:34:04.664478Z … 2026-12-18T10:34:06.430995Z; nothing here is live
- ℹ️ **intent_note**: 'which feeds can I trust' is answered by per-value confidence, stale/conflict/non-comparable flags and the evidence verdict
- ℹ️ **testnet_venues**: testnet venues (Riverbit, 1024EX testnet) are shown for reference and excluded from mainnet consensus

## Provenance
- `obs:BTC-USD:oracle:chainlink-ethereum:oracle_price` = 44,170.5822 USD · fresh (27m) · conf 0.80 · chainlink [FIXTURE] · POST https://ethereum-rpc.publicnode.com {"id":1,"jsonrpc":"2.0","method":"eth_call","params":[{"data":"0xfeaf968c","to":"0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c"},"latest"]} · source ts 2026-12-18T10:06:59Z · retrieved 2026-12-18T10:34:04.496601Z · fixture chainlink/ethereum_0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c_latestRoundData.json · raw `latestRoundData.answer`=4417058220000
- `obs:BTC-USD:perp:riverbit-testnet:best_ask` = 44,350.0000 USD (testnet collateral) · fresh (15s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:34:04.433000Z · retrieved 2026-12-18T10:34:04.917942Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[1][0].px`=44350.0
- `obs:BTC-USD:perp:riverbit-testnet:best_bid` = 44,349.0000 USD (testnet collateral) · fresh (15s) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"coin":"BTC","type":"l2Book"} · source ts 2026-12-18T10:34:04.433000Z · retrieved 2026-12-18T10:34:04.917942Z · fixture riverbit/testnet_l2Book_BTC.json · raw `levels[0][0].px`=44349.0
- `obs:BTC-USD:perp:riverbit-testnet:candle_last_close_1h` = 44,449.0000 USD · fresh (34m) · conf 0.48 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"req":{"coin":"BTC","endTime":1797590059000,"interval":"1h","startTime":1797417259000},"type":"candleSnapshot"} · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:34:05.123087Z · fixture riverbit/testnet_candles_BTC_1h_48h.json · raw `[47].c`=44449.0
- `obs:BTC-USD:perp:riverbit-testnet:funding_rate` = 1.25e-05 rate per 1.0h interval · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].funding`=0.0000125
- `obs:BTC-USD:perp:riverbit-testnet:mark_price` = 44,305.7000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].markPx`=44305.7
- `obs:BTC-USD:perp:riverbit-testnet:mid_price` = 44,349.5000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].midPx`=44349.5
- `obs:BTC-USD:perp:riverbit-testnet:open_interest` = 723.3501 BTC (contracts) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].openInterest`=723.35011
- `obs:BTC-USD:perp:riverbit-testnet:oracle_price` = 44,277.0000 USD (testnet collateral) · fresh (14s) · conf 0.41 · riverbit [FIXTURE] · POST https://pre-api.riverbit.io/info {"type":"metaAndAssetCtxs"} · retrieved 2026-12-18T10:34:04.677541Z · fixture riverbit/testnet_metaAndAssetCtxs.json · raw `[1][1].oraclePx`=44277.0
- `obs:BTC-USDC:perp:1024ex-mainnet:best_ask` = 44,267.8000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44267.8
- `obs:BTC-USDC:perp:1024ex-mainnet:best_bid` = 44,249.2000 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44249.2
- `obs:BTC-USDC:perp:1024ex-mainnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:34:04.499000Z · retrieved 2026-12-18T10:34:04.543793Z · fixture 1024ex/mainnet_perp_funding_BTC-USDC.json · raw `data.fundingRate`=0.00005
- `obs:BTC-USDC:perp:1024ex-mainnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:34:04.499000Z · retrieved 2026-12-18T10:34:04.543793Z · fixture 1024ex/mainnet_perp_funding_BTC-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:BTC-USDC:perp:1024ex-mainnet:index_price` = 44,277.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-mainnet:last_price` = 44,263.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44263.85
- `obs:BTC-USDC:perp:1024ex-mainnet:mark_price` = 44,277.8500 USDC · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-mainnet:open_interest` = 0.5953 BTC (base) · fresh (15s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.316000Z · retrieved 2026-12-18T10:34:04.360691Z · fixture 1024ex/mainnet_perp_ticker_BTC-USDC.json · raw `data.openInterest`=0.5953
- `obs:BTC-USDC:perp:1024ex-testnet:best_ask` = 44,274.5810 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.ask`=44274.581
- `obs:BTC-USDC:perp:1024ex-testnet:best_bid` = 44,254.8610 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.bid`=44254.861
- `obs:BTC-USDC:perp:1024ex-testnet:funding_rate` = 5.00e-05 rate per 8.0h interval · fresh (14s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:34:04.561000Z · retrieved 2026-12-18T10:34:04.606186Z · fixture 1024ex/testnet_perp_funding_BTC-USDC.json · raw `data.fundingRate`=0.00005
- `obs:BTC-USDC:perp:1024ex-testnet:funding_rate_daily` = 0.00015 rate per 24h · fresh (14s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/funding-rate · source ts 2026-12-18T10:34:04.561000Z · retrieved 2026-12-18T10:34:04.606186Z · fixture 1024ex/testnet_perp_funding_BTC-USDC.json · raw `data.fundingRateDaily`=0.00015
- `obs:BTC-USDC:perp:1024ex-testnet:index_price` = 44,277.8500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.indexPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-testnet:last_price` = 44,276.6500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.lastPrice`=44276.65
- `obs:BTC-USDC:perp:1024ex-testnet:mark_price` = 44,277.8500 USDC · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.markPrice`=44277.85
- `obs:BTC-USDC:perp:1024ex-testnet:open_interest` = 0.0084 BTC (base) · fresh (15s) · conf 0.48 · 1024ex [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · source ts 2026-12-18T10:34:04.376000Z · retrieved 2026-12-18T10:34:04.421242Z · fixture 1024ex/testnet_perp_ticker_BTC-USDC.json · raw `data.openInterest`=0.0084
- `obs:BTC-USDT:index:okx:index_price` = 44,277.2000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/index-tickers?instId=BTC-USDT · source ts 2026-12-18T10:34:03.542000Z · retrieved 2026-12-18T10:34:04.635934Z · fixture okx/index_BTC-USDT.json · raw `data[0].idxPx`=44277.2
- `obs:BTC-USDT:perp:okx:best_ask` = 44,259.2000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].askPx`=44259.2
- `obs:BTC-USDT:perp:okx:best_bid` = 44,259.1000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].bidPx`=44259.1
- `obs:BTC-USDT:perp:okx:funding_rate` = 3.11e-05 rate per 8.0h interval · fresh (68s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:33:10.769000Z · retrieved 2026-12-18T10:34:04.567961Z · fixture okx/funding_BTC-USDT-SWAP.json · raw `data[0].fundingRate`=0.0000311409027688
- `obs:BTC-USDT:perp:okx:last_price` = 44,259.1000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:03.568000Z · retrieved 2026-12-18T10:34:04.260494Z · fixture okx/ticker_BTC-USDT-SWAP.json · raw `data[0].last`=44259.1
- `obs:BTC-USDT:perp:okx:mark_price` = 44,257.6000 USDT · fresh (15s) · conf 0.80 · okx [FIXTURE] · https://www.okx.com/api/v5/public/mark-price?instType=SWAP&instId=BTC-USDT-SWAP · source ts 2026-12-18T10:34:04.357000Z · retrieved 2026-12-18T10:34:04.422976Z · fixture okx/mark_BTC-USDT-SWAP.json · raw `data[0].markPx`=44257.6
- `obs:BTC-USDT:spot:binance:best_ask` = 44,279.2200 USDT · stale (2.0h) · conf 0.10 · binance [FIXTURE, synthetic] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T08:34:04.802681Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `askPrice`=44279.22000000
- `obs:BTC-USDT:spot:binance:best_bid` = 44,279.2100 USDT · stale (2.0h) · conf 0.10 · binance [FIXTURE, synthetic] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T08:34:04.802681Z · fixture binance/spot_bookTicker_BTCUSDT.json · raw `bidPrice`=44279.21000000
- `obs:BTC-USDT:spot:binance:candle_last_close_1h` = 44,414.9500 USDT · stale (2.6h) · conf 0.11 · binance [FIXTURE, synthetic] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=49&endTime=1797590059000 · source ts 2026-12-18T07:59:59.999000Z · retrieved 2026-12-18T08:34:05.366267Z · fixture binance/spot_klines_BTCUSDT_1h_49.json · raw `[47].4`=44414.95
- `obs:BTC-USDT:spot:binance:last_price` = 44,279.2200 USDT · stale (2.0h) · conf 0.11 · binance [FIXTURE, synthetic] · https://data-api.binance.vision/api/v3/ticker/24hr?symbol=BTCUSDT · source ts 2026-12-18T08:34:04.004000Z · retrieved 2026-12-18T08:34:04.664478Z · fixture binance/spot_24hr_BTCUSDT.json · raw `lastPrice`=44279.22000000
- `obs:event:1024ex-mainnet:28357:outcome_price:No` = 0.5000 probability · fresh (13s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/outcomes · source ts 2026-12-18T10:34:05.969000Z · retrieved 2026-12-18T10:34:06.013889Z · fixture 1024ex/mainnet_prediction_outcomes_28357.json · raw `data[outcomeIndex=1].priceE6`=500000
- `obs:event:1024ex-mainnet:28357:outcome_price:Yes` = 0.5000 probability · fresh (13s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/outcomes · source ts 2026-12-18T10:34:05.969000Z · retrieved 2026-12-18T10:34:06.013889Z · fixture 1024ex/mainnet_prediction_outcomes_28357.json · raw `data[outcomeIndex=0].priceE6`=500000
- `obs:event:1024ex-mainnet:28357:total_volume` = 0 USDC · fresh (13s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/stats · source ts 2026-12-18T10:34:06.250000Z · retrieved 2026-12-18T10:34:06.430995Z · fixture 1024ex/mainnet_prediction_stats_28357.json · raw `data.totalVolumeE6`=0
- `obs:event:1024ex-mainnet:28357:volume_24h` = 0 USDC · fresh (13s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/stats · source ts 2026-12-18T10:34:06.250000Z · retrieved 2026-12-18T10:34:06.430995Z · fixture 1024ex/mainnet_prediction_stats_28357.json · raw `data.volume24hE6`=0
- `obs:event:1024ex-mainnet:28357:yes_ask` = 0.003 probability (Yes) · fresh (13s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/orderbook?outcomeIndex=0 · source ts 2026-12-18T10:34:06.085491Z · retrieved 2026-12-18T10:34:06.155569Z · fixture 1024ex/mainnet_prediction_orderbook_28357_0.json · raw `data.asks[0].price`=0.003
- `obs:event:1024ex-mainnet:28357:yes_bid` = 0.001 probability (Yes) · fresh (13s) · conf 0.80 · 1024ex [FIXTURE] · https://api-mainnet.1024ex.com/api/v1/prediction/markets/28357/orderbook?outcomeIndex=0 · source ts 2026-12-18T10:34:06.085491Z · retrieved 2026-12-18T10:34:06.155569Z · fixture 1024ex/mainnet_prediction_orderbook_28357_0.json · raw `data.bids[0].price`=0.001
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:last_price` = 0.6000 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].last_price_dollars`=0.6000
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:open_interest` = 45,877.8100 contracts · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].open_interest_fp`=45877.81
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:volume_24h` = 40,875.5600 contracts · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].volume_24h_fp`=40875.56
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:yes_ask` = 0.5800 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].yes_ask_dollars`=0.5800
- `obs:event:kalshi:KXBTCD-26DEC1817-T43999.99:yes_bid` = 0.5700 probability (USD per $1 contract) · fresh (13s) · conf 0.68 · kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXBTCD&status=open&limit=1000 · retrieved 2026-12-18T10:34:05.551094Z · fixture kalshi/markets_KXBTCD_open.json · raw `markets[ticker=KXBTCD-26DEC1817-T43999.99].yes_bid_dollars`=0.5700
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
- `obs:event:polymarket:7775521:gamma_best_ask` = 0.9000 probability (USDC per share) · fresh (4m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].bestAsk`=0.9
- `obs:event:polymarket:7775521:gamma_best_bid` = 0.8900 probability (USDC per share) · fresh (4m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].bestBid`=0.89
- `obs:event:polymarket:7775521:last_price` = 0.8900 probability (USDC per share) · fresh (4m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].lastTradePrice`=0.89
- `obs:event:polymarket:7775521:liquidity` = 34,269.7686 USDC · stale (4m) · conf 0.36 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].liquidity`=34269.7686
- `obs:event:polymarket:7775521:volume_24h` = 11,972.4423 USDC · fresh (4m) · conf 0.80 · polymarket [FIXTURE] · https://gamma-api.polymarket.com/events?slug=bitcoin-above-on-december-19-2026 · source ts 2026-12-18T10:30:12.097191Z · retrieved 2026-12-18T10:34:05.665399Z · fixture polymarket/event_bitcoin-above-on-december-19-2026.json · raw `markets[id=7775521].volume24hr`=11972.442346
- `obs:event:polymarket:7775521:yes_ask` = 0.9000 probability (USDC per share) · fresh (13s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=847503108774103564295670492822277485023119408734497100983737724999741472768 · source ts 2026-12-18T10:34:05.911000Z · retrieved 2026-12-18T10:34:06.154016Z · fixture polymarket-clob/book_847503108774103564295670492822277485023119408734497100983737724999741472768.json · raw `asks[best].price`=0.9
- `obs:event:polymarket:7775521:yes_bid` = 0.8900 probability (USDC per share) · fresh (13s) · conf 0.80 · polymarket-clob [FIXTURE] · https://clob.polymarket.com/book?token_id=847503108774103564295670492822277485023119408734497100983737724999741472768 · source ts 2026-12-18T10:34:05.911000Z · retrieved 2026-12-18T10:34:06.154016Z · fixture polymarket-clob/book_847503108774103564295670492822277485023119408734497100983737724999741472768.json · raw `bids[best].price`=0.89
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
- Request `scenario-stale-binance` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:34:19Z · started 2026-12-18T10:37:22.955601Z · 29 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=6)
- Code `a77a844ae6ce-dirty` · config `07695c8e053a3b1c` · input sha256 `4355667af9f84b6e…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:32:25.340434Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:07:33.265806Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:07:22.347841Z
  - inference `marketgrid.extract_settlement` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:07:27.179637Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:36:11.745858Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:36:24.792844Z
