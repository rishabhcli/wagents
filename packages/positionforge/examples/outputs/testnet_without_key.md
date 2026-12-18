# PositionForge · Testnet execution requested without 1024EX testnet credentials

> **NO ORDERS — the decision is no position or a rejection; nothing was submitted or simulated.**
> NO ORDERS EXECUTED: the portfolio was rejected; any orders shown are plan-only.

**Status:** `rejected` · **Decision:** `rejected` · **Capital:** $10,000.00 · **As of:** 2026-12-18T10:04:25Z · **Portfolio:** `pf-20261218T1004-f3b65b-0c82a9`

## Why this portfolio was rejected

- REFUSED: testnet execution needs EX1024_TESTNET_API_KEY and EX1024_TESTNET_API_SECRET (environment or ~/.snowbank/secrets.env). Nothing was sent. Re-run with execution.mode='paper' or allow_paper_fallback=true.

## Summary

This portfolio plan targets a long position of 0.0237 BTC perpetual (btc_perp_1024ex) with a notional of 1049.87 USD against a capital base of 10000.0 USD. The expected P&L is 9.06 USD with a worst-case P&L of -93.31 USD. However, the decision is "rejected" because testnet execution credentials are missing. The execution mode is plan_only, meaning no orders were sent.

No hedges were included in this portfolio; the hedges array is empty. The single allocation leg is described as a "standalone position" with no accompanying protective legs. There is no stated reasoning for hedge acceptance, proxy substitution, or rejection because no hedge candidates were evaluated.

The plan was rejected outright due to missing API credentials (EX1024_TESTNET_API_KEY and EX1024_TESTNET_API_SECRET), so no position is live and no P&L can be realized.

The worst-case P&L is -93.31 USD and the max loss bound is 122.6 USD; the position is unhedged as a standalone long.

The probability of loss is 0.3651, and the 5th-percentile P&L (p05_pnl) is -29.43 USD.

CVaR at 95% confidence is -39.73 USD, indicating meaningful tail risk if the position were active.

A rebalance trigger fires if the mark deviates by 0.02 or more from the entry level of 44298.3, or if the funding rate changes sign — sudden moves could exceed planned loss bounds before rebalancing occurs.

The entry trigger requires a fill of long 0.0237 at or better than 44298.3 (IOC remainder cancelled). A rebalance is triggered when |mark / 44298.3 - 1| >= 0.02 or when the funding rate changes sign. A time stop fires at 2026-12-18T22:00:00+00:00. Additionally, any change in a contract's settlement terms hash versus the ledger record triggers a rebalance. The rejection itself would be resolved by providing the required EX1024_TESTNET_API_KEY and EX1024_TESTNET_API_SECRET, or by re-running with execution.mode='paper' or allow_paper_fallback=true.

_Narrative: fixture, numbers verified against computed facts._

## Risk and return (scenario-weighted, at the time stop)

| Metric | Value |
| --- | --- |
| Expected P&L | $9.06 |
| Median P&L | $8.43 |
| 5th / 95th percentile | -$29.43 / $50.17 |
| Worst scenario / best scenario | -$93.31 / $95.24 |
| CVaR (tail mean) | -$39.73 |
| Probability of loss | 36.5% |
| Max-loss bound (analytic) | $122.60 |
| P95 path drawdown vs limit | $38.98 vs $500.00 |
| Expected max drawdown | $19.00 |
| Certainty equivalent (CARA) | $8.97 |
| Gross exposure / capital used | $1,049.87 / $524.93 |
| Estimated costs (fees + spread/slippage + funding) | $1.74 |
| Risk scale applied | 1.000 |

Concentration by cluster: BTC 10.5%
Concentration by venue: 1024ex_testnet 10.5%

## Allocation

| Instrument | Venue | Side | Size | Entry est. | Notional/premium | Weight | E[P&L] | Worst | Max-loss bound | Kelly f* / cap (group) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | 1024ex_testnet | long | 0.0237 | 44,298.306839 | $1,049.87 | 10.5% | $9.06 | -$93.31 | $122.60 | 16.142 / 4.036 |

- **btc_perp_1024ex** caps (units): position_size 0.06772, kelly 0.911, liquidity 0.02376, concentration 0.1354. Costs: fees $1.28, spread/slippage $0.38, funding $0.08. exit:time_stop=100%; no stop: max loss bound uses a 5-sigma horizon move (11.53%)

## Exact orders

| Client order id | Mode | Venue | Symbol | Action | Side | Type | Limit | Size | TIF | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-65b-0c82a9-01-btc_perp_1024ex | PLAN_ONLY | 1024ex_testnet | BTC-USDC | buy | long | limit | 44,336.184000 | 0.0237 | IOC | planned |

## Entry, exit, rebalance and time-stop triggers

| Trigger | Kind | Instrument | Condition | Action |
| --- | --- | --- | --- | --- |
| entry-btc_perp_1024ex | entry | btc_perp_1024ex | fill long 0.0237 at or better than 44298.3 (IOC remainder cancelled) | enter position |
| rebalance-btc_perp_1024ex | rebalance | btc_perp_1024ex | \|mark / 44298.3 - 1\| >= 0.02 or funding rate changes sign | re-run PositionForge with the ledger marks and resize |
| time-stop | time_stop | portfolio | time >= 2026-12-18T22:00:00+00:00 | close every open position that has not settled |
| terms-change | rebalance | portfolio | any contract's settlement terms hash differs from the ledger record | stop adding risk; re-run hedge validation |

## Scenario model

correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling. 4,000 scenarios × 12 steps, seed `4088814350`, effective sample size 4,000, entropy pooling converged.

| Underlying | Anchor | Vol (ann.) | Vol source | E[return] to time stop | Drift (ann.) |
| --- | --- | --- | --- | --- | --- |
| BTC | 44,301.115000 (binance, FIXTURE) | 62.5% | BTCUSDT 1h closes 2026-12-11T11:00:00+00:00 to 2026-12-18T10:59:59.999000+00:00 (168 candles) | 1.00% | 730.9% |

| View | Target | Achieved | Prior |
| --- | --- | --- | --- |
| E[return to time stop] [BTC] | 0.0100 | 0.0100 | 0.0099 |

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
| btc_perp_1024ex | expected_at_horizon | $10.80 | -$0.08 | -$1.28 | -$0.38 | $0.00 | $9.06 |

## Instruments and provenance

| Id | Instrument | Kind | Status | Data | Reference | Provenance |
| --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | 1024EX testnet BTC-USDC perpetual | perpetual | active | FIXTURE | 44,295.050000 | 1024ex_testnet [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker · retrieved 2026-12-18T10:04:26.413012Z · fixture 1024ex_testnet/perp_BTC-USDC_ticker.json |
| btc_reference | Binance BTCUSDT spot (reference only) | reference | reference | FIXTURE | 44,301.115000 | binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T10:04:26.692506Z · fixture binance/bookTicker_BTCUSDT.json |

- btc_reference issues: reference only: Binance is never traded by PositionForge

## Sources

| Source | Resource | Status | Retrieved | Latency | Note |
| --- | --- | --- | --- | --- | --- |
| 1024ex_testnet | perp:BTC-USDC:spec | FIXTURE | 2026-12-18T10:04:26.285248Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_spec.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T10:04:26.692506Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| 1024ex_testnet | perp:BTC-USDC:ticker | FIXTURE | 2026-12-18T10:04:26.413012Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_ticker.json |
| 1024ex_testnet | perp:BTC-USDC:orderbook | FIXTURE | 2026-12-18T10:04:26.552952Z | n/a | fixture 1024ex_testnet/perp_BTC-USDC_orderbook.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T10:04:26.692506Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | klines:BTCUSDT:1h:168 | FIXTURE | 2026-12-18T10:04:26.829317Z | n/a | fixture binance/klines_BTCUSDT_1h_168.json |

## Assumptions

| Assumption | Value | Source | Detail |
| --- | --- | --- | --- |
| BTC scenario anchor | 44301.1 | observed | binance BTCUSDT best bid/ask mid |
| BTC volatility (annualised) | 0.6252 | observed | BTCUSDT 1h closes 2026-12-11T11:00:00+00:00 to 2026-12-18T10:59:59.999000+00:00 (168 candles) |
| correlation | single underlying | derived |  |
| btc_perp_1024ex fee model | bps_of_notional | default_assumption | 1024EX perp fees are not exposed by the public API; 5 bps taker assumed |
| btc_perp_1024ex funding | 0.00005000 per 8h | observed | current rate assumed to persist over the holding period |
| btc_perp_1024ex venue basis | -1.37 bps | observed | venue mark vs reference held constant through the horizon |
| index basis at settlement | 6 bps std-dev | request | different settlement indices diverge by this much at the settlement instant |
| stops | evaluated on a 13-point grid | derived | intra-step gaps beyond a stop are captured as gap losses |
| exit costs | observed half-spread plus taker fee | observed |  |

## Notices

- ℹ️ **instrument_not_live**: btc_perp_1024ex: market data is fixture, not live
- ℹ️ **instrument_not_live**: btc_reference: market data is fixture, not live

## Run record

- Request `pos-f7be1687f6b6490c82a9` · positionforge 0.1.0 · schema positionforge.v1
- As of 2026-12-18T10:04:25Z · started 2026-12-18T10:04:36.081678Z · 26 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=1)
- Code `61ed3090bd23-dirty` · config `502be25d844af9e2` · input sha256 `f3b65b0ea5e32aaf…`
- Simulation seed `4088814350`
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:04:35.824486Z
