# ThesisLab research dossier

**Status:** `PARTIAL` · **Question:** Will bitcoin be above $44,500 at 5:00 PM EST on December 18, 2026, as Kalshi market KXBTCD-26DEC1817-T44499.99 resolves, and is the market price justified?
**Hypothesis:** Short-horizon BTC volatility makes the market's implied probability for a near-the-money strike roughly fair after fees.

## Forecast
**P(target resolves YES): 49.3% – 58.0% (median 53.9%, 90% interval)** — interval width 8.7%, within the acceptable width.
Model-averaging alternative (linear pool): 49.3% – 57.8% (median 53.8%, 90% interval).
Method: Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; 20000 seeded Monte Carlo draws (seed 2507358381).

## Paper decision
**No position.** edge_after_costs: best conservative edge -0.0571 vs required 0.03; demonstrated_skill: no non-market estimator beats the base rate out of sample; ThesisLab does not trade against a market on unproven models: market_model BSS -0.081

| Check | Passed | Detail |
| --- | --- | --- |
| interval_width | yes | width 0.087 vs acceptable 0.300 |
| decision_deadline | yes | as_of 2026-12-18T10:46:42+00:00 vs deadline 2026-12-18T21:30:00+00:00 |
| same_event | yes | strike, comparator, close time and rules text match the target |
| market_open | yes | closes 2026-12-18T22:00:00+00:00 |
| edge_after_costs | **no** | best conservative edge -0.0571 vs required 0.03 |
| demonstrated_skill | **no** | no non-market estimator beats the base rate out of sample; ThesisLab does not trade against a market on unproven models: market_model BSS -0.081 |

## Analyst summary (model-written, every number checked against computed facts)
The question is whether Bitcoin will exceed $44,500 at 5:00 PM EST on December 18, 2026. Our model estimates the probability in the range of 49.3% to 58.0% (median 53.9%), closely aligned with the Kalshi market mid of 55.5%. With spot at 44,414.95 versus a strike of 44,499.99, annualized volatility of 0.683, and a 12-hour horizon, there is no actionable edge: the best conservative edge is −5.7% versus the required 3%. Walk-forward testing shows the market model underperforms the base rate (Brier skill −0.081). The recommendation is no position.

The root node encompasses all simulated states, producing a probability range of 49.3% to 58.0% (median 53.9%) at the 90% confidence level, with a width of 0.0866—well within the acceptable width of 0.3. This aggregates the prediction market (weight 0.495, mid 0.555), market model (weight 0.317, point probability 0.44), and historical analogues (weight 0.189, median 0.674).

The 'low market model' branch (one-third weight) reflects bearish drift scenarios. Here the probability range is 47.8% to 55.1% (median 51.7%). Even in this branch, the probability remains above 50%, consistent with spot (44,414.95) being only slightly below the strike (44,499.99).

The 'base market model' branch (one-third weight) represents the central drift estimate, yielding a probability range of 50.9% to 56.8% (median 53.9%). This aligns closely with the prediction market mid of 55.5%.

The 'high market model' branch (one-third weight) captures bullish drift scenarios, with a probability range of 53.0% to 59.1% (median 55.9%). Even at the top of this range, the edge over market pricing remains insufficient to justify a position after costs.

The strongest opposing signal comes from the historical analogues family (E_id implicit in family data): 673 of 998 historical windows met the threshold condition, implying a base rate of roughly 67.4%—substantially higher than both the market mid (55.5%) and the model median (53.9%). This suggests the market may be underpricing the YES outcome. However, no non-market estimator has demonstrated out-of-sample skill: the market model's Brier skill score is −0.081 over 150 walk-forward cases (evidence from walk_forward data), meaning it performs worse than a naive expanding-window base rate (Brier 0.2622 vs baseline 0.2425). The academic literature (E1–E10) uniformly characterizes Bitcoin volatility as extreme (E8) and notes that short-term forecasting gains from sophisticated models are limited (E10), supporting a neutral stance rather than a directional bet. Funding rates are near zero (z-scores of 0.40 and 0.12), offering no directional signal (funding_liquidity log-LR of −0.013).

Two specific invalidation conditions would change the view: (I1) If BTCUSDT spot price rises above 44,739.15, the market model alone would match the prediction market mid probability of 55.5%, potentially opening an edge on the NO side. (I2) If the Kalshi YES bid rises above 0.5798 (the model's upper bound minus costs), or the YES ask falls below the model's lower bound, the model–market gap would flip sign. Additionally, if a non-market estimator demonstrated positive out-of-sample skill (Brier skill > 0), that would provide grounds to trust divergent signals such as the historical analogue base rate of 67.4%. Currently, with the best conservative edge at −5.7% versus the required 3% threshold, no position is warranted.

## Target definition
| Field | Value |
| --- | --- |
| Resolution definition | The simple average of the 60 seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5:00 PM EST on December 18, 2026 is above 44,499.99 USD (Kalshi KXBTCD-26DEC1817-T44499.99). |
| Observable | binance `BTCUSDT` (level, hourly) |
| Comparator / threshold | > 44,499.990000 USD |
| Effective threshold (after reported rounding) | 44,499.990000 |
| Resolution time / source | 2026-12-18T22:00:00Z · CF Benchmarks BRTI 60-second average (Kalshi KXBTCD); Binance BTCUSDT used as the observable proxy |
| Horizon | 11.2 h |
| Fields proposed by the model (code-verified) | none |

Ambiguities flagged: The observable proxy is Binance BTCUSDT, but the resolution source is CF Benchmarks BRTI — these can diverge due to exchange-specific liquidity, latency, and index methodology differences.; The threshold text says 'above 44499.99' which is effectively > $44,499.99; the question restates this as 'above $44,500' — a rounding difference of $0.01 that could matter at the boundary.; CF Benchmarks BRTI methodology (which constituent exchanges, weighting) may differ from a single-exchange spot price.; 'Simple average of the sixty seconds of CF Benchmarks' BRTI before 5 PM EST' — it is unclear whether the 60 observations are sampled at exactly one-second intervals or whether the index itself has sub-second updates that are aggregated.

Competing hypotheses: A scheduled macro release moves BTC beyond diffusion-implied ranges before 5 PM EST; (model-suggested) Short-horizon BTC volatility makes the market's implied probability for a near-the-money strike roughly fair after fees (the stated hypothesis).; (model-suggested) A scheduled macro release (e.g., FOMC decision, CPI) moves BTC beyond diffusion-implied ranges before 5 PM EST, making the binary mispriced.; (model-suggested) BTC is already far above or far below $44,500 by December 2026, rendering the strike deep in- or out-of-the-money and the contract near 0 or 1 regardless of intraday vol.; (model-suggested) Structural demand shifts (ETF flows, halving cycle effects) place BTC on a strong trend that dominates any short-horizon volatility considerations.

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | used | 0.317 | 34.1% – 54.3% (median 44.0%, 90% interval) | spot 44414.9 vs strike 44500 over 12.0 h with annualised vol 0.683 | lognormal (GBM) with EWMA(0.94) volatility and 25%-shrunk momentum drift; parameter uncertainty sampled |
| macro_model | estimator | not_applicable | 0.000 | — | target is not a transformed macro print | — |
| prediction_market | estimator | used | 0.494 | 51.4% – 59.5% (median 55.5%, 90% interval) | mid of bid 0.550 / ask 0.560 [kalshi KXBTCD-26DEC1817-T44499.99; same event: True — strike, comparator, close time and rules text match the target] | market-implied probability (mid); spread mapped to logit uncertainty; treated as one prior, not truth |
| historical_analogues | estimator | used | 0.189 | 64.9% – 69.8% (median 67.4%, 90% interval) | 673 of 998 historical windows met the condition (effective n 998.0) | Beta-Jeffreys posterior on the frequency of the same relative move over the same horizon (overlapping windows, effective n = n/steps) |
| funding_liquidity | adjustment | used | — | log LR -0.013 (range -0.030…-0.003) | current funding 0.000032 is z = 0.40 vs 100 historical prints; current funding 0.000013 is z = 0.12 vs 500 historical prints | log LR = ∓0.05 × clip(z_funding, ±3); positive funding (crowded longs) weighs on upside targets |
| physical_constraints | adjustment | not_applicable | — | — | physical family not allowed | — |
| literature | adjustment | unavailable | — | — | 10 evidence item(s) extracted but none graded above D with a direction | — |
| company_industry | adjustment | not_applicable | — | — | company family not allowed | — |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

### Data inputs and provenance
| Family | Input | Value | Unit | Provenance |
| --- | --- | --- | --- | --- |
| market_model | spot | 44,414.950000 | USDT | binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000 · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:46:46.731131Z · fixture binance/klines_BTCUSDT_1h_1000.json |
| prediction_market | kalshi KXBTCD-26DEC1817-T44499.99 mid | 0.555000 | probability | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99 · KXBTCD-26DEC1817-T44499.99 · source ts 2026-12-11T21:00:00.905272Z · retrieved 2026-12-18T10:46:46.151172Z · fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |
| historical_analogues | history_points | 999.000000 | observations | binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=1000 · source ts 2026-12-17T23:59:59.999000Z · retrieved 2026-12-18T10:46:46.720563Z · fixture binance/klines_BTCUSDT_1d_1000.json |
| funding_liquidity | okx BTC-USDT-SWAP funding rate | 0.000032 | rate per 8.0 h | okx [FIXTURE] · https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP · source ts 2026-12-18T08:00:00Z · retrieved 2026-12-18T10:46:46.248625Z · fixture okx/funding_BTC-USDT-SWAP.json |
| funding_liquidity | riverbit BTC funding rate | 0.000013 | rate per 1.0 h | riverbit [FIXTURE] · https://pre-api.riverbit.io/info (POST metaAndAssetCtxs, fundingHistory) · source ts 2026-12-11T10:00:00.036000Z · retrieved 2026-12-18T10:46:47.100314Z · fixture riverbit/funding_BTC_from=1794960000000.json |

## Walk-forward evaluation
| Family | Cases | Window | Brier | Log loss | Baseline | Baseline Brier | Brier skill | Positives |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| market_model | 150 | 2026-12-11 → 2026-12-17 (hourly, horizon 12 step(s)) | 0.2622 | 0.7176 | expanding-window base rate | 0.2425 | -0.081 | 58 |

## Evidence table
| Id | Family | Grade | Direction | Type | Claim (model extraction) | Verified passage | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | literature | C | neutral | descriptive / none | Cryptocurrency markets are characterized by extreme volatility, making probabilistic forecasting approaches superior to deterministic point forecasts for capturing the full spectrum of potential volatility outcomes. | “Cryptocurrency markets are characterized by extreme volatility, making accurate forecasts essential for effective risk management and informed trading strategies. Traditional deterministic (point) forecasting methods are inadequate for capturing the full spectrum of potential volatility outcomes, underscoring the importance of probabilistic approaches.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E2 | literature | C | neutral | predictive_correlation / machine_learning | The Quantile Estimation through Residual Simulation (QRS) method applied to linear base models on log-transformed realized volatility data consistently outperforms more sophisticated alternatives for Bitcoin volatility forecasting. | “Our empirical results for Bitcoin demonstrate that the Quantile Estimation through Residual Simulation (QRS) method, particularly when applied to linear base models operating on log-transformed realized volatility data, consistently outperforms more sophisticated alternatives.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E3 | literature | C | neutral | descriptive / machine_learning | Probabilistic stacking framework is robust for providing comprehensive insights into uncertainty and risk in cryptocurrency volatility forecasting. | “Additionally, we highlight the robustness of the probabilistic stacking framework, providing comprehensive insights into uncertainty and risk inherent in cryptocurrency volatility forecasting.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E4 | literature | C | neutral | descriptive / machine_learning | The paper studies short-term prediction of Bitcoin/USD exchange price fluctuations using realized volatility data and order information from 2016-2017, evaluating statistical and machine learning approaches. | “In this paper, we study the ability to make the short-term prediction of the exchange price fluctuations towards the United States dollar for the Bitcoin market. We use the data of realized volatility collected from one of the largest Bitcoin digital trading offices in 2016 and 2017 as well as order information. Experiments are performed to evaluate a variety of statistical and machine learning approaches.” | Bitcoin Volatility Forecasting with a Glimpse into Buy and Sell Orders (2018) https://arxiv.org/abs/1802.04065v3 [abstract] |
| E5 | literature | C | neutral | descriptive / machine_learning | LGBM models using 69 predictors (market, behavioral, macroeconomic) can effectively capture nonlinear and high-variance characteristics of cryptocurrency markets for volatility forecasting. | “The results demonstrate that LGBM models effectively capture the nonlinear and high-variance characteristics of cryptocurrency markets while providing interpretable insights into the underlying volatility dynamics.” | Multivariate Forecasting of Bitcoin Volatility with Gradient Boosting: Deterministic, Probabilistic, and Feature Importance Perspectives (2025) https://arxiv.org/abs/2511.20105v1 [abstract] |
| E6 | literature | C | neutral | predictive_correlation / machine_learning | Trading volume, lagged volatility measures, investor attention, and market capitalization are the main drivers of Bitcoin realized volatility. | “To identify the main drivers of volatility, we employ gain-based and permutation feature importance techniques, consistently highlighting the significance of trading volume, lagged volatility measures, investor attention, and market capitalization.” | Multivariate Forecasting of Bitcoin Volatility with Gradient Boosting: Deterministic, Probabilistic, and Feature Importance Perspectives (2025) https://arxiv.org/abs/2511.20105v1 [abstract] |
| E7 | literature | C | neutral | descriptive / machine_learning | Two quantile-based approaches — direct quantile regression using the pinball loss function and a residual simulation method — are used for probabilistic forecasting of Bitcoin realized volatility. | “For probabilistic forecasting, we explore two quantile-based approaches: direct quantile regression using the pinball loss function, and a residual simulation method that transforms point forecasts into predictive distributions.” | Multivariate Forecasting of Bitcoin Volatility with Gradient Boosting: Deterministic, Probabilistic, and Feature Importance Perspectives (2025) https://arxiv.org/abs/2511.20105v1 [abstract] |
| E8 | literature | C | neutral | descriptive / descriptive_statistics | The Bitcoin market exhibits extremely high risk characterized by significant volatility, entangled jumps, and extensive consecutive jumps reflecting major worldwide incidents. | “The Bitcoin market is extremely risky in the sense of volatility, entangled jumps, and extensive consecutive jumps, which reflect the major incidents worldwide.” | Risk of Bitcoin Market: Volatility, Jumps, and Forecasts (2019) https://arxiv.org/abs/1912.05228v3 [abstract] |
| E9 | literature | C | neutral | predictive_correlation / time_series_econometric | Lagged realized variance increases future realized variance, while jumps (especially positive ones) significantly reduce future realized variance. | “Empirical study shows that the lagged realized variance increases the future realized variance, while the jumps, especially positive ones, significantly reduce future realized variance.” | Risk of Bitcoin Market: Volatility, Jumps, and Forecasts (2019) https://arxiv.org/abs/1912.05228v3 [abstract] |
| E10 | literature | B | neutral | predictive_correlation / time_series_econometric | For long-term realized variance forecasting, explicitly modelling jumps and signed estimators improves forecasting accuracy and utility gain, but this is unnecessary for short-term forecasts. | “The out-of-sample forecasting model reveals that, in terms of forecasting accuracy and utility gain, investors interested in the long-term realized variance benefit from explicitly modelling the jumps and signed estimators, which is unnecessary for the short-term realized variance forecast.” | Risk of Bitcoin Market: Volatility, Jumps, and Forecasts (2019) https://arxiv.org/abs/1912.05228v3 [abstract] |

Interpretation (model, kept separate from the evidence):
- E1: The characterization of extreme volatility in crypto markets is relevant to modeling the distribution of Bitcoin price, which affects the probability of crossing any given threshold. However, it does not indicate a directional effect on whether BTC will be above or below $44,500.
- E2: This finding is relevant to modeling the volatility distribution of Bitcoin, which informs uncertainty around future price levels and thus the probability of crossing any threshold. It does not directly predict price direction.
- E3: The robustness of ensemble probabilistic methods for volatility forecasting is relevant to modeling BTC price uncertainty, but provides no directional information about price levels relative to the $44,500 threshold.
- E4: The paper is about Bitcoin volatility forecasting methodology, which is relevant to modeling the distribution of BTC prices. However, the abstract alone provides no directional evidence about whether BTC will be above ~$44,500 in December 2026. The methods studied could inform how to model short-term BTC price uncertainty but the historical sample is distant from the target date.
- E5: The study addresses Bitcoin realized volatility modeling, which is relevant to understanding the distribution (volatility, tails) of Bitcoin price. However, it forecasts volatility rather than price levels, so it does not directly inform whether BTC will be above $44,499.99. It could inform the uncertainty around price forecasts.
- E6: Identifying volatility drivers is relevant for modeling the distribution of Bitcoin returns but does not directly indicate the direction of price movement toward or away from the $44,499.99 threshold.
- E7: These probabilistic methods for volatility forecasting are relevant methodologically for modeling the uncertainty/distribution of BTC prices, but they do not directly inform the probability of BTC exceeding $44,499.99.
- E8: Characterizes Bitcoin's risk dynamics (high volatility, jump behavior) which informs how to model the distribution and tail risks of Bitcoin price, relevant to assessing the probability of crossing any price threshold.
- E9: Describes the autoregressive structure of Bitcoin realized variance and the dampening effect of jumps on future variance. This informs volatility modeling but does not directly indicate a directional price movement toward or away from the $44,500 threshold.
- E10: Provides guidance on volatility forecasting methodology for Bitcoin. Modeling jumps improves long-horizon variance forecasts, which is relevant for assessing the uncertainty (width of confidence intervals) around Bitcoin's price level at a future date like December 2026, but does not indicate the direction of price movement.

**Strongest opposing evidence:** funding_liquidity, market_model

## Scenario tree
- **S1 all simulated states** — branch probability 100.0%; P(event) 49.3% – 58.0% (median 53.9%, 90% interval); condition: unconditional posterior
  - **S1.1 low market model** — branch probability 33.3%; P(event) 47.8% – 55.1% (median 51.7%, 90% interval); condition: market_model draw in its lowest tercile
  - **S1.2 base market model** — branch probability 33.3%; P(event) 50.9% – 56.8% (median 53.9%, 90% interval); condition: market_model draw in its middle tercile
  - **S1.3 high market model** — branch probability 33.3%; P(event) 53.0% – 59.1% (median 55.9%, 90% interval); condition: market_model draw in its highest tercile

## Ablation (remove one family at a time)
| Removed | Median | Interval | Width | Δ width | Decision | Changed |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | 58.5% | 55.1%–61.7% | 6.5% | -2.1% | no_position | no |
| historical_analogues | 50.6% | 45.6%–55.5% | 10.0% | +1.3% | no_position | no |
| prediction_market | 52.8% | 45.4%–59.5% | 14.1% | +5.5% | no_position | no |
| funding_liquidity | 54.3% | 49.9%–58.4% | 8.5% | -0.2% | no_position | no |

## Sensitivity
| Parameter | Change | Median | Interval |
| --- | --- | --- | --- |
| weight[market_model] | ×0.5 | 55.8% | 51.9%–59.2% |
| weight[market_model] | ×2 | 51.4% | 45.6%–56.8% |
| weight[historical_analogues] | ×0.5 | 52.5% | 47.6%–56.9% |
| weight[historical_analogues] | ×2 | 56.1% | 51.9%–59.8% |
| weight[prediction_market] | ×0.5 | 53.5% | 48.0%–58.3% |
| weight[prediction_market] | ×2 | 54.3% | 50.3%–58.0% |
| log_lr[funding_liquidity] | ×0 | 54.3% | 49.9%–58.4% |
| log_lr[funding_liquidity] | ×2 | 53.4% | 48.9%–57.6% |
| market_model volatility | ×0.75 | 53.4% | 48.8%–57.5% |
| market_model volatility | ×1.25 | 54.2% | 49.8%–58.2% |

## Market vs model
| Field | Value |
| --- | --- |
| Market | kalshi `KXBTCD-26DEC1817-T44499.99` — Bitcoin price on Dec 18, 2026? |
| Same event as the target | yes — strike, comparator, close time and rules text match the target |
| YES bid / ask / mid / last | 0.5500 / 0.5600 / 0.5550 / 0.5000 |
| Depth at best ask | 252.00 |
| Model lower / median / upper | 0.4931 / 0.5393 / 0.5798 |
| Fees per contract (YES / NO) | 0.0172 / 0.0173 |
| Slippage | 0.0100 |
| All-in cost YES / NO | 0.5872 / 0.4773 |
| Conservative edge YES / NO | -0.0941 / -0.0571 |
| Quote provenance | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99 · KXBTCD-26DEC1817-T44499.99 · source ts 2026-12-11T21:00:00.905272Z · retrieved 2026-12-18T10:46:46.151172Z · fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |

Settlement terms: _If the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST is above 44499.99 at 5 PM EST on Dec 18, 2026, then the market resolves to Yes. Not all cryptocurrency price data is the same. While checking a source like Google or Coinbase may help guide your decision, the price used to determine this market is based on CF Benchmarks' corresponding Real Time Index (RTI). At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices._

## Equations
| Id | Kind | Expression | Meaning | Citation | Passage verified |
| --- | --- | --- | --- | --- | --- |
| M1 | model | `logit P = Σᵢ wᵢ·logit pᵢ + Σⱼ ℓⱼ` | posterior log-odds: weighted log pool of estimator families plus log likelihood ratios of adjustment families | — | — |
| M2 | model | `wᵢ ∝ w₀ᵢ·clip(1 + BSSᵢ, 0.25, 2), w ~ Dirichlet(60·w)` | weights from declared base weights and walk-forward Brier skill, with weight uncertainty | — | — |
| M3 | model | `P(S_T > K) = Φ((ln(S₀/K) + (μ − σ²/2)τ) / (σ√τ))` | lognormal price model; σ from EWMA(0.94), μ = 0.25 × trailing 30-period drift | — | — |
| M4 | model | `p ~ Beta(k_eff + ½, n_eff − k_eff + ½), n_eff = n / h` | base rate of the same relative move over the same horizon | — | — |
| M5 | model | `f* = (p − c)/(1 − c), f = min(k·f*, f_max)` | fractional Kelly at the conservative probability bound | — | — |
| M6 | model | `CE = u⁻¹(p·u(W + n(1−c)) + (1−p)·u(W − n·c)) − W, u CRRA(γ)` | expected-utility check | — | — |

## Assumptions
- **A1** (model): Signal families are conditionally independent given the target after declared weighting; correlated literature is discounted geometrically.
- **A2** (model): Prediction markets are one prior among several, never ground truth; a market that settles on a different definition gets half weight and wider uncertainty and is never traded.
- **A3** (model): The probability range is the central credible interval of the Monte Carlo posterior, not a frequentist confidence interval.
- **A4** (model): Prices follow a lognormal diffusion over the horizon; jumps and volatility regime shifts are represented only through parameter uncertainty.
- **A5** (data): Binance BTCUSDT is used as a proxy for the resolution index; basis between the two is not modelled.
- **A6** (extracted, arxiv:2508.15922v1): Log-transformation of realized volatility improves quantile estimation
- **A7** (extracted, arxiv:2508.15922v1): Linear base models are sufficient for capturing volatility dynamics
- **A8** (extracted, arxiv:1802.04065v3): Short-term price fluctuation patterns from 2016-2017 data may generalize to future periods
- **A9** (extracted, arxiv:2511.20105v1): 69 predictors encompassing market, behavioral, and macroeconomic indicators are sufficient to capture volatility dynamics
- **A10** (extracted, arxiv:2511.20105v1): LGBM architecture is suitable for the nonlinear relationships in crypto markets
- **A11** (extracted, arxiv:2511.20105v1): Feature importance from LGBM (gain-based and permutation) accurately reflects causal or predictive relevance of features
- **A12** (extracted, arxiv:2511.20105v1): Quantile regression and residual simulation adequately capture the distribution of realized volatility
- **A13** (extracted, arxiv:1912.05228v3): Realized variance framework applies to Bitcoin high-frequency data
- **A14** (extracted, arxiv:1912.05228v3): Out-of-sample evaluation metric is based on forecasting accuracy and utility gain

## Limitations
- 5 document(s) had metadata only (no abstract or text) and were not used as evidence: Modeling and Forecasting Realized Volatility; Edgeworth Expansions for Realized Volatility and Related Estimators; Unruly by Design: Fee Volatility and Strategic Attacks in Bitcoin Mining
- funding venues skipped: 1024ex BTC-USDC: funding history too short

## Invalidation conditions
| Id | Condition | Metric | Rule | Current |
| --- | --- | --- | --- | --- |
| I1 | Spot crosses the level at which the market model alone matches the market mid probability (0.555). | BTCUSDT price | > 44,739.1472 | 44,414.9500 |
| I2 | Market YES ask falls below the model's lower bound minus costs, or YES bid rises above the upper bound: the model–market gap that motivates the view has changed sign. | kalshi KXBTCD-26DEC1817-T44499.99 yes_bid | > 0.5798 | 0.5500 |

## Monitoring triggers
| Id | Trigger | Source | Condition | Action |
| --- | --- | --- | --- | --- |
| T1 | Re-run when the decision market quote moves materially. | kalshi KXBTCD-26DEC1817-T44499.99 | \|Δ mid\| ≥ 0.05 since this dossier | re-run ThesisLab; re-check edge after costs |
| T2 | Decision deadline approaching. | clock | ≤ 24 h | final re-run before the deadline |

## Forecast record (score later with `thesislab score`)
| Field | Value |
| --- | --- |
| Forecast id | `tl-18ea32cf72a98cfe00d8` |
| Issued / resolves | 2026-12-18T10:46:42Z → 2026-12-18T22:00:00Z |
| Range / scoring probability | 49.3%–58.0% / 0.5393 |
| Market probability at issue | 0.5550 |
| Model version / evidence hash | thesislab-model-2026.12.18 / `dd8b9e1689bffebe…` |

## Sources
| Source | Resource | Status | Retrieved | Detail |
| --- | --- | --- | --- | --- |
| 1024ex | perp-funding:BTC-USDC | FIXTURE | 2026-12-18T10:46:46.338038Z | https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker |
| arxiv | search:(all:bitcoin AND all:realized AND all:volatility AND all:forecasting) OR (all:prediction AND all:market AND all:calibration):max=6 | FIXTURE | 2026-12-18T10:46:47.205735Z | https://export.arxiv.org/api/query?search_query=%28all:bitcoin+AND+all:realized+AND+all:volatility+AND+all:forecasting%29+OR+%28all:prediction+AND+all:market+AND+all:calibration%29&start=0&max_results=6&sortBy=relevance |
| binance | klines:BTCUSDT:1d:1000 | FIXTURE | 2026-12-18T10:46:46.720563Z | https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=1000 |
| binance | klines:BTCUSDT:1h:1000 | FIXTURE | 2026-12-18T10:46:46.731131Z | https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000 |
| kalshi | market:KXBTCD-26DEC1817-T44499.99 | FIXTURE | 2026-12-18T10:46:46.151172Z | https://api.elections.kalshi.com/trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99 |
| nber | search:bitcoin realized volatility forecasting prediction market calibration:rows=5 | FIXTURE | 2026-12-18T10:46:48.146296Z | https://api.crossref.org/works?filter=prefix:10.3386&query=bitcoin+realized+volatility+forecasting+prediction+market+calibration&rows=5&select=DOI,title,abstract,published,issued,author,URL |
| okx | funding:BTC-USDT-SWAP | FIXTURE | 2026-12-18T10:46:46.248625Z | https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP |
| riverbit | funding:BTC:from=1794960000000 | FIXTURE | 2026-12-18T10:46:47.100314Z | https://pre-api.riverbit.io/info (POST metaAndAssetCtxs, fundingHistory) |
| semantic_scholar | search:bitcoin realized volatility forecasting prediction market calibration:limit=6 | UNAVAILABLE | n/a | no fixture recorded for this resource (data mode: fixture) |

## Notices
_No warnings._

## Run metadata
- Request `the-fa51220e10a74b0282b0` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T10:46:42Z · started 2026-12-18T10:50:48.288691Z · 35 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=7)
- Code `f5bcb07bc0b3-dirty` · config `ab2b91f7f25b70ca` · input sha256 `957340ad14770d7c…`
- Simulation seed `2507358381`
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:48:55.573842Z
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:48:39.969183Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:48:22.548714Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:47:28.073616Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:47:30.634764Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:48:22.223526Z
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:48:11.173653Z
