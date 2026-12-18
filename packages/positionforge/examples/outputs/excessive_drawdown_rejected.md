# PositionForge · Fixed 0.2 BTC long against a 1% drawdown limit

> **NO ORDERS — the decision is no position or a rejection; nothing was submitted or simulated.**
> NO ORDERS EXECUTED: the portfolio was rejected; any orders shown are plan-only.

**Status:** `rejected` · **Decision:** `rejected` · **Capital:** $20,000.00 · **As of:** 2026-12-18T14:59:18Z · **Portfolio:** `pf-20261218T1459-80ac08-ed89d1`

## Why this portfolio was rejected

- fixed positions breach a limit: CVaR(95%) loss 313.08 exceeds the drawdown budget 200.00
- fixed positions breach a limit: 95th-percentile path drawdown 280.69 exceeds the limit 200.00
- largest compliant scale for the requested positions: 0.639x

## Summary

This plan proposed a long position of 0.2 BTC perpetual with a notional value of 8973.73 USD against a capital base of 20000.0 USD, running in plan_only execution mode. The position was rejected because CVaR(95%) loss of 313.08 exceeds the drawdown budget of 200.00, and the 95th-percentile path drawdown of 280.69 also exceeds the 200.00 limit. The largest compliant scale for the requested positions would have been 0.639x of the proposed size. No orders were filled; the entry remains in planned status only.

No hedges were requested or evaluated for this trade. The position was sized as a standalone long without any protective legs, and the resulting unhedged risk profile is what caused both the CVaR and drawdown limits to bind, leading to outright rejection.

The probability of loss on the proposed position stands at 0.4821, meaning nearly half of scenarios result in a loss.

The worst-case P&L is -516.43 USD, well above the max loss bound of 792.51 USD and far in excess of the 200.00 drawdown budget.

The 5th-percentile P&L outcome is -248.23 USD, which alone exceeds the drawdown budget of 200.00.

Without any hedge, the position carries full directional BTC exposure, and no protective structure offsets adverse moves.

The plan would change if the position were scaled down to at most 0.639x of the requested size, which is the largest compliant scale cited. Additionally, the entry trigger requires a fill at or better than 44868.7 on an IOC basis; if the mark price moves 0.02 or more from 44868.7 or the funding rate changes sign, a rebalance would be triggered. A time stop is set at 2026-12-18T22:00:00+00:00, after which the plan expires. Any change in a contract's settlement terms hash versus the ledger record would also force a rebalance.

_Narrative: fixture, numbers verified against computed facts._

## Risk and return (scenario-weighted, at the time stop)

| Metric | Value |
| --- | --- |
| Expected P&L | $4.42 |
| Median P&L | $6.63 |
| 5th / 95th percentile | -$248.23 / $254.78 |
| Worst scenario / best scenario | -$516.43 / $535.98 |
| CVaR (tail mean) | -$311.76 |
| Probability of loss | 48.2% |
| Max-loss bound (analytic) | $792.51 |
| P95 path drawdown vs limit | $279.38 vs $200.00 |
| Expected max drawdown | $129.84 |
| Certainty equivalent (CARA) | $2.70 |
| Gross exposure / capital used | $8,973.73 / $4,486.87 |
| Estimated costs (fees + spread/slippage + funding) | $34.20 |
| Risk scale applied | 1.000 |

Binding limits: CVaR(95%) loss 311.76 exceeds the drawdown budget 200.00; 95th-percentile path drawdown 279.38 exceeds the limit 200.00

Concentration by cluster: BTC 44.9%
Concentration by venue: riverbit_testnet 44.9%

## Allocation

| Instrument | Venue | Side | Size | Entry est. | Notional/premium | Weight | E[P&L] | Worst | Max-loss bound | Kelly f* / cap (group) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp | riverbit_testnet | long | 0.2 | 44,868.654850 | $8,973.73 | 44.9% | $4.42 | -$516.43 | $792.51 | 1.216 / 0.304 |

- **btc_perp** caps (units): position_size 0.3565, kelly 0.1355, liquidity 0.2906, concentration 0.3565. Costs: fees $18.08, spread/slippage $15.33, funding $0.79. exit:time_stop=100%; no stop: max loss bound uses a 5-sigma horizon move (8.52%)

## Exact orders

| Client order id | Mode | Venue | Symbol | Action | Side | Type | Limit | Size | TIF | Sent | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-c08-ed89d1-01-btc_perp | PLAN_ONLY | riverbit_testnet | BTC | buy | long | limit | 45,112.000000 | 0.2 | IOC | - | planned |

## Entry, exit, rebalance and time-stop triggers

| Trigger | Kind | Instrument | Condition | Action |
| --- | --- | --- | --- | --- |
| entry-btc_perp | entry | btc_perp | fill long 0.2 at or better than 44868.7 (IOC remainder cancelled) | enter position |
| rebalance-btc_perp | rebalance | btc_perp | \|mark / 44868.7 - 1\| >= 0.02 or funding rate changes sign | re-run PositionForge with the ledger marks and resize |
| time-stop | time_stop | portfolio | time >= 2026-12-18T22:00:00+00:00 | close every open position that has not settled |
| terms-change | rebalance | portfolio | any contract's settlement terms hash differs from the ledger record | stop adding risk; re-run hedge validation |

## Scenario model

correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling. 4,000 scenarios × 8 steps, seed `2158757951`, effective sample size 4,000, entropy pooling converged.

| Underlying | Anchor | Vol (ann.) | Vol source | E[return] to time stop | Drift (ann.) |
| --- | --- | --- | --- | --- | --- |
| BTC | 44,818.615000 (binance, FIXTURE) | 60.2% | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) | 0.60% | 747.4% |

| View | Target | Achieved | Prior |
| --- | --- | --- | --- |
| E[return to time stop] [BTC] | 0.0060 | 0.0060 | 0.0060 |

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
| btc_perp | expected_at_horizon | $38.62 | -$0.79 | -$18.08 | -$15.33 | $0.00 | $4.42 |

## Instruments and provenance

| Id | Instrument | Kind | Status | Data | Reference | Provenance |
| --- | --- | --- | --- | --- | --- | --- |
| btc_perp | Riverbit testnet BTC perpetual | perpetual | active | FIXTURE | 44,717.000000 | riverbit_testnet [FIXTURE] · https://pre-api.riverbit.io/info {'type': 'metaAndAssetCtxs'} · retrieved 2026-12-18T14:59:42.369772Z · fixture riverbit_testnet/info_metaAndAssetCtxs.json |
| btc_reference | Binance BTCUSDT spot (reference only) | reference | reference | FIXTURE | 44,818.615000 | binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T15:02:19.542177Z · fixture binance/bookTicker_BTCUSDT.json |

- btc_perp issues: tick size derived from the 5-significant-figure rule; min notional 10 USD assumed (not published)
- btc_reference issues: reference only: Binance is never traded by PositionForge

## Sources

| Source | Resource | Status | Retrieved | Latency | Note |
| --- | --- | --- | --- | --- | --- |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | klines:BTCUSDT:1h:168 | FIXTURE | 2026-12-18T15:02:19.673256Z | n/a | fixture binance/klines_BTCUSDT_1h_168.json |
| riverbit_testnet | info:l2Book:BTC | FIXTURE | 2026-12-18T14:59:42.572603Z | n/a | fixture riverbit_testnet/info_l2Book_BTC.json |
| riverbit_testnet | info:metaAndAssetCtxs | FIXTURE | 2026-12-18T14:59:42.369772Z | n/a | fixture riverbit_testnet/info_metaAndAssetCtxs.json |

## Assumptions

| Assumption | Value | Source | Detail |
| --- | --- | --- | --- |
| BTC scenario anchor | 44818.6 | observed | binance BTCUSDT best bid/ask mid |
| BTC volatility (annualised) | 0.6022 | observed | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) |
| correlation | single underlying | derived |  |
| btc_perp fee model | bps_of_notional | default_assumption | Riverbit does not publish fee rates via /info; 4.5 bps taker assumed (Hyperliquid-style base tier) |
| btc_perp funding | 0.00001250 per 1h | observed | current rate assumed to persist over the holding period |
| btc_perp venue basis | -22.67 bps | observed | venue mark vs reference held constant through the horizon |
| index basis at settlement | 6 bps std-dev | request | different settlement indices diverge by this much at the settlement instant |
| stops | evaluated on a 9-point grid | derived | intra-step gaps beyond a stop are captured as gap losses |
| exit costs | observed half-spread plus taker fee | observed |  |

## Notices

- ℹ️ **instrument_not_live**: btc_perp: market data is fixture, not live
- ℹ️ **instrument_not_live**: btc_reference: market data is fixture, not live

## Run record

- Request `pos-58d7bf6664034aed89d1` · positionforge 0.1.0 · schema positionforge.v1
- As of 2026-12-18T14:59:18Z · started 2026-12-18T15:14:44.460887Z · 30 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=1)
- Code `e762005658d9-dirty` · config `175e17ca3ba9e793` · input sha256 `80ac083fd219586c…`
- Simulation seed `2158757951`
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T15:03:22.492071Z
