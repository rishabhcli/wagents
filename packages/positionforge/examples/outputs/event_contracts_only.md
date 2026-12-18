# PositionForge · Event contracts only: BTC strikes on Kalshi and Polymarket plus a 1024EX testnet event

> **PAPER EXECUTION — simulated fills against observed books; no order reached any venue; no funds moved.**
> PAPER: every order is simulated against the observed order book. No order reaches any venue; no funds move.

**Status:** `complete` · **Decision:** `positions` · **Capital:** $5,000.00 · **As of:** 2026-12-18T14:58:54Z · **Portfolio:** `pf-20261218T1458-0e6ba5-b19985`

## Summary

This paper-traded portfolio takes three standalone positions on Bitcoin-related prediction markets against a capital base of 5000.0 USD. It sells 93 contracts of kalshi_btc_44500_5pm at a notional of 38.77, sells 434 contracts of poly_btc_46k_sat at a notional of 365.14, and buys 1360 contracts of satoshi_moves_2026 at a notional of 17.68. The combined expected P&L is 44.88 with a worst-case loss of -421.59 and a probability of loss of 0.106. One instrument, poly_btc_44k_sat, was not traded because there was "no positive edge after costs on any allowed side (best yes: -166.4 bps of notional)".

No hedges were requested or placed for this portfolio. All three positions are classified as standalone positions, and the hedges list is empty.

The 95th-percentile drawdown is 421.59, approaching the drawdown limit of 500.0, leaving limited room for adverse moves before the portfolio breaches its risk ceiling.

The poly_btc_46k_sat leg alone carries a max loss bound of 365.14, representing the dominant share of portfolio risk and creating concentration in a single settlement outcome.

All three positions settle within a narrow window — the earliest at 2026-12-18T22:00:00+00:00 and the latest at 2027-01-01T23:59:59+00:00 — so adverse Bitcoin price action in the near term could trigger losses across all legs simultaneously.

If any contract's settlement terms hash differs from the ledger record, a rebalance is triggered, which could force repositioning under unfavorable conditions.

The portfolio would change if the entry fill for kalshi_btc_44500_5pm cannot be achieved at or better than 0.4, if poly_btc_46k_sat cannot fill at or better than 0.84, or if satoshi_moves_2026 cannot fill at or better than 0.013, since all entries are IOC with remainder cancelled. A rebalance is triggered if any contract's settlement terms hash differs from the ledger record. A deadline condition applies at time > 2026-12-18T21:00:00+00:00, and a time stop fires at time >= 2027-01-02T00:00:00+00:00, either of which would alter the plan.

_Narrative: fixture, numbers verified against computed facts._

## Risk and return (scenario-weighted, at the time stop)

| Metric | Value |
| --- | --- |
| Expected P&L | $44.88 |
| Median P&L | $12.41 |
| 5th / 95th percentile | -$421.59 / $105.41 |
| Worst scenario / best scenario | -$421.59 / $1,465.41 |
| CVaR (tail mean) | -$421.59 |
| Probability of loss | 10.6% |
| Max-loss bound (analytic) | $421.59 |
| P95 path drawdown vs limit | $421.59 vs $500.00 |
| Expected max drawdown | $112.98 |
| Certainty equivalent (CARA) | $25.44 |
| Gross exposure / capital used | $421.59 / $421.59 |
| Estimated costs (fees + spread/slippage + funding) | $8.32 |
| Risk scale applied | 1.000 |

Concentration by cluster: BTC 8.4%
Concentration by venue: kalshi 0.8%, polymarket 7.3%, 1024ex_testnet 0.4%

## Allocation

| Instrument | Venue | Side | Size | Entry est. | Notional/premium | Weight | E[P&L] | Worst | Max-loss bound | Kelly f* / cap (group) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| kalshi_btc_44500_5pm | kalshi | no | 93 | 0.400000 | $38.77 | 0.8% | $2.15 | -$38.77 | $38.77 | 0.040 / 0.010 |
| poly_btc_46k_sat | polymarket | no | 434 | 0.840000 | $365.14 | 7.3% | $21.12 | -$365.14 | $365.14 | 0.293 / 0.073 |
| satoshi_moves_2026 | 1024ex_testnet | yes | 1,360 | 0.013000 | $17.68 | 0.4% | $21.61 | -$17.68 | $17.68 | 0.016 / 0.004 |

- **kalshi_btc_44500_5pm** caps (units): position_size 2,999, kelly 119.3, liquidity 1.062e+04, concentration 7,198. Costs: fees $1.57, spread/slippage $0.47, funding $0.00. held to settlement; held to settlement inside the horizon
- **poly_btc_46k_sat** caps (units): position_size 1,480, kelly 434.1, liquidity 1,739, concentration 3,553. Costs: fees $0.58, spread/slippage $4.34, funding $0.00. held to settlement; held to settlement inside the horizon
- **satoshi_moves_2026** caps (units): position_size 9.568e+04, kelly 1,534, liquidity 1,494, concentration 2.296e+05. Costs: fees $0.00, spread/slippage $1.36, funding $0.00. held to settlement; event contract held to settlement inside the horizon

Not traded:
- **poly_btc_44k_sat**: no positive edge after costs on any allowed side (best yes: -166.4 bps of notional)

## Exact orders

| Client order id | Mode | Venue | Symbol | Action | Side | Type | Limit | Size | TIF | Sent | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-ba5-b19985-01-kalshi_btc_44500_5pm | PAPER | kalshi | KXBTCD-26DEC1817-T44499.99 | buy | no | limit | 0.410000 | 93 | IOC | simulated | filled |
| pf-ba5-b19985-02-poly_btc_46k_sat | PAPER | polymarket | bitcoin-above-46k-on-december-19-2026 | buy | no | limit | 0.850000 | 434 | IOC | simulated | filled |
| pf-ba5-b19985-03-satoshi_moves_2026 | PAPER | 1024ex_testnet | 990160426 | buy | yes | limit | 0.014000 | 1,360 | IOC | simulated | filled |

## Fill ledger

| Fill | Mode | Instrument | Side | Price | Size | Notional | Fee | Slippage vs mid | Book |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pf-ba5-b19985-01-kalshi_btc_44500_5pm-f1 | PAPER | kalshi_btc_44500_5pm | no | 0.400000 | 93 | $37.20 | $1.5700 | $0.4650 | FIXTURE 2026-12-18T14:59:41.982362Z |
| pf-ba5-b19985-02-poly_btc_46k_sat-f1 | PAPER | poly_btc_46k_sat | no | 0.840000 | 434 | $364.56 | $0.5833 | $4.3400 | FIXTURE 2026-12-18T14:58:55.140871Z |
| pf-ba5-b19985-03-satoshi_moves_2026-f1 | PAPER | satoshi_moves_2026 | yes | 0.013000 | 1,360 | $17.68 | $0.0000 | $1.3600 | FIXTURE 2026-12-18T14:58:55.475116Z |

## Settlement ledger

| Instrument | Status | Settles at | Contracts | Payout/contract | Index/source | Mode |
| --- | --- | --- | --- | --- | --- | --- |
| kalshi_btc_44500_5pm | pending | 2026-12-18T22:00:00Z | 93 | 1.00 | CF Benchmarks' Bitcoin Real-Time Index (BRTI) | PAPER |
| poly_btc_46k_sat | pending | 2026-12-19T17:00:00Z | 434 | 1.00 | BTC/USDT 1 minute candle Close price | PAPER |
| satoshi_moves_2026 | pending | 2027-01-01T23:59:59Z | 1,360 | 1.00 | Arkham's Intel Explorer - Satoshi Nakamoto entity page | PAPER |

## Results at decision time

Equity $4,991.68 · cash $4,578.41 · realised -$2.15 · unrealised -$6.17 · fees $2.15 · funding $0.00
_replayed from the event ledger at decision time: spread, slippage and entry fees are realised immediately_

| Position | Mode | Side | Size | Avg entry | Mark | Unrealised | Fees |
| --- | --- | --- | --- | --- | --- | --- | --- |
| kalshi_btc_44500_5pm | PAPER | no | 93 | 0.400000 | 0.395000 | -$0.47 | $1.5700 |
| poly_btc_46k_sat | PAPER | no | 434 | 0.840000 | 0.830000 | -$4.34 | $0.5833 |
| satoshi_moves_2026 | PAPER | yes | 1,360 | 0.013000 | 0.012000 | -$1.36 | $0.0000 |

## Entry, exit, rebalance and time-stop triggers

| Trigger | Kind | Instrument | Condition | Action |
| --- | --- | --- | --- | --- |
| entry-kalshi_btc_44500_5pm | entry | kalshi_btc_44500_5pm | fill no 93 at or better than 0.4 (IOC remainder cancelled) | enter position |
| settle-kalshi_btc_44500_5pm | settlement | kalshi_btc_44500_5pm | settlement observed at 2026-12-18T22:00:00+00:00 | record the venue result in the settlement ledger (positionforge ledger mark) |
| entry-poly_btc_46k_sat | entry | poly_btc_46k_sat | fill no 434 at or better than 0.84 (IOC remainder cancelled) | enter position |
| settle-poly_btc_46k_sat | settlement | poly_btc_46k_sat | settlement observed at 2026-12-19T17:00:00+00:00 | record the venue result in the settlement ledger (positionforge ledger mark) |
| entry-satoshi_moves_2026 | entry | satoshi_moves_2026 | fill yes 1360 at or better than 0.013 (IOC remainder cancelled) | enter position |
| settle-satoshi_moves_2026 | settlement | satoshi_moves_2026 | settlement observed at 2027-01-01T23:59:59+00:00 | record the venue result in the settlement ledger (positionforge ledger mark) |
| time-stop | time_stop | portfolio | time >= 2027-01-02T00:00:00+00:00 | close every open position that has not settled |
| terms-change | rebalance | portfolio | any contract's settlement terms hash differs from the ledger record | stop adding risk; re-run hedge validation |
| deadline | deadline | portfolio | time > 2026-12-18T21:00:00+00:00 | cancel unfilled orders; place no new ones |

## Views vs market

| Contract | Buyer P(YES) | View source / age | Model P(YES) | YES bid / ask | Edge YES / NO after costs |
| --- | --- | --- | --- | --- | --- |
| kalshi_btc_44500_5pm | 0.560 | buyer estimate: US-session ETF flows / 5.2 h | 0.560 | 0.600 / 0.610 | -0.0755 / 0.0232 |
| poly_btc_44k_sat | 0.710 | buyer estimate: US-session ETF flows / 5.2 h | 0.710 | 0.690 / 0.720 | -0.0120 / -0.0221 |
| poly_btc_46k_sat | 0.110 | buyer estimate: upside capped by weekend liquidity / 5.2 h | 0.110 | 0.160 / 0.180 | -0.0715 / 0.0456 |
| satoshi_moves_2026 | 0.030 | buyer's own estimate / 5.2 h | 0.029 | 0.011 / 0.013 | 0.0158 / -0.0187 |

## Scenario model

correlated log-normal paths + index-basis noise + independent event draws, reweighted by entropy pooling. 4,000 scenarios × 50 steps, seed `241935868`, effective sample size 3,631, entropy pooling converged.

| Underlying | Anchor | Vol (ann.) | Vol source | E[return] to time stop | Drift (ann.) |
| --- | --- | --- | --- | --- | --- |
| BTC | 44,818.615000 (binance, FIXTURE) | 60.2% | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) | -11.93% | -322.6% |

| View | Target | Achieved | Prior |
| --- | --- | --- | --- |
| P(kalshi_btc_44500_5pm YES) [BTC] | 0.5600 | 0.5600 | 0.5985 |
| P(poly_btc_44k_sat YES) [BTC] | 0.7100 | 0.7100 | 0.5895 |
| P(poly_btc_46k_sat YES) [BTC] | 0.1100 | 0.1100 | 0.1223 |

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
| kalshi_btc_44500_5pm | expected_at_horizon | $0.00 | $0.00 | -$1.57 | -$0.47 | $4.19 | $2.15 |
| poly_btc_46k_sat | expected_at_horizon | $0.00 | $0.00 | -$0.58 | -$4.34 | $26.04 | $21.12 |
| satoshi_moves_2026 | expected_at_horizon | $0.00 | $0.00 | $0.00 | -$1.36 | $22.97 | $21.61 |
| kalshi_btc_44500_5pm | realized_to_date | $0.00 | $0.00 | -$1.57 | -$0.47 | $0.00 | -$2.04 |
| poly_btc_46k_sat | realized_to_date | $0.00 | $0.00 | -$0.58 | -$4.34 | $0.00 | -$4.92 |
| satoshi_moves_2026 | realized_to_date | $0.00 | $0.00 | $0.00 | -$1.36 | $0.00 | -$1.36 |

## Instruments and provenance

| Id | Instrument | Kind | Status | Data | Reference | Provenance |
| --- | --- | --- | --- | --- | --- | --- |
| kalshi_btc_44500_5pm | Kalshi KXBTCD-26DEC1817-T44499.99: Bitcoin price on Dec 18, 2026? $44,500 or above | binary | active | FIXTURE | 0.605000 | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99 · source ts 2026-12-11T21:00:00.905272Z · retrieved 2026-12-18T14:59:41.910047Z · fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |
| poly_btc_44k_sat | Polymarket: Will the price of Bitcoin be above $44,000 on December 19? | binary | active | FIXTURE | 0.690000 | polymarket [FIXTURE] · https://gamma-api.polymarket.com/markets?slug=bitcoin-above-44k-on-december-19-2026 · retrieved 2026-12-18T14:58:54.699060Z · fixture polymarket/market_bitcoin-above-44k-on-december-19-2026.json |
| poly_btc_46k_sat | Polymarket: Will the price of Bitcoin be above $46,000 on December 19? | binary | active | FIXTURE | 0.160000 | polymarket [FIXTURE] · https://gamma-api.polymarket.com/markets?slug=bitcoin-above-46k-on-december-19-2026 · retrieved 2026-12-18T14:58:54.711757Z · fixture polymarket/market_bitcoin-above-46k-on-december-19-2026.json |
| satoshi_moves_2026 | 1024EX testnet event: Will Satoshi move any Bitcoin in 2026? | binary | active | FIXTURE | 0.012000 | 1024ex_testnet [FIXTURE] · https://api-testnet-stable.1024ex.com/api/v1/prediction/markets/990160426/orderbook?outcomeIndex=0 · retrieved 2026-12-18T14:58:55.475116Z · fixture 1024ex_testnet/prediction_990160426_orderbook_0.json |
| btc_reference | Binance BTCUSDT spot (reference only) | reference | reference | FIXTURE | 44,818.615000 | binance [FIXTURE] · https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol=BTCUSDT · retrieved 2026-12-18T15:02:19.542177Z · fixture binance/bookTicker_BTCUSDT.json |

- **kalshi_btc_44500_5pm terms** (structured+model; extraction fixture): BTC above 44,499.99 on CF Benchmarks' Bitcoin Real-Time Index (BRTI) at 2026-12-18T22:00:00Z (avg 60s).
  - verified `reference_index`: “CF Benchmarks' Bitcoin Real-Time Index (BRTI)”
  - verified `settlement_source`: “CF Benchmarks (https://www.cfbenchmarks.com/data/indices/BRTI?ref=blog.cfbenchmarks.com)”
  - verified `comparator`: “If the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST is above 44499.99 at 5 PM EST on Dec 18, 2026, then the market resolves to Yes.”
  - ambiguity: model: The subtitle says '$44,500 or above' but the rule text uses 'above 44499.99', which is equivalent but could cause confusion if the exact boundary value of 44500.00 were observed—technically 44500.00 > 44499.99 so it resolves Yes, matching the subtitle.
  - ambiguity: model: The rule text says 'before 5 PM EST' for the averaging window and 'at 5 PM EST' for the settlement moment, but the close time is given as 2026-12-18T22:00:00Z which corresponds to 5 PM EST (UTC-5). It is slightly ambiguous whether the final observation is at exactly 5 PM EST or one second before.
  - ambiguity: model: Expected expiration (22:05:00Z) differs from close time (22:00:00Z) by 5 minutes; it is unclear whether settlement value is locked at close time or at expected expiration.
- **poly_btc_44k_sat terms** (structured+model; extraction fixture): BTC above 44,000.00 on BTC/USDT 1 minute candle Close price at 2026-12-19T17:00:00Z.
  - verified `underlying`: “the price of Bitcoin”
  - verified `reference_index`: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon) on the date specified in the title has a final "Close" price”
  - verified `settlement_source`: “The resolution source for this market is Binance, specifically the BTC/USDT "Close" prices currently available at https://www.binance.com/en/trade/BTC_USDT”
  - ambiguity: model: The rule text specifies the closing price of the 1m candle at 12:00 ET noon, which on December 19 (EST, UTC-5) would be 2026-12-19T17:00:00Z. This matches the structured end date, but the year is not stated in the question title ('December 19') — the year 2026 is only inferred from the end date and symbol.
  - ambiguity: model: The comparator is 'higher than' (strictly above), but the question title says 'above' — these are consistent but 'above' could sometimes be interpreted as >=. The description clarifies 'higher than'.
  - ambiguity: model: No explicit mention of whether the market can close early before the settlement date.
- **poly_btc_46k_sat terms** (structured+model; extraction fixture): BTC above 46,000.00 on BTC/USDT 1 minute candle Close price at 2026-12-19T17:00:00Z.
  - verified `underlying`: “Will the price of Bitcoin be above $46,000 on December 19?”
  - verified `reference_index`: “the Binance 1 minute candle for BTC/USDT closing at 12:00 in the ET timezone (noon) on the date specified in the title has a final "Close" price”
  - verified `settlement_source`: “The resolution source for this market is Binance, specifically the BTC/USDT "Close" prices currently available at https://www.binance.com/en/trade/BTC_USDT”
  - ambiguity: model: The rule text specifies resolution at 12:00 ET noon on December 19, which in December (EST, UTC-5) would be 2026-12-19T17:00:00Z. The structured_fields settlement_time matches this, but the year is not explicitly stated in the question title ('December 19') — only the symbol and end_date suggest 2026.
  - ambiguity: model: The description says the 1m candle 'closing at 12:00' ET — it is ambiguous whether this means the candle that opens at 11:59 and closes at 12:00, or the candle that opens at 12:00 and closes at 12:01.
  - ambiguity: model: No explicit mention of whether the market can close early before the resolution date.
- **satoshi_moves_2026 terms** (structured+model; extraction fixture): BTC event — on Arkham's Intel Explorer - Satoshi Nakamoto entity page at 2027-01-01T23:59:59Z.
  - verified `underlying`: “Will Satoshi move any Bitcoin in 2026?”
  - verified `reference_index`: “The resolution source for this market is Arkham's Intel Explorer, specifically the entity page for Satoshi Nakamoto available at https://intel.arkm.com/explorer/entity/satoshi-nakamoto”
  - verified `settlement_source`: “The resolution source for this market is Arkham's Intel Explorer”
  - ambiguity: model: The observation window spans nearly a full year (Jan 9, 2026 1:00 PM ET to Dec 31, 2026 11:59 PM ET), but the formal settlement/resolution time is 2027-01-01T23:59:59Z — the market could resolve 'Yes' early if an outflow is detected at any point during the window
  - ambiguity: model: The rule text says 'any wallet labeled as belonging to Satoshi Nakamoto on Arkham's Intel Explorer' — the set of labeled wallets could change over time and is at Arkham's discretion
  - ambiguity: model: Fallback resolution ('consensus of credible sources') if Arkham becomes permanently unavailable is vague and undefined
- satoshi_moves_2026 issues: market creatorFeeBps=50 (not included in the fee model)
- btc_reference issues: reference only: Binance is never traded by PositionForge

## Sources

| Source | Resource | Status | Retrieved | Latency | Note |
| --- | --- | --- | --- | --- | --- |
| kalshi | market:KXBTCD-26DEC1817-T44499.99 | FIXTURE | 2026-12-18T14:59:41.910047Z | n/a | fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |
| polymarket | market:bitcoin-above-44k-on-december-19-2026 | FIXTURE | 2026-12-18T14:58:54.699060Z | n/a | fixture polymarket/market_bitcoin-above-44k-on-december-19-2026.json |
| kalshi | orderbook:KXBTCD-26DEC1817-T44499.99 | FIXTURE | 2026-12-18T14:59:41.982362Z | n/a | fixture kalshi/orderbook_KXBTCD-26DEC1817-T44499.99.json |
| polymarket | market:bitcoin-above-46k-on-december-19-2026 | FIXTURE | 2026-12-18T14:58:54.711757Z | n/a | fixture polymarket/market_bitcoin-above-46k-on-december-19-2026.json |
| polymarket | book:563560148952658309325922657671352202769142260973791674001257860872726904832 | FIXTURE | 2026-12-18T14:58:54.962853Z | n/a | fixture polymarket/book_563560148952658309325922657671352202769142260973791674001257860872726904832.json |
| 1024ex_testnet | prediction:990160426:detail | FIXTURE | 2026-12-18T14:58:54.956609Z | n/a | fixture 1024ex_testnet/prediction_990160426_detail.json |
| polymarket | book:563560148952658309325922657671352202769142260973791674001257860872726904833 | FIXTURE | 2026-12-18T14:58:55.147614Z | n/a | fixture polymarket/book_563560148952658309325922657671352202769142260973791674001257860872726904833.json |
| kalshi | series:KXBTCD | FIXTURE | 2026-12-18T14:59:42.068453Z | n/a | fixture kalshi/series_KXBTCD.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| 1024ex_testnet | prediction:990160426:orderbook:0 | FIXTURE | 2026-12-18T14:58:55.475116Z | n/a | fixture 1024ex_testnet/prediction_990160426_orderbook_0.json |
| polymarket | book:792317291715857945154508108866708154890870486342069224929778135575639883776 | FIXTURE | 2026-12-18T14:58:54.955660Z | n/a | fixture polymarket/book_792317291715857945154508108866708154890870486342069224929778135575639883776.json |
| 1024ex_testnet | prediction:990160426:orderbook:1 | FIXTURE | 2026-12-18T14:58:55.763938Z | n/a | fixture 1024ex_testnet/prediction_990160426_orderbook_1.json |
| polymarket | book:792317291715857945154508108866708154890870486342069224929778135575639883777 | FIXTURE | 2026-12-18T14:58:55.140871Z | n/a | fixture polymarket/book_792317291715857945154508108866708154890870486342069224929778135575639883777.json |
| binance | bookTicker:BTCUSDT | FIXTURE | 2026-12-18T15:02:19.542177Z | n/a | fixture binance/bookTicker_BTCUSDT.json |
| binance | klines:BTCUSDT:1h:168 | FIXTURE | 2026-12-18T15:02:19.673256Z | n/a | fixture binance/klines_BTCUSDT_1h_168.json |

## Assumptions

| Assumption | Value | Source | Detail |
| --- | --- | --- | --- |
| BTC scenario anchor | 44818.6 | observed | binance BTCUSDT best bid/ask mid |
| BTC volatility (annualised) | 0.6022 | observed | BTCUSDT 1h closes 2026-12-11T16:00:00+00:00 to 2026-12-18T15:59:59.999000+00:00 (168 candles) |
| correlation | single underlying | derived |  |
| satoshi_moves_2026 event probability | 0.0300 | request | buyer view (buyer's own estimate) |
| kalshi_btc_44500_5pm fee model | kalshi_quadratic | default_assumption | Kalshi published taker fee: ceil_to_cent(0.07 x contracts x P x (1 - P)); not exposed by the API |
| poly_btc_44k_sat fee model | polymarket_schedule | observed | Polymarket taker fee = C x rate x (p x (1 - p))^exponent from the market feeSchedule; makers pay 0 |
| poly_btc_46k_sat fee model | polymarket_schedule | observed | Polymarket taker fee = C x rate x (p x (1 - p))^exponent from the market feeSchedule; makers pay 0 |
| satoshi_moves_2026 fee model | bps_of_notional | default_assumption | 1024EX prediction fees are not exposed by the public API; 0 bps assumed (creator fee reported separately) |
| index basis at settlement | 6 bps std-dev | request | different settlement indices diverge by this much at the settlement instant |
| stops | evaluated on a 51-point grid | derived | intra-step gaps beyond a stop are captured as gap losses |
| exit costs | observed half-spread plus taker fee | observed |  |

## Notices

- ℹ️ **instrument_not_live**: kalshi_btc_44500_5pm: market data is fixture, not live
- ℹ️ **terms_ambiguities**: kalshi_btc_44500_5pm: model: The subtitle says '$44,500 or above' but the rule text uses 'above 44499.99', which is equivalent but could cause confusion if the exact boundary value of 44500.00 were observed—technically 44500.00 > 44499.99 so it resolves Yes, matching the subtitle.; model: The rule text says 'before 5 PM EST' for the averaging window and 'at 5 PM EST' for the settlement moment, but the close time is given as 2026-12-18T22:00:00Z which corresponds to 5 PM EST (UTC-5). It is slightly ambiguous whether the final observation is at exactly 5 PM EST or one second before.; model: Expected expiration (22:05:00Z) differs from close time (22:00:00Z) by 5 minutes; it is unclear whether settlement value is locked at close time or at expected expiration.
- ℹ️ **instrument_not_live**: poly_btc_44k_sat: market data is fixture, not live
- ℹ️ **terms_ambiguities**: poly_btc_44k_sat: model: The rule text specifies the closing price of the 1m candle at 12:00 ET noon, which on December 19 (EST, UTC-5) would be 2026-12-19T17:00:00Z. This matches the structured end date, but the year is not stated in the question title ('December 19') — the year 2026 is only inferred from the end date and symbol.; model: The comparator is 'higher than' (strictly above), but the question title says 'above' — these are consistent but 'above' could sometimes be interpreted as >=. The description clarifies 'higher than'.; model: No explicit mention of whether the market can close early before the settlement date.; model: USDT is a stablecoin pegged to USD but not identical to USD; the strike of $44,000 uses a dollar sign while the actual pair is BTC/USDT.
- ℹ️ **instrument_not_live**: poly_btc_46k_sat: market data is fixture, not live
- ℹ️ **terms_ambiguities**: poly_btc_46k_sat: model: The rule text specifies resolution at 12:00 ET noon on December 19, which in December (EST, UTC-5) would be 2026-12-19T17:00:00Z. The structured_fields settlement_time matches this, but the year is not explicitly stated in the question title ('December 19') — only the symbol and end_date suggest 2026.; model: The description says the 1m candle 'closing at 12:00' ET — it is ambiguous whether this means the candle that opens at 11:59 and closes at 12:00, or the candle that opens at 12:00 and closes at 12:01.; model: No explicit mention of whether the market can close early before the resolution date.; model: BTC/USDT is a USDT-denominated pair; the question says '$46,000' using a dollar sign, implicitly treating USDT as equivalent to USD, which may not always hold.
- ℹ️ **instrument_not_live**: satoshi_moves_2026: market data is fixture, not live
- ℹ️ **terms_ambiguities**: satoshi_moves_2026: model: The observation window spans nearly a full year (Jan 9, 2026 1:00 PM ET to Dec 31, 2026 11:59 PM ET), but the formal settlement/resolution time is 2027-01-01T23:59:59Z — the market could resolve 'Yes' early if an outflow is detected at any point during the window; model: The rule text says 'any wallet labeled as belonging to Satoshi Nakamoto on Arkham's Intel Explorer' — the set of labeled wallets could change over time and is at Arkham's discretion; model: Fallback resolution ('consensus of credible sources') if Arkham becomes permanently unavailable is vague and undefined; model: No explicit definition of what constitutes an 'Outflow' or 'Swaps' transaction (e.g., dust transactions, consolidation, or coinjoin artifacts)
- ℹ️ **instrument_not_live**: btc_reference: market data is fixture, not live

## Ledger

`/private/tmp/claude-501/s/249034955185/scratchpad/pf/demo-home/positionforge/ledgers/pf-20261218T1458-0e6ba5-b19985.jsonl` · 11 events · head `a97101b8a01ffeb5…` (replay with `positionforge ledger replay pf-20261218T1458-0e6ba5-b19985`)

## Run record

- Request `pos-6373485f91c840b19985` · positionforge 0.1.0 · schema positionforge.v1
- As of 2026-12-18T14:58:54Z · started 2026-12-18T15:04:10.462722Z · 45 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=5)
- Code `3c2737e82ad2-dirty` · config `175e17ca3ba9e793` · input sha256 `0e6ba5fc54a9b4bf…`
- Simulation seed `241935868`
  - inference `positionforge.extract_terms` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T14:59:51.250760Z
  - inference `positionforge.extract_terms` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T14:59:03.580147Z
  - inference `positionforge.extract_terms` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T14:59:03.243371Z
  - inference `positionforge.extract_terms` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T14:59:04.612456Z
  - inference `positionforge.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T15:03:13.173943Z
