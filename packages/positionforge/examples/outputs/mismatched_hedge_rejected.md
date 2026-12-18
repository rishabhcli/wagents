# PositionForge · BTC long into Saturday noon ET, 'hedged' with Friday's 5pm Kalshi contract

> **NO ORDERS — the decision is no position or a rejection; nothing was submitted or simulated.**
> NO ORDERS EXECUTED: the portfolio was rejected; any orders shown are plan-only.

**Status:** `rejected` · **Decision:** `rejected` · **Capital:** $10,000.00 · **As of:** 2026-12-18T14:59:41Z · **Portfolio:** `pf-20261218T1459-77ef2b-4191ed`

## Why this portfolio was rejected

- required hedge btc_perp <- kalshi_btc_44500_5pm is partial_window: hedge settles at 2026-12-18T22:00:00+00:00, 19.0 h before the primary exits at 2026-12-19T17:00:00+00:00: unhedged after settlement; settlement indices also differ (riverbit_oracle vs cf_brti)

## Summary

This portfolio is a rejection with no positions taken, running in plan_only execution mode against a capital base of 10000.0 USD. The candidate trade on kalshi_btc_44500_5pm was not traded because there was no positive edge after costs on any allowed side, with the best side (no) showing -514.2 bps of notional. Beyond the lack of edge, the required hedge relationship between btc_perp and kalshi_btc_44500_5pm was judged only partial_window, which itself triggered the rejection.

The proposed hedge pairing btc_perp as the primary with kalshi_btc_44500_5pm as the hedge was classified as partial_window rather than valid. The first stated reason is that the hedge settles at 2026-12-18T22:00:00+00:00, which is 19.0 hours before the primary exits at 2026-12-19T17:00:00+00:00, leaving the position unhedged after the hedge's settlement. The second stated reason is that the settlement indices also differ: the hedge references riverbit_oracle while the primary references cf_brti. Because this required hedge could only provide partial coverage, the entire trade was rejected — the portfolio engine will not enter the primary leg without adequate protection.

The 19.0-hour gap between the hedge settlement and the primary exit leaves the position completely unhedged overnight, exposing the portfolio to uncovered directional Bitcoin risk during that window.

The settlement index mismatch between riverbit_oracle and cf_brti introduces basis risk even during the period when both legs would be live, since the two oracles can diverge.

The candidate kalshi_btc_44500_5pm contract shows no positive edge on any allowed side, with the best available side carrying a cost of -514.2 bps of notional, meaning even absent the hedge issue the trade would destroy value after costs.

A deadline trigger is set at 2026-12-18T21:00:00+00:00; any resubmission or reassessment would need to occur before that cutoff or the opportunity window closes entirely.

The plan would change if the hedge settlement window were extended to cover or exceed the primary exit at 2026-12-19T17:00:00+00:00, eliminating the 19.0-hour unhedged gap. Alternatively, if the settlement indices were aligned (both using the same oracle) the basis-risk concern would be removed, though the partial_window issue would still need resolution. On the edge side, the trade would only become viable if costs fell or the model probability moved enough to turn the -514.2 bps of notional deficit positive. The deadline trigger at 2026-12-18T21:00:00+00:00 is also a hard constraint: any revised terms would need to arrive before that time.

_Narrative: fixture, numbers verified against computed facts._

Not traded:
- **kalshi_btc_44500_5pm**: no positive edge after costs on any allowed side (best no: -514.2 bps of notional)

## Hedge validation

### btc_perp ← kalshi_btc_44500_5pm (protective): **PARTIAL_WINDOW** — not accepted
- hedge settles at 2026-12-18T22:00:00+00:00, 19.0 h before the primary exits at 2026-12-19T17:00:00+00:00: unhedged after settlement
- settlement indices also differ (riverbit_oracle vs cf_brti)
- Ratio 1,591.893602 hedge units per primary unit (minimum-variance: -Cov(primary, hedge) / Var(hedge) under scenario weights)
- Per-unit 5th percentile P&L: unhedged -1,689.4359, hedged -2,030.9418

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
| deadline | deadline | portfolio | time > 2026-12-18T21:00:00+00:00 | cancel unfilled orders; place no new ones |

## Views vs market

| Contract | Buyer P(YES) | View source / age | Model P(YES) | YES bid / ask | Edge YES / NO after costs |
| --- | --- | --- | --- | --- | --- |
| kalshi_btc_44500_5pm | 0.600 | desk view: spot ETF inflow rebound into the US close / 5.2 h | 0.600 | 0.600 / 0.610 | n/a / -0.0217 |

## Scenario model

correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling. 4,000 scenarios × 28 steps, seed `2012162898`, effective sample size 3,563, entropy pooling converged.

| Underlying | Anchor | Vol (ann.) | Vol source | E[return] to time stop | Drift (ann.) |
| --- | --- | --- | --- | --- | --- |
| BTC | 44,818.615000 (binance, FIXTURE) | 60.2% | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) | 1.50% | 501.5% |

| View | Target | Achieved | Prior |
| --- | --- | --- | --- |
| P(kalshi_btc_44500_5pm YES) [BTC] | 0.6000 | 0.6000 | 0.7412 |
| E[return to time stop] [BTC] | 0.0150 | 0.0150 | 0.0153 |

Equations:
- `ln S(t+dt) = ln S(t) + (mu - sigma^2/2) dt + sigma sqrt(dt) Z,  Z ~ N(0, Corr)`
- `settlement value on index I at t: S(t) exp(e_I,t),  e ~ N(0, b^2), e = 0 for the Binance reference`
- `q = argmin KL(q || p) s.t. E_q[g_j] = v_j  (entropy pooling)`
- `CE = -(C / gamma) ln E_q[exp(-gamma X / C)]`
- `binary Kelly f* = (p - c) / (1 - c);  linear Kelly f* = E[r] / Var[r];  cap = kelly_fraction x f*`
- `CVaR_c = E_q[X | X in worst (1 - c) tail]`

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
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | klines:BTCUSDT:1h:168 | FIXTURE | 2026-12-18T15:02:19.673256Z | n/a | fixture binance/klines_BTCUSDT_1h_168.json |
| kalshi | market:KXBTCD-26DEC1817-T44499.99 | FIXTURE | 2026-12-18T14:59:41.910047Z | n/a | fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |
| kalshi | orderbook:KXBTCD-26DEC1817-T44499.99 | FIXTURE | 2026-12-18T14:59:41.982362Z | n/a | fixture kalshi/orderbook_KXBTCD-26DEC1817-T44499.99.json |
| kalshi | series:KXBTCD | FIXTURE | 2026-12-18T14:59:42.068453Z | n/a | fixture kalshi/series_KXBTCD.json |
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
| kalshi_btc_44500_5pm fee model | kalshi_quadratic | default_assumption | Kalshi published taker fee: ceil_to_cent(0.07 x contracts x P x (1 - P)); not exposed by the API |
| index basis at settlement | 6 bps std-dev | request | different settlement indices diverge by this much at the settlement instant |
| stops | evaluated on a 29-point grid | derived | intra-step gaps beyond a stop are captured as gap losses |
| exit costs | observed half-spread plus taker fee | observed |  |

## Notices

- ℹ️ **instrument_not_live**: btc_perp: market data is fixture, not live
- ℹ️ **instrument_not_live**: kalshi_btc_44500_5pm: market data is fixture, not live
- ℹ️ **terms_ambiguities**: kalshi_btc_44500_5pm: model: The subtitle says '$44,500 or above' but the rule text uses 'above 44499.99', which is equivalent but could cause confusion if the exact boundary value of 44500.00 were observed—technically 44500.00 > 44499.99 so it resolves Yes, matching the subtitle.; model: The rule text says 'before 5 PM EST' for the averaging window and 'at 5 PM EST' for the settlement moment, but the close time is given as 2026-12-18T22:00:00Z which corresponds to 5 PM EST (UTC-5). It is slightly ambiguous whether the final observation is at exactly 5 PM EST or one second before.; model: Expected expiration (22:05:00Z) differs from close time (22:00:00Z) by 5 minutes; it is unclear whether settlement value is locked at close time or at expected expiration.
- ℹ️ **instrument_not_live**: btc_reference: market data is fixture, not live

## Run record

- Request `pos-e293b05a2f54494191ed` · positionforge 0.1.0 · schema positionforge.v1
- As of 2026-12-18T14:59:41Z · started 2026-12-18T15:14:44.543164Z · 10 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=2)
- Code `e762005658d9-dirty` · config `175e17ca3ba9e793` · input sha256 `77ef2b5268223a16…`
- Simulation seed `2012162898`
  - inference `positionforge.extract_terms` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T14:59:51.250760Z
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T15:03:42.813373Z
