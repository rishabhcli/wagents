# PositionForge · One small BTC-USDC order on the 1024EX testnet (real testnet submission)

> **TESTNET EXECUTION — 1024EX testnet only; other venues simulated on paper; no mainnet route exists.**
> TESTNET (replayed): the recorded 1024EX testnet replies are replayed in fixture mode; nothing is sent. Every other venue is simulated on paper (labelled per order). No mainnet order route exists.

**Status:** `complete` · **Decision:** `positions` · **Capital:** $1,000.00 · **As of:** 2026-12-18T14:56:44Z · **Portfolio:** `pf-20261218T1456-16482e-81a5ed`

## Summary

The portfolio targets a long position of 0.0003 BTC perpetual (btc_perp_1024ex) with a notional of 13.41 USD against a capital base of 1000.0 USD, running in testnet execution mode. The expected P&L is 0.05 USD with a worst-case P&L of -0.79 USD and a CVaR of -0.41 USD at the 95% confidence level. However, the order was rejected by the venue: the testnet returned "TRADE_INSUFFICIENT_MARGIN: Insufficient margin: 6.717407 required, 0.000000 available," meaning no fill occurred and the position is not live. The probability of loss was estimated at 0.4164.

No hedges were requested or placed for this portfolio. The allocation consists solely of a standalone long position with no accompanying protective legs.

The order was rejected due to insufficient margin on the testnet — 6.717407 was required but 0.000000 was available — so no position is currently active and the intended exposure is unhedged if margin is later posted without re-evaluation.

The probability of loss is 0.4164, meaning the trade has a material chance of losing money even if eventually filled.

The worst-case P&L is -0.79 USD with a max loss bound of 1.16 USD, representing meaningful downside on what is a small notional allocation.

A rebalance trigger fires if the mark price deviates by 0.02 or more from the entry reference of 44693.3, or if the funding rate changes sign, which could force unwanted exits in volatile conditions.

The plan would change if the mark price moves such that |mark / 44693.3 - 1| >= 0.02 or the funding rate changes sign, triggering a rebalance. A time stop is set at 2026-12-18T22:00:00+00:00, after which the position would be reviewed. Additionally, if any contract's settlement terms hash differs from the ledger record, a rebalance is triggered. The entry trigger requires a fill of long 0.0003 at or better than 44693.3 on an IOC basis with the remainder cancelled — until sufficient margin is available, no position can be established.

_Narrative: fixture, numbers verified against computed facts._

## Risk and return (scenario-weighted, at the time stop)

| Metric | Value |
| --- | --- |
| Expected P&L | $0.05 |
| Median P&L | $0.05 |
| 5th / 95th percentile | -$0.33 / $0.44 |
| Worst scenario / best scenario | -$0.79 / $1.13 |
| CVaR (tail mean) | -$0.41 |
| Probability of loss | 41.6% |
| Max-loss bound (analytic) | $1.16 |
| P95 path drawdown vs limit | $0.39 vs $100.00 |
| Expected max drawdown | $0.17 |
| Certainty equivalent (CARA) | $0.05 |
| Gross exposure / capital used | $13.41 / $6.70 |
| Estimated costs (fees + spread/slippage + funding) | $0.02 |
| Risk scale applied | 1.000 |

Concentration by cluster: BTC 1.3%
Concentration by venue: 1024ex_testnet 1.3%

## Allocation

| Instrument | Venue | Side | Size | Entry est. | Notional/premium | Weight | E[P&L] | Worst | Max-loss bound | Kelly f* / cap (group) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | 1024ex_testnet | long | 0.0003 | 44,693.286000 | $13.41 | 1.3% | $0.05 | -$0.79 | $1.16 | 11.837 / 2.959 |

- **btc_perp_1024ex** caps (units): position_size 0.01118, kelly 0.06619, liquidity 0.04037, concentration 0.01342. Costs: fees $0.02, spread/slippage $0.00, funding $0.00. exit:time_stop=100%; no stop: max loss bound uses a 5-sigma horizon move (8.51%)

## Exact orders

| Client order id | Mode | Venue | Symbol | Action | Side | Type | Limit | Size | TIF | Sent | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-82e-81a5ed-01-btc_perp_1024ex | TESTNET | 1024ex_testnet | BTC-USDC | buy | long | limit | 44,737.980000 | 0.0003 | IOC | replayed | rejected (testnet: TRADE_INSUFFICIENT_MARGIN: Insufficient margin: 6.717407 required, 0.000000 available) |

- `pf-82e-81a5ed-01-btc_perp_1024ex` was replayed from the recording of the 1024EX testnet (api-testnet-stable.1024ex.com): rejected - venue reply: testnet: TRADE_INSUFFICIENT_MARGIN: Insufficient margin: 6.717407 required, 0.000000 available.

## Results at decision time

Equity $1,000.00 · cash $1,000.00 · realised $0.00 · unrealised $0.00 · fees $0.00 · funding $0.00
_replayed from the event ledger at decision time: spread, slippage and entry fees are realised immediately_

## Entry, exit, rebalance and time-stop triggers

| Trigger | Kind | Instrument | Condition | Action |
| --- | --- | --- | --- | --- |
| entry-btc_perp_1024ex | entry | btc_perp_1024ex | fill long 0.0003 at or better than 44693.3 (IOC remainder cancelled) | enter position |
| rebalance-btc_perp_1024ex | rebalance | btc_perp_1024ex | \|mark / 44693.3 - 1\| >= 0.02 or funding rate changes sign | re-run PositionForge with the ledger marks and resize |
| time-stop | time_stop | portfolio | time >= 2026-12-18T22:00:00+00:00 | close every open position that has not settled |
| terms-change | rebalance | portfolio | any contract's settlement terms hash differs from the ledger record | stop adding risk; re-run hedge validation |

## Scenario model

correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling. 4,000 scenarios × 8 steps, seed `373829260`, effective sample size 3,999, entropy pooling converged.

| Underlying | Anchor | Vol (ann.) | Vol source | E[return] to time stop | Drift (ann.) |
| --- | --- | --- | --- | --- | --- |
| BTC | 44,697.135000 (binance, FIXTURE) | 60.0% | BTCUSDT 1h closes 2026-12-11T15:00:00+00:00 to 2026-12-18T14:59:59.999000+00:00 (168 candles) | 0.50% | 619.3% |

| View | Target | Achieved | Prior |
| --- | --- | --- | --- |
| E[return to time stop] [BTC] | 0.0050 | 0.0050 | 0.0052 |

Equations:
- `ln S(t+dt) = ln S(t) + (mu - sigma^2/2) dt + sigma sqrt(dt) Z,  Z ~ N(0, Corr)`
- `settlement value on index I at t: S(t) exp(e_I,t),  e ~ N(0, b^2), e = 0 for the Binance reference`
- `q = argmin KL(q || p) s.t. E_q[g_j] = v_j  (entropy pooling)`
- `CE = -(C / gamma) ln E_q[exp(-gamma X / C)]`
- `binary Kelly f* = (p - c) / (1 - c);  linear Kelly f* = E[r] / Var[r];  cap = kelly_fraction x f*`
- `CVaR_c = E_q[X | X in worst (1 - c) tail]`

## Attribution

| Instrument | Basis | Price | Funding | Fees | Spread/slippage | Settlement | Total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | expected_at_horizon | $0.07 | -$0.00 | -$0.02 | -$0.00 | $0.00 | $0.05 |

## Instruments and provenance

| Id | Instrument | Kind | Status | Data | Reference | Provenance |
| --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | 1024EX testnet BTC-USDC perpetual | perpetual | active | FIXTURE | 44,701.350000 | 1024ex_testnet [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · retrieved 2026-12-18T14:56:44.832988Z · fixture 1024ex_testnet/perp_BTC-USDC_ticker.json |
| btc_reference | Binance BTCUSDT spot (reference only) | reference | reference | FIXTURE | 44,697.135000 | binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T14:56:45.063600Z · fixture binance/bookTicker_BTCUSDT.json |

- btc_reference issues: reference only: Binance is never traded by PositionForge

## Sources

| Source | Resource | Status | Retrieved | Latency | Note |
| --- | --- | --- | --- | --- | --- |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T14:56:45.063600Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| 1024ex_testnet | perp:BTC-USDC:spec | FIXTURE | 2026-12-18T14:56:44.705730Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_spec.json |
| 1024ex_testnet | perp:BTC-USDC:ticker | FIXTURE | 2026-12-18T14:56:44.832988Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_ticker.json |
| 1024ex_testnet | perp:BTC-USDC:orderbook | FIXTURE | 2026-12-18T14:56:44.927986Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_orderbook.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T14:56:45.063600Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | klines:BTCUSDT:1h:168 | FIXTURE | 2026-12-18T14:56:45.198419Z | n/a | fixture binance/klines_BTCUSDT_1h_168.json |

## Assumptions

| Assumption | Value | Source | Detail |
| --- | --- | --- | --- |
| BTC scenario anchor | 44697.1 | observed | binance BTCUSDT best bid/ask mid |
| BTC volatility (annualised) | 0.6001 | observed | BTCUSDT 1h closes 2026-12-11T15:00:00+00:00 to 2026-12-18T14:59:59.999000+00:00 (168 candles) |
| correlation | single underlying | derived |  |
| btc_perp_1024ex fee model | bps_of_notional | default_assumption | 1024EX perp fees are not exposed by the public API; 5 bps taker assumed |
| btc_perp_1024ex funding | 0.00005000 per 8h | observed | current rate assumed to persist over the holding period |
| btc_perp_1024ex venue basis | 0.94 bps | observed | venue mark vs reference held constant through the horizon |
| index basis at settlement | 6 bps std-dev | request | different settlement indices diverge by this much at the settlement instant |
| stops | evaluated on a 9-point grid | derived | intra-step gaps beyond a stop are captured as gap losses |
| exit costs | observed half-spread plus taker fee | observed |  |

## Notices

- ℹ️ **instrument_not_live**: btc_perp_1024ex: market data is fixture, not live
- ℹ️ **instrument_not_live**: btc_reference: market data is fixture, not live
- ⚠️ **testnet_order_not_filled**: pf-82e-81a5ed-01-btc_perp_1024ex: TRADE_INSUFFICIENT_MARGIN: Insufficient margin: 6.717407 required, 0.000000 available

## Ledger

`/private/tmp/claude-501/s/249034955185/scratchpad/pf/rec-home/positionforge/ledgers/pf-20261218T1456-16482e-81a5ed.jsonl` · 2 events · head `78a907cc9b2ba6b7…` (replay with `positionforge ledger replay pf-20261218T1456-16482e-81a5ed`)

## Run record

- Request `pos-f9b12639f38a4381a5ed` · positionforge 0.1.0 · schema positionforge.v1
- As of 2026-12-18T14:56:44Z · started 2026-12-18T14:56:55.878457Z · 26 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=1)
- Code `e19b43d7e0a1-dirty` · config `502be25d844af9e2` · input sha256 `16482e8c3a4d40b4…`
- Simulation seed `373829260`
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T14:56:55.621878Z
