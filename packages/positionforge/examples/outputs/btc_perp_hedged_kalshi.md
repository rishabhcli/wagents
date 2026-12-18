# PositionForge · BTC long on Riverbit testnet, protected by a Kalshi 5pm NO

> **PAPER EXECUTION — simulated fills against observed books; no order reached any venue; no funds moved.**
> PAPER: every order is simulated against the observed order book. No order reaches any venue; no funds move.

**Status:** `complete` · **Decision:** `positions` · **Capital:** $10,000.00 · **As of:** 2026-12-18T14:58:31Z · **Portfolio:** `pf-20261218T1458-9f37ec-378664`

## Summary

This paper-traded portfolio takes a long position in BTC perpetual futures as the primary leg, sized at 0.11144 contracts with notional exposure of 4999.19 USD against total capital of 10000.0 USD. It is hedged with a proxy hedge on a Kalshi BTC binary event contract, buying 93 "no" contracts at a notional cost of 38.77 USD. The combined expected P&L is 11.11 USD with a worst-case portfolio loss of -215.14 USD. Both orders were filled in paper simulation against the observed book.

The Kalshi binary contract is classified as a proxy hedge rather than a direct hedge because, while it shares the same underlying asset (BTC), it references a different settlement index (cf_brti versus riverbit_oracle for the perpetual), leaving basis risk in play. The scenario correlation of per-unit P&L between the two legs is -0.81, confirming a meaningful but imperfect inverse relationship. The hedge leg is protection bought at an expected cost of -1.57 USD, with a maximum loss bound of 38.77 USD; it is not a standalone directional bet. The "no" side was taken on the binary at 0.4, consistent with a model probability of 0.6 for the buyer side.

Basis risk persists because the perpetual and the Kalshi contract settle on different indices (riverbit_oracle vs cf_brti), so the hedge may not offset the primary leg as intended.

The probability of loss on the combined portfolio is 0.5773, meaning a loss is more likely than a gain on any single instance of this trade.

The 95% CVaR is -115.79 USD, and the 5th-percentile P&L is -95.9 USD, indicating material downside even at moderate confidence.

The hedge expires at settlement observed at 2026-12-18T22:00:00+00:00, after which the perpetual leg would be unhedged if still open.

The perpetual's stop-loss is set at BTC mark <= 43514.1, below which the position exits, locking in a realized loss up to the worst-case of -221.39 USD on that leg alone.

The plan would change if the BTC mark moves 0.02 or more away from 44859.9 or the funding rate changes sign, triggering a rebalance of the perpetual leg. A stop-loss fires if BTC mark falls to or below 43514.1. The hedge leg settles at 2026-12-18T22:00:00+00:00, at which point the hedge expires and must be replaced or the primary position reconsidered. A hard deadline at 2026-12-18T21:00:00+00:00 would also prompt action. If any contract's settlement terms hash differs from the ledger record, a rebalance is triggered immediately.

_Narrative: fixture, numbers verified against computed facts._

## Risk and return (scenario-weighted, at the time stop)

| Metric | Value |
| --- | --- |
| Expected P&L | $11.11 |
| Median P&L | -$12.90 |
| 5th / 95th percentile | -$95.90 / $162.89 |
| Worst scenario / best scenario | -$215.14 / $316.57 |
| CVaR (tail mean) | -$115.79 |
| Probability of loss | 57.7% |
| Max-loss bound (analytic) | $204.41 |
| P95 path drawdown vs limit | $102.92 vs $800.00 |
| Expected max drawdown | $56.27 |
| Certainty equivalent (CARA) | $10.15 |
| Gross exposure / capital used | $5,037.96 / $2,538.37 |
| Estimated costs (fees + spread/slippage + funding) | $20.12 |
| Risk scale applied | 1.000 |

Concentration by cluster: BTC 50.4%
Concentration by venue: riverbit_testnet 50.0%, kalshi 0.4%

## Allocation

| Instrument | Venue | Side | Size | Entry est. | Notional/premium | Weight | E[P&L] | Worst | Max-loss bound | Kelly f* / cap (group) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp | riverbit_testnet | long | 0.11144 | 44,859.934135 | $4,999.19 | 50.0% | $12.68 | -$221.39 | $165.64 | 7.760 / 1.940 |
| kalshi_btc_44500_5pm | kalshi | no | 93 | 0.400000 | $38.77 | 0.4% | -$1.57 | -$38.77 | $38.77 | 7.760 / 1.940 |

- **btc_perp** caps (units): position_size 0.1114, loss_budget 0.2575, kelly 0.429, liquidity 0.1812, concentration 0.2211. Costs: fees $10.08, spread/slippage $7.57, funding $0.43. hedge group btc_perp+kalshi_btc_44500_5pm; exit:stop_loss=4%; exit:time_stop=96%; max loss bound = stop distance + spread + fees (gap risk beyond the stop is in the scenarios)
- **kalshi_btc_44500_5pm** caps (units): position_size 0.1114, loss_budget 0.2575, kelly 0.429, liquidity 0.1812, concentration 0.2211. Costs: fees $1.57, spread/slippage $0.47, funding $0.00. hedge group btc_perp+kalshi_btc_44500_5pm; held to settlement; held to settlement inside the horizon

## Exact orders

| Client order id | Mode | Venue | Symbol | Action | Side | Type | Limit | Size | TIF | Sent | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-7ec-378664-01-btc_perp | PAPER | riverbit_testnet | BTC | buy | long | limit | 44,910.000000 | 0.11144 | IOC | simulated | filled |
| pf-7ec-378664-02-kalshi_btc_44500_5pm | PAPER | kalshi | KXBTCD-26DEC1817-T44499.99 | buy | no | limit | 0.410000 | 93 | IOC | simulated | filled |

## Fill ledger

| Fill | Mode | Instrument | Side | Price | Size | Notional | Fee | Slippage vs mid | Book |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-7ec-378664-01-btc_perp-f1 | PAPER | btc_perp | long | 44,859.934135 | 0.11144 | $4,999.19 | $2.2496 | $7.5706 | FIXTURE 2026-12-18T14:59:42.572603Z |
| pf-7ec-378664-02-kalshi_btc_44500_5pm-f1 | PAPER | kalshi_btc_44500_5pm | no | 0.400000 | 93 | $37.20 | $1.5700 | $0.4650 | FIXTURE 2026-12-18T14:59:41.982362Z |

## Settlement ledger

| Instrument | Status | Settles at | Contracts | Payout/contract | Index/source | Mode |
| --- | --- | --- | --- | --- | --- | --- |
| kalshi_btc_44500_5pm | pending | 2026-12-18T22:00:00Z | 93 | 1.00 | CF Benchmarks' Bitcoin Real-Time Index (BRTI) | PAPER |

## Results at decision time

Equity $9,988.14 · cash $9,958.98 · realised -$3.82 · unrealised -$8.04 · fees $3.82 · funding $0.00
_replayed from the event ledger at decision time: spread, slippage and entry fees are realised immediately_

| Position | Mode | Side | Size | Avg entry | Mark | Unrealised | Fees |
| --- | --- | --- | --- | --- | --- | --- | --- |
| btc_perp | PAPER | long | 0.11144 | 44,859.934135 | 44,792.000000 | -$7.57 | $2.2496 |
| kalshi_btc_44500_5pm | PAPER | no | 93 | 0.400000 | 0.395000 | -$0.47 | $1.5700 |

## Hedge validation

### btc_perp ← kalshi_btc_44500_5pm (protective): **PROXY** — accepted
- same underlying (BTC) but different settlement indices (riverbit_oracle vs cf_brti): basis risk remains
- scenario correlation of per-unit P&L -0.81
- Ratio 834.992020 hedge units per primary unit (50% of the minimum-variance ratio h*=1,670 (coverage options by certainty equivalent: 100% -> CE 7.23; 75% -> CE 8.17; 50% -> CE 8.94; at least 50% coverage is kept because the hedge is part of the thesis))
- Per-unit 5th percentile P&L: unhedged -1,315.9241, hedged -871.4239
- Basis: observed venue-vs-reference basis -22.7 bps; index differences at the settlement instant are simulated

| Term | btc_perp | kalshi_btc_44500_5pm | Match |
| --- | --- | --- | --- |
| underlying | BTC | BTC | ✓ |
| settlement index/source | Riverbit testnet oraclePx / markPx | CF Benchmarks' Bitcoin Real-Time Index (BRTI) | ✗ |
| comparator | — | above | n/a |
| strike | — | 44499.99 | n/a |
| settlement instant | — | 2026-12-18T22:00:00+00:00 | n/a |
| averaging window (s) | — | 60 | n/a |

## Entry, exit, rebalance and time-stop triggers

| Trigger | Kind | Instrument | Condition | Action |
| --- | --- | --- | --- | --- |
| entry-btc_perp | entry | btc_perp | fill long 0.11144 at or better than 44859.9 (IOC remainder cancelled) | enter position |
| stop-btc_perp | stop_loss | btc_perp | BTC mark <= 43514.1 | close btc_perp at market (reduce-only) |
| rebalance-btc_perp | rebalance | btc_perp | \|mark / 44859.9 - 1\| >= 0.02 or funding rate changes sign | re-run PositionForge with the ledger marks and resize |
| entry-kalshi_btc_44500_5pm | entry | kalshi_btc_44500_5pm | fill no 93 at or better than 0.4 (IOC remainder cancelled) | enter position |
| settle-kalshi_btc_44500_5pm | settlement | kalshi_btc_44500_5pm | settlement observed at 2026-12-18T22:00:00+00:00 | record the venue result in the settlement ledger (positionforge ledger mark) |
| time-stop | time_stop | portfolio | time >= 2026-12-18T22:00:00+00:00 | close every open position that has not settled |
| terms-change | rebalance | portfolio | any contract's settlement terms hash differs from the ledger record | stop adding risk; re-run hedge validation |
| hedge-expiry-kalshi_btc_44500_5pm | hedge_expiry | kalshi_btc_44500_5pm | hedge settles at 2026-12-18T22:00:00+00:00 | close or re-hedge btc_perp when the hedge settles |
| deadline | deadline | portfolio | time > 2026-12-18T21:00:00+00:00 | cancel unfilled orders; place no new ones |

## Views vs market

| Contract | Buyer P(YES) | View source / age | Model P(YES) | YES bid / ask | Edge YES / NO after costs |
| --- | --- | --- | --- | --- | --- |
| kalshi_btc_44500_5pm | 0.600 | desk view: spot ETF inflow rebound into the US close / 5.2 h | 0.600 | 0.600 / 0.610 | n/a / -0.0217 |

## Scenario model

correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling. 4,000 scenarios × 8 steps, seed `2671242395`, effective sample size 2,451, entropy pooling converged.

| Underlying | Anchor | Vol (ann.) | Vol source | E[return] to time stop | Drift (ann.) |
| --- | --- | --- | --- | --- | --- |
| BTC | 44,818.615000 (binance, FIXTURE) | 60.2% | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) | 0.80% | 993.7% |

| View | Target | Achieved | Prior |
| --- | --- | --- | --- |
| P(kalshi_btc_44500_5pm YES) [BTC] | 0.6000 | 0.6000 | 0.8140 |
| E[return to time stop] [BTC] | 0.0080 | 0.0080 | 0.0081 |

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
| btc_perp | expected_at_horizon | $30.77 | -$0.43 | -$10.08 | -$7.57 | $0.00 | $12.68 |
| kalshi_btc_44500_5pm | expected_at_horizon | $0.00 | $0.00 | -$1.57 | -$0.47 | $0.46 | -$1.57 |
| btc_perp | realized_to_date | $0.00 | $0.00 | -$2.25 | -$7.57 | $0.00 | -$9.82 |
| kalshi_btc_44500_5pm | realized_to_date | $0.00 | $0.00 | -$1.57 | -$0.47 | $0.00 | -$2.04 |

## Instruments and provenance

| Id | Instrument | Kind | Status | Data | Reference | Provenance |
| --- | --- | --- | --- | --- | --- | --- |
| btc_perp | Riverbit testnet BTC perpetual | perpetual | active | FIXTURE | 44,717.000000 | riverbit_testnet [FIXTURE] · https://pre-api.riverbit.io/info {'type': 'metaAndAssetCtxs'} · retrieved 2026-12-18T14:59:42.369772Z · fixture riverbit_testnet/info_metaAndAssetCtxs.json |
| kalshi_btc_44500_5pm | Kalshi KXBTCD-26DEC1817-T44499.99: Bitcoin price on Dec 18, 2026? $44,500 or above | binary | active | FIXTURE | 0.605000 | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99 · source ts 2026-12-11T21:00:00.905272Z · retrieved 2026-12-18T14:59:41.910047Z · fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |
| btc_reference | Binance BTCUSDT spot (reference only) | reference | reference | FIXTURE | 44,818.615000 | binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T15:02:19.542177Z · fixture binance/bookTicker_BTCUSDT.json |

- btc_perp issues: tick size derived from the 5-significant-figure rule; min notional 10 USD assumed (not published)
- **kalshi_btc_44500_5pm terms** (structured+model; extraction fixture): BTC above 44,499.99 on CF Benchmarks' Bitcoin Real-Time Index (BRTI) at 2026-12-18T22:00:00Z (avg 60s).
  - verified `reference_index`: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - verified `settlement_source`: “CF Benchmarks (https://www.cfbenchmarks.com/data/indices/BRTI?ref=blog.cfbenchmarks.com)”
  - verified `comparator`: “If the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST is above 44499.99 at 5 PM EST on Dec 18, 2026, then the market resolves to Yes.”
  - ambiguity: model: The subtitle says '$44,500 or above' but the rule text uses 'above 44499.99', which is equivalent but could cause confusion if the exact boundary value of 44500.00 were observed—technically 44500.00 > 44499.99 so it resolves Yes, matching the subtitle.
  - ambiguity: model: The rule text says 'before 5 PM EST' for the averaging window and 'at 5 PM EST' for the settlement moment, but the close time is given as 2026-12-18T22:00:00Z which corresponds to 5 PM EST (UTC-5). It is slightly ambiguous whether the final observation is at exactly 5 PM EST or one second before.
  - ambiguity: model: Expected expiration (22:05:00Z) differs from close time (22:00:00Z) by 5 minutes; it is unclear whether settlement value is locked at close time or at expected expiration.
- btc_reference issues: reference only: Binance is never traded by PositionForge

## Sources

| Source | Resource | Status | Retrieved | Latency | Note |
| --- | --- | --- | --- | --- | --- |
| riverbit_testnet | info:metaAndAssetCtxs | FIXTURE | 2026-12-18T14:59:42.369772Z | n/a | fixture riverbit_testnet/info_metaAndAssetCtxs.json |
| kalshi | market:KXBTCD-26DEC1817-T44499.99 | FIXTURE | 2026-12-18T14:59:41.910047Z | n/a | fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |
| riverbit_testnet | info:l2Book:BTC | FIXTURE | 2026-12-18T14:59:42.572603Z | n/a | fixture riverbit_testnet/info_l2Book_BTC.json |
| kalshi | orderbook:KXBTCD-26DEC1817-T44499.99 | FIXTURE | 2026-12-18T14:59:41.982362Z | n/a | fixture kalshi/orderbook_KXBTCD-26DEC1817-T44499.99.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| kalshi | series:KXBTCD | FIXTURE | 2026-12-18T14:59:42.068453Z | n/a | fixture kalshi/series_KXBTCD.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | klines:BTCUSDT:1h:168 | FIXTURE | 2026-12-18T15:02:19.673256Z | n/a | fixture binance/klines_BTCUSDT_1h_168.json |

## Assumptions

| Assumption | Value | Source | Detail |
| --- | --- | --- | --- |
| max_loss_per_position_pct | 0.05 | parsed_constraint | stricter than the structured value None |
| BTC scenario anchor | 44818.6 | observed | binance BTCUSDT best bid/ask mid |
| BTC volatility (annualised) | 0.6022 | observed | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) |
| correlation | single underlying | derived |  |
| btc_perp fee model | bps_of_notional | default_assumption | Riverbit does not publish fee rates via /info; 4.5 bps taker assumed (Hyperliquid-style base tier) |
| btc_perp funding | 0.00001250 per 1h | observed | current rate assumed to persist over the holding period |
| btc_perp venue basis | -22.67 bps | observed | venue mark vs reference held constant through the horizon |
| kalshi_btc_44500_5pm fee model | kalshi_quadratic | default_assumption | Kalshi published taker fee: ceil_to_cent(0.07 x contracts x P x (1 - P)); not exposed by the API |
| index basis at settlement | 6 bps std-dev | request | different settlement indices diverge by this much at the settlement instant |
| stops | evaluated on a 9-point grid | derived | intra-step gaps beyond a stop are captured as gap losses |
| exit costs | observed half-spread plus taker fee | observed |  |

## Notices

- ℹ️ **instrument_not_live**: btc_perp: market data is fixture, not live
- ℹ️ **instrument_not_live**: kalshi_btc_44500_5pm: market data is fixture, not live
- ℹ️ **terms_ambiguities**: kalshi_btc_44500_5pm: model: The subtitle says '$44,500 or above' but the rule text uses 'above 44499.99', which is equivalent but could cause confusion if the exact boundary value of 44500.00 were observed—technically 44500.00 > 44499.99 so it resolves Yes, matching the subtitle.; model: The rule text says 'before 5 PM EST' for the averaging window and 'at 5 PM EST' for the settlement moment, but the close time is given as 2026-12-18T22:00:00Z which corresponds to 5 PM EST (UTC-5). It is slightly ambiguous whether the final observation is at exactly 5 PM EST or one second before.; model: Expected expiration (22:05:00Z) differs from close time (22:00:00Z) by 5 minutes; it is unclear whether settlement value is locked at close time or at expected expiration.
- ℹ️ **instrument_not_live**: btc_reference: market data is fixture, not live

## Ledger

`/private/tmp/claude-501/s/249034955185/scratchpad/pf/demo-home/positionforge/ledgers/pf-20261218T1458-9f37ec-378664.jsonl` · 7 events · head `c707410ce0476e16…` (replay with `positionforge ledger replay pf-20261218T1458-9f37ec-378664`)

## Run record

- Request `pos-41457f41dd0e47378664` · positionforge 0.1.0 · schema positionforge.v1
- As of 2026-12-18T14:58:31Z · started 2026-12-18T15:04:10.371461Z · 48 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=4)
- Code `3c2737e82ad2-dirty` · config `175e17ca3ba9e793` · input sha256 `9f37ec9b70210433…`
- Simulation seed `2671242395`
  - inference `positionforge.parse_constraints` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T14:58:34.768884Z
  - inference `positionforge.extract_terms` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T14:59:51.250760Z
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T15:02:51.059292Z
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T15:03:02.863944Z
