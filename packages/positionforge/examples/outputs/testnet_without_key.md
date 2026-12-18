# PositionForge · Testnet execution requested without 1024EX testnet credentials

> **NO ORDERS — the decision is no position or a rejection; nothing was submitted or simulated.**
> NO ORDERS EXECUTED: the portfolio was rejected; any orders shown are plan-only.

**Status:** `rejected` · **Decision:** `rejected` · **Capital:** $10,000.00 · **As of:** 2026-12-18T15:02:18Z · **Portfolio:** `pf-20261218T1502-fd7bac-e09309`

## Why this portfolio was rejected

- REFUSED: testnet execution needs EX1024_TESTNET_API_KEY and EX1024_TESTNET_API_SECRET (environment or ~/.snowbank/secrets.env); none were configured (as recorded). Nothing was sent. Re-run with execution.mode='paper' or allow_paper_fallback=true.

## Summary

This plan was rejected before any orders were sent. The intended trade was a long position of 0.0243 BTC perpetual (btc_perp_1024ex) with a notional of 1089.24 USD against a capital base of 10000.0 USD. The expected P&L was 9.4 USD with a worst-case P&L of -57.08 USD and a CVaR of -29.62 USD. The execution mode is plan_only, meaning no live or paper orders were routed.

No hedges were requested for this portfolio. The single allocation leg is described as a standalone position with no accompanying protective legs.

The plan was refused outright because testnet execution requires EX1024_TESTNET_API_KEY and EX1024_TESTNET_API_SECRET, and neither was configured. Nothing was sent to any venue.

The worst-case P&L is -57.08 USD, which exceeds the max loss bound of 94.11 USD only by remaining below it, but a probability of loss of 0.3135 means roughly one-in-three scenarios end in a loss.

The 5th-percentile P&L stands at -21.4 USD, indicating meaningful left-tail exposure even in the more moderate adverse scenarios.

If the rejection is resolved and the position is entered, a rebalance trigger fires when the mark price deviates by 0.02 or more from the 44824.5 entry level, or when the funding rate changes sign — either event could force unplanned activity.

The plan would change if execution credentials (EX1024_TESTNET_API_KEY and EX1024_TESTNET_API_SECRET) are properly configured, or if execution.mode is set to 'paper' or allow_paper_fallback is set to true, as stated in the rejection reason. Once live, the entry trigger requires a fill of long 0.0243 at or better than 44824.5 on an IOC basis. A rebalance is triggered when the mark price moves 0.02 or more from 44824.5, when the funding rate changes sign, or when any contract's settlement terms hash differs from the ledger record. A time stop fires at 2026-12-18T22:00:00+00:00.

_Narrative: fixture, numbers verified against computed facts._

## Risk and return (scenario-weighted, at the time stop)

| Metric | Value |
| --- | --- |
| Expected P&L | $9.40 |
| Median P&L | $9.49 |
| 5th / 95th percentile | -$21.40 / $40.82 |
| Worst scenario / best scenario | -$57.08 / $70.35 |
| CVaR (tail mean) | -$29.62 |
| Probability of loss | 31.3% |
| Max-loss bound (analytic) | $94.11 |
| P95 path drawdown vs limit | $27.76 vs $500.00 |
| Expected max drawdown | $12.03 |
| Certainty equivalent (CARA) | $9.34 |
| Gross exposure / capital used | $1,089.24 / $544.62 |
| Estimated costs (fees + spread/slippage + funding) | $1.88 |
| Risk scale applied | 1.000 |

Concentration by cluster: BTC 10.9%
Concentration by venue: 1024ex_testnet 10.9%

## Allocation

| Instrument | Venue | Side | Size | Entry est. | Notional/premium | Weight | E[P&L] | Worst | Max-loss bound | Kelly f* / cap (group) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | 1024ex_testnet | long | 0.0243 | 44,824.542696 | $1,089.24 | 10.9% | $9.40 | -$57.08 | $94.11 | 28.963 / 7.241 |

- **btc_perp_1024ex** caps (units): position_size 0.06693, kelly 1.615, liquidity 0.0244, concentration 0.1339. Costs: fees $1.38, spread/slippage $0.46, funding $0.05. exit:time_stop=100%; no stop: max loss bound uses a 5-sigma horizon move (8.49%)

## Exact orders

| Client order id | Mode | Venue | Symbol | Action | Side | Type | Limit | Size | TIF | Sent | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-bac-e09309-01-btc_perp_1024ex | PLAN_ONLY | 1024ex_testnet | BTC-USDC | buy | long | limit | 44,862.233000 | 0.0243 | IOC | - | planned |

## Entry, exit, rebalance and time-stop triggers

| Trigger | Kind | Instrument | Condition | Action |
| --- | --- | --- | --- | --- |
| entry-btc_perp_1024ex | entry | btc_perp_1024ex | fill long 0.0243 at or better than 44824.5 (IOC remainder cancelled) | enter position |
| rebalance-btc_perp_1024ex | rebalance | btc_perp_1024ex | \|mark / 44824.5 - 1\| >= 0.02 or funding rate changes sign | re-run PositionForge with the ledger marks and resize |
| time-stop | time_stop | portfolio | time >= 2026-12-18T22:00:00+00:00 | close every open position that has not settled |
| terms-change | rebalance | portfolio | any contract's settlement terms hash differs from the ledger record | stop adding risk; re-run hedge validation |

## Scenario model

correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling. 4,000 scenarios × 7 steps, seed `4252740648`, effective sample size 3,999, entropy pooling converged.

| Underlying | Anchor | Vol (ann.) | Vol source | E[return] to time stop | Drift (ann.) |
| --- | --- | --- | --- | --- | --- |
| BTC | 44,818.615000 (binance, FIXTURE) | 60.2% | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) | 1.00% | 1252.1% |

| View | Target | Achieved | Prior |
| --- | --- | --- | --- |
| E[return to time stop] [BTC] | 0.0100 | 0.0100 | 0.0097 |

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
| btc_perp_1024ex | expected_at_horizon | $11.28 | -$0.05 | -$1.38 | -$0.46 | $0.00 | $9.40 |

## Instruments and provenance

| Id | Instrument | Kind | Status | Data | Reference | Provenance |
| --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | 1024EX testnet BTC-USDC perpetual | perpetual | active | FIXTURE | 44,821.750000 | 1024ex_testnet [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · retrieved 2026-12-18T15:02:19.275754Z · fixture 1024ex_testnet/perp_BTC-USDC_ticker.json |
| btc_reference | Binance BTCUSDT spot (reference only) | reference | reference | FIXTURE | 44,818.615000 | binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T15:02:19.542177Z · fixture binance/bookTicker_BTCUSDT.json |

- btc_reference issues: reference only: Binance is never traded by PositionForge

## Sources

| Source | Resource | Status | Retrieved | Latency | Note |
| --- | --- | --- | --- | --- | --- |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| 1024ex_testnet | perp:BTC-USDC:spec | FIXTURE | 2026-12-18T15:02:19.157141Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_spec.json |
| 1024ex_testnet | perp:BTC-USDC:ticker | FIXTURE | 2026-12-18T15:02:19.275754Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_ticker.json |
| 1024ex_testnet | perp:BTC-USDC:orderbook | FIXTURE | 2026-12-18T15:02:19.355891Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_orderbook.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | klines:BTCUSDT:1h:168 | FIXTURE | 2026-12-18T15:02:19.673256Z | n/a | fixture binance/klines_BTCUSDT_1h_168.json |

## Assumptions

| Assumption | Value | Source | Detail |
| --- | --- | --- | --- |
| BTC scenario anchor | 44818.6 | observed | binance BTCUSDT best bid/ask mid |
| BTC volatility (annualised) | 0.6022 | observed | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) |
| correlation | single underlying | derived |  |
| btc_perp_1024ex fee model | bps_of_notional | default_assumption | 1024EX perp fees are not exposed by the public API; 5 bps taker assumed |
| btc_perp_1024ex funding | 0.00005000 per 8h | observed | current rate assumed to persist over the holding period |
| btc_perp_1024ex venue basis | 0.70 bps | observed | venue mark vs reference held constant through the horizon |
| index basis at settlement | 6 bps std-dev | request | different settlement indices diverge by this much at the settlement instant |
| stops | evaluated on a 8-point grid | derived | intra-step gaps beyond a stop are captured as gap losses |
| exit costs | observed half-spread plus taker fee | observed |  |

## Notices

- ℹ️ **instrument_not_live**: btc_perp_1024ex: market data is fixture, not live
- ℹ️ **instrument_not_live**: btc_reference: market data is fixture, not live

## Run record

- Request `pos-192cb7e4bab240e09309` · positionforge 0.1.0 · schema positionforge.v1
- As of 2026-12-18T15:02:18Z · started 2026-12-18T15:04:10.691938Z · 9 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=1)
- Code `3c2737e82ad2-dirty` · config `175e17ca3ba9e793` · input sha256 `fd7bac28cffde3ad…`
- Simulation seed `4252740648`
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T15:04:01.514632Z
