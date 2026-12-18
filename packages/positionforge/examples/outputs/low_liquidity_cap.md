# PositionForge · Strong BTC view on the thin 1024EX testnet perp book

> **PAPER EXECUTION — simulated fills against observed books; no order reached any venue; no funds moved.**
> PAPER: every order is simulated against the observed order book. No order reaches any venue; no funds move.

**Status:** `complete` · **Decision:** `positions` · **Capital:** $25,000.00 · **As of:** 2026-12-18T14:59:30Z · **Portfolio:** `pf-20261218T1459-59d6a5-2faf63`

## Summary

This paper-traded portfolio takes a single standalone long position of 0.0243 BTC perpetual (btc_perp_1024ex) with a notional value of 1089.24 USD against a capital base of 25000.0 USD. The position was filled in paper simulation against the observed book at an entry price of 44824.5. Expected P&L is 11.57 USD with a worst-case P&L of -51.64 USD and a max loss bound of 94.42 USD. The probability of loss stands at 0.2689, and the 95% CVaR is -27.22 USD.

No hedges were requested or applied to this portfolio. The position is carried as a standalone long with no accompanying protective legs.

The worst-case P&L is -51.64 USD, which could materialize under adverse moves in the BTC perpetual market.

A rebalance is triggered when the mark price deviates by 0.02 or more from the entry of 44824.5, or if the funding rate changes sign — either event could force repositioning at unfavorable levels.

A time stop at 2026-12-18T22:00:00+00:00 imposes a hard exit window, potentially forcing closure during illiquid conditions.

Any change in a contract's settlement terms hash versus the ledger record triggers a rebalance, exposing the position to unexpected structural changes in the instrument.

The plan would change if the mark price moves 0.02 or more from the entry of 44824.5, if the funding rate changes sign, if the time stop at 2026-12-18T22:00:00+00:00 is reached, or if any contract's settlement terms hash differs from the ledger record. Any of these triggers would prompt a rebalance or exit.

_Narrative: fixture, numbers verified against computed facts._

## Risk and return (scenario-weighted, at the time stop)

| Metric | Value |
| --- | --- |
| Expected P&L | $11.57 |
| Median P&L | $11.64 |
| 5th / 95th percentile | -$20.34 / $42.52 |
| Worst scenario / best scenario | -$51.64 / $86.06 |
| CVaR (tail mean) | -$27.22 |
| Probability of loss | 26.9% |
| Max-loss bound (analytic) | $94.42 |
| P95 path drawdown vs limit | $27.14 vs $2,500.00 |
| Expected max drawdown | $11.90 |
| Certainty equivalent (CARA) | $11.55 |
| Gross exposure / capital used | $1,089.24 / $544.62 |
| Estimated costs (fees + spread/slippage + funding) | $1.88 |
| Risk scale applied | 1.000 |

Concentration by cluster: BTC 4.4%
Concentration by venue: 1024ex_testnet 4.4%

## Allocation

| Instrument | Venue | Side | Size | Entry est. | Notional/premium | Weight | E[P&L] | Worst | Max-loss bound | Kelly f* / cap (group) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | 1024ex_testnet | long | 0.0243 | 44,824.542696 | $1,089.24 | 4.4% | $11.57 | -$51.64 | $94.42 | 35.219 / 17.610 |

- **btc_perp_1024ex** caps (units): position_size 0.2789, kelly 9.821, liquidity 0.0244, concentration 0.3346. Costs: fees $1.38, spread/slippage $0.46, funding $0.05. exit:time_stop=100%; no stop: max loss bound uses a 5-sigma horizon move (8.52%)

## Exact orders

| Client order id | Mode | Venue | Symbol | Action | Side | Type | Limit | Size | TIF | Sent | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-6a5-2faf63-01-btc_perp_1024ex | PAPER | 1024ex_testnet | BTC-USDC | buy | long | limit | 44,862.233000 | 0.0243 | IOC | simulated | filled |

## Fill ledger

| Fill | Mode | Instrument | Side | Price | Size | Notional | Fee | Slippage vs mid | Book |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-6a5-2faf63-01-btc_perp_1024ex-f1 | PAPER | btc_perp_1024ex | long | 44,824.542696 | 0.0243 | $1,089.24 | $0.5446 | $0.4554 | FIXTURE 2026-12-18T15:02:19.355891Z |

## Results at decision time

Equity $24,999.00 · cash $24,999.46 · realised -$0.54 · unrealised -$0.46 · fees $0.54 · funding $0.00
_replayed from the event ledger at decision time: spread, slippage and entry fees are realised immediately_

| Position | Mode | Side | Size | Avg entry | Mark | Unrealised | Fees |
| --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp_1024ex | PAPER | long | 0.0243 | 44,824.542696 | 44,805.803000 | -$0.46 | $0.5446 |

## Entry, exit, rebalance and time-stop triggers

| Trigger | Kind | Instrument | Condition | Action |
| --- | --- | --- | --- | --- |
| entry-btc_perp_1024ex | entry | btc_perp_1024ex | fill long 0.0243 at or better than 44824.5 (IOC remainder cancelled) | enter position |
| rebalance-btc_perp_1024ex | rebalance | btc_perp_1024ex | \|mark / 44824.5 - 1\| >= 0.02 or funding rate changes sign | re-run PositionForge with the ledger marks and resize |
| time-stop | time_stop | portfolio | time >= 2026-12-18T22:00:00+00:00 | close every open position that has not settled |
| terms-change | rebalance | portfolio | any contract's settlement terms hash differs from the ledger record | stop adding risk; re-run hedge validation |

## Scenario model

correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling. 4,000 scenarios × 8 steps, seed `1507239394`, effective sample size 3,995, entropy pooling converged.

| Underlying | Anchor | Vol (ann.) | Vol source | E[return] to time stop | Drift (ann.) |
| --- | --- | --- | --- | --- | --- |
| BTC | 44,818.615000 (binance, FIXTURE) | 60.2% | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) | 1.20% | 1491.0% |

| View | Target | Achieved | Prior |
| --- | --- | --- | --- |
| E[return to time stop] [BTC] | 0.0120 | 0.0120 | 0.0114 |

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
| btc_perp_1024ex | expected_at_horizon | $13.45 | -$0.05 | -$1.38 | -$0.46 | $0.00 | $11.57 |
| btc_perp_1024ex | realized_to_date | $0.00 | $0.00 | -$0.54 | -$0.46 | $0.00 | -$1.00 |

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
| stops | evaluated on a 9-point grid | derived | intra-step gaps beyond a stop are captured as gap losses |
| exit costs | observed half-spread plus taker fee | observed |  |

## Notices

- ℹ️ **instrument_not_live**: btc_perp_1024ex: market data is fixture, not live
- ℹ️ **instrument_not_live**: btc_reference: market data is fixture, not live

## Ledger

`/private/tmp/claude-501/s/249034955185/scratchpad/pf/demo-home/positionforge/ledgers/pf-20261218T1459-59d6a5-2faf63.jsonl` · 4 events · head `0d4bbee27805668c…` (replay with `positionforge ledger replay pf-20261218T1459-59d6a5-2faf63`)

## Run record

- Request `pos-72927c63499e402faf63` · positionforge 0.1.0 · schema positionforge.v1
- As of 2026-12-18T14:59:30Z · started 2026-12-18T15:04:10.602169Z · 12 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=1)
- Code `3c2737e82ad2-dirty` · config `175e17ca3ba9e793` · input sha256 `59d6a5e2bd177f84…`
- Simulation seed `1507239394`
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T15:03:30.233751Z
