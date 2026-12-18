# ThesisLab research dossier

**Status:** `PARTIAL` · **Question:** Will bitcoin be above $44,500 at 5:00 PM EST on December 18, 2026, as Kalshi market KXBTCD-26DEC1817-T44499.99 resolves, and is the market price justified?
**Hypothesis:** Short-horizon BTC volatility makes the market's implied probability for a near-the-money strike roughly fair after fees.

## Forecast
**P(target resolves YES): 48.9% – 57.7% (median 53.4%, 90% interval)** — interval width 8.8%, within the acceptable width.
Model-averaging alternative (linear pool): 48.9% – 57.7% (median 53.4%, 90% interval).
Method: Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; 20000 seeded Monte Carlo draws (seed 1834738455).

## Paper decision
**No position.**
- edge_after_costs: best conservative edge -0.0446 vs required 0.03
- demonstrated_skill: no non-market estimator beats the base rate out of sample beyond noise (one-sided Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: market_model BSS -0.026 (Brier 0.2591 vs 0.2525, difference +0.0065 ± 0.0210 SE over ~14 effective cases; not significant)

| Check | Passed | Detail |
| --- | --- | --- |
| interval_width | yes | width 0.088 vs acceptable 0.300 |
| decision_deadline | yes | as_of 2026-12-18T11:07:32+00:00 vs deadline 2026-12-18T21:30:00+00:00 |
| same_event | yes | strike, comparator, close time and rules text match the target |
| market_open | yes | closes 2026-12-18T22:00:00+00:00 |
| edge_after_costs | **no** | best conservative edge -0.0446 vs required 0.03 |
| demonstrated_skill | **no** | no non-market estimator beats the base rate out of sample beyond noise (one-sided Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: market_model BSS -0.026 (Brier 0.2591 vs 0.2525, difference +0.0065 ± 0.0210 SE over ~14 effective cases; not significant) |

## Analyst summary (model-written, every number checked against computed facts)
Bitcoin (BTCUSDT) last printed at 44,622.94 with ~11 hours to resolution against a 44,500 strike. The blended model estimates a 53.4% probability (90% range: 48.9%–57.7%) that BTC finishes above the strike, leaning YES. The Kalshi market mid is 56.5%, above the model's upper bound. After fees and slippage, no tradeable edge exists (best conservative edge −4.5% vs required 3%). Walk-forward testing shows the market model has not demonstrated skill over the base rate (BSS −0.026, not significant over ~14 effective cases). Decision: no position.

The root node encompasses all simulated states. The blended median probability is 53.4% (range 48.9%–57.7%), reflecting contributions from the prediction market (weight 0.475, median 56.5%), market model (weight 0.344, median 52.8%), and historical analogues (weight 0.181, median 47.3%). Literature and funding liquidity families contributed zero effective weight.

Low market-model branch (1/3 probability). Under a pessimistic vol/drift draw, the median probability drops to 51.2% (range 47.6%–54.3%). Even here, the estimate remains slightly above 50%, reflecting BTC's modest buffer above the 44,500 strike.

Base market-model branch (1/3 probability). The median probability is 53.4% (range 50.5%–56.3%), closely tracking the root node. Spot is 44,622.94 vs strike 44,499.99 with annualised vol of 0.671, leaving approximately a coin-flip outcome over the short horizon.

High market-model branch (1/3 probability). The median probability rises to 55.6% (range 52.4%–59.0%), the most optimistic scenario. Even here, the probability remains well within the prediction market's current mid of 56.5%, offering no exploitable edge.

The two strongest evidence sources against the YES lean are funding_liquidity and historical_analogues. The funding_liquidity family shows current funding rates near neutral (z-scores of 0.43 and −0.23 vs historical distributions), producing a slightly negative log-likelihood ratio of −0.0051—mildly bearish rather than supportive of a YES outcome. The historical_analogues family estimates a median probability of only 47.3% (466 of 988 historical windows met the condition, effective n 89.8), which is below 50% and argues against BTC staying above the strike. All 11 literature evidence items (E1–E11) were neutral and provided no directional update (log LR 0). Walk-forward validation (market_model BSS −0.026, Brier 0.2591 vs baseline 0.2525, difference +0.0065 ± 0.0210 SE) further undermines confidence in the model's directional lean, as the model has not demonstrated statistically significant skill.

Three invalidation conditions (I1, I2, I3) would alter the current no-position stance. Per I1, if BTCUSDT price rises above 44,722.04, the market model alone would match the prediction market mid of 56.5%, strengthening the YES lean. Per I2, if the Kalshi YES ask falls below 0.432, a YES edge after costs would open. Per I3, if the Kalshi YES bid rises above 0.6345, a NO edge after costs would open. Additionally, if walk-forward skill metrics became statistically significant (currently not, per the Diebold-Mariano test at ~95%), the model's estimates would warrant greater confidence relative to the market price.

## Target definition
| Field | Value |
| --- | --- |
| Resolution definition | The simple average of the 60 seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5:00 PM EST on December 18, 2026 is above 44,499.99 USD (Kalshi KXBTCD-26DEC1817-T44499.99). |
| Observable | binance `BTCUSDT` (level, hourly) |
| Comparator / threshold | > 44,499.99 USD |
| Effective threshold (after reported rounding) | 44,499.99 |
| Resolution time / source | 2026-12-18T22:00:00Z · CF Benchmarks BRTI 60-second average (Kalshi KXBTCD); Binance BTCUSDT used as the observable proxy |
| Horizon | 10.9 h |
| Fields proposed by the model (code-verified) | none |

Ambiguities flagged: The observable proxy is Binance BTCUSDT, but actual resolution uses CF Benchmarks BRTI — these can diverge due to different constituent exchanges and methodology; The threshold text says 'above 44499.99' which is effectively > $44,499.99, while the question text says 'above $44,500' — a $0.01 difference that is practically negligible but technically distinct; CF Benchmarks BRTI methodology (which exchanges are included, weighting) may differ from a single-exchange spot price; Exact 60-second averaging window: 'sixty seconds of CF Benchmarks' BRTI before 5 PM EST' — it is unclear whether this means 4:59:00–4:59:59 PM EST or 4:59:01–5:00:00 PM EST; Current BTC price as of the as_of date (2026-12-18) is not provided in the input, making it impossible to assess how far BTC is from the strike

Competing hypotheses: A scheduled macro release moves BTC beyond diffusion-implied ranges before 5 PM EST; (model-suggested) A scheduled macro release (e.g., FOMC decision) moves BTC beyond diffusion-implied ranges before 5 PM EST; (model-suggested) BTC is already far above the $44,500 strike by as_of date, making resolution near-certain regardless of intraday volatility; (model-suggested) BTC is far below the $44,500 strike, making resolution near-impossible on the intraday horizon; (model-suggested) Short-horizon BTC volatility makes the market's implied probability for a near-the-money strike roughly fair after fees

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | used | 0.344 | 42.8% – 62.6% (median 52.8%, 90% interval) | spot 44622.9 at the last print (2026-12-18 10:59Z) vs strike 44500; 11.0 h from that print to resolution (10.9 h from as_of); annualised vol 0.671 | lognormal (GBM) with EWMA(0.94) volatility and 25%-shrunk momentum drift; parameter uncertainty sampled |
| macro_model | estimator | not_applicable | 0.000 | — | target is not a transformed macro print | — |
| prediction_market | estimator | used | 0.475 | 52.4% – 60.5% (median 56.5%, 90% interval) | mid of bid 0.560 / ask 0.570 [kalshi KXBTCD-26DEC1817-T44499.99; same event: True — strike, comparator, close time and rules text match the target] | market-implied probability (mid); spread mapped to logit uncertainty; treated as one prior, not truth |
| historical_analogues | estimator | used | 0.181 | 38.8% – 55.9% (median 47.3%, 90% interval) | 466 of 988 historical windows met the condition (effective n 89.8) | Beta-Jeffreys posterior on the frequency of the same relative move over the same horizon (overlapping windows, effective n = n/steps) |
| funding_liquidity | adjustment | used | — | log LR -0.005 (range -0.032…0.017) | current funding 0.000033 is z = 0.43 vs 100 historical prints; current funding 0.000013 is z = -0.23 vs 669 historical prints | log LR = ∓0.05 × clip(z_funding, ±3); positive funding (crowded longs) weighs on upside targets |
| physical_constraints | adjustment | not_applicable | — | — | physical family not allowed | — |
| literature | adjustment | used | — | log LR +0.000 (range 0.000…0.000) | 11 evidence item(s) considered (11 neutral, 0 directional but grade D or unverified): no update (log LR 0) | Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5 |
| company_industry | adjustment | not_applicable | — | — | company family not allowed | — |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

### Data inputs and provenance
| Family | Input | Value | Unit | Provenance |
| --- | --- | --- | --- | --- |
| market_model | spot | 44,622.94 | USDT | binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000 · source ts 2026-12-18T10:59:59.999000Z · retrieved 2026-12-18T11:07:37.241406Z · fixture binance/klines_BTCUSDT_1h_1000.json |
| prediction_market | kalshi KXBTCD-26DEC1817-T44499.99 mid | 0.565 | probability | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99 · KXBTCD-26DEC1817-T44499.99 · retrieved 2026-12-18T11:07:36.580590Z · fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |
| historical_analogues | history_points | 999 | observations | binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000 · source ts 2026-12-18T10:59:59.999000Z · retrieved 2026-12-18T11:07:37.241406Z · fixture binance/klines_BTCUSDT_1h_1000.json |
| funding_liquidity | okx BTC-USDT-SWAP funding rate | 0.000033 | rate per 8.0 h | okx [FIXTURE] · https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP · retrieved 2026-12-18T11:07:36.593156Z · fixture okx/funding_BTC-USDT-SWAP.json |
| funding_liquidity | riverbit BTC funding rate | 0.000013 | rate per 1.0 h | riverbit [FIXTURE] · https://pre-api.riverbit.io/info (POST metaAndAssetCtxs, fundingHistory) · retrieved 2026-12-18T11:07:37.813464Z · fixture riverbit/funding_BTC_from=1794960000000.json |

## Walk-forward evaluation
| Family | Cases | Window | Brier | Log loss | Baseline | Baseline Brier | Brier skill | Difference ± SE (effective cases) | Beyond noise | Positives |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| market_model | 150 | 2026-12-11 → 2026-12-17 (hourly, horizon 11 step(s)) | 0.2591 | 0.7115 | expanding-window base rate | 0.2525 | -0.026 | +0.0065 ± 0.0210 (~14) | no | 71 |

## Evidence table
| Id | Family | Grade | Direction | Type | Claim (model extraction) | Verified passage | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | literature | C | neutral | predictive_correlation / machine_learning | The Quantile Estimation through Residual Simulation (QRS) method applied to linear base models on log-transformed realized volatility data consistently outperforms more sophisticated alternatives for probabilistic forecasting of Bitcoin variance. | “Our empirical results for Bitcoin demonstrate that the Quantile Estimation through Residual Simulation (QRS) method, particularly when applied to linear base models operating on log-transformed realized volatility data, consistently outperforms more sophisticated alternatives.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E2 | literature | C | neutral | predictive_correlation / machine_learning | Probabilistic stacking framework is robust for cryptocurrency volatility forecasting, providing comprehensive insights into uncertainty and risk. | “Additionally, we highlight the robustness of the probabilistic stacking framework, providing comprehensive insights into uncertainty and risk inherent in cryptocurrency volatility forecasting.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E3 | literature | C | neutral | descriptive / none | Cryptocurrency markets are characterized by extreme volatility, making deterministic point forecasts inadequate for capturing the full spectrum of potential outcomes. | “Cryptocurrency markets are characterized by extreme volatility, making accurate forecasts essential for effective risk management and informed trading strategies. Traditional deterministic (point) forecasting methods are inadequate for capturing the full spectrum of potential volatility outcomes, underscoring the importance of probabilistic approaches.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E4 | literature | C | neutral | descriptive / machine_learning | Statistical and machine learning approaches can be used for short-term prediction of Bitcoin exchange price fluctuations and realized volatility. | “In this paper, we study the ability to make the short-term prediction of the exchange price fluctuations towards the United States dollar for the Bitcoin market. We use the data of realized volatility collected from one of the largest Bitcoin digital trading offices in 2016 and 2017 as well as order information. Experiments are performed to evaluate a variety of statistical and machine learning approaches.” | Bitcoin Volatility Forecasting with a Glimpse into Buy and Sell Orders (2018) https://arxiv.org/abs/1802.04065v3 [abstract] |
| E5 | literature | C | neutral | descriptive / machine_learning | LGBM models using 69 predictors (market, behavioral, macroeconomic) effectively capture nonlinear and high-variance characteristics of cryptocurrency markets for Bitcoin realized volatility forecasting. | “The results demonstrate that LGBM models effectively capture the nonlinear and high-variance characteristics of cryptocurrency markets while providing interpretable insights into the underlying volatility dynamics.” | Multivariate Forecasting of Bitcoin Volatility with Gradient Boosting: Deterministic, Probabilistic, and Feature Importance Perspectives (2025) https://arxiv.org/abs/2511.20105v1 [abstract] |
| E6 | literature | C | neutral | predictive_correlation / machine_learning | Trading volume, lagged volatility measures, investor attention, and market capitalization are consistently identified as the main drivers of Bitcoin realized volatility. | “To identify the main drivers of volatility, we employ gain-based and permutation feature importance techniques, consistently highlighting the significance of trading volume, lagged volatility measures, investor attention, and market capitalization.” | Multivariate Forecasting of Bitcoin Volatility with Gradient Boosting: Deterministic, Probabilistic, and Feature Importance Perspectives (2025) https://arxiv.org/abs/2511.20105v1 [abstract] |
| E7 | literature | C | neutral | descriptive / machine_learning | Two quantile-based approaches are explored for probabilistic forecasting of Bitcoin realized volatility: direct quantile regression using pinball loss and a residual simulation method transforming point forecasts into predictive distributions. | “For probabilistic forecasting, we explore two quantile-based approaches: direct quantile regression using the pinball loss function, and a residual simulation method that transforms point forecasts into predictive distributions.” | Multivariate Forecasting of Bitcoin Volatility with Gradient Boosting: Deterministic, Probabilistic, and Feature Importance Perspectives (2025) https://arxiv.org/abs/2511.20105v1 [abstract] |
| E8 | literature | C | neutral | predictive_correlation / time_series_econometric | Lagged realized variance of Bitcoin increases future realized variance, indicating volatility clustering and persistence in the Bitcoin market. | “Empirical study shows that the lagged realized variance increases the future realized variance, while the jumps, especially positive ones, significantly reduce future realized variance.” | Risk of Bitcoin Market: Volatility, Jumps, and Forecasts (2019) https://arxiv.org/abs/1912.05228v3 [abstract] |
| E9 | literature | C | neutral | predictive_correlation / time_series_econometric | Positive jumps in Bitcoin significantly reduce future realized variance. | “the jumps, especially positive ones, significantly reduce future realized variance.” | Risk of Bitcoin Market: Volatility, Jumps, and Forecasts (2019) https://arxiv.org/abs/1912.05228v3 [abstract] |
| E10 | literature | B | neutral | predictive_correlation / time_series_econometric | Out-of-sample forecasting shows that explicitly modelling jumps and signed estimators improves long-term realized variance forecasts for Bitcoin, but not short-term ones. | “The out-of-sample forecasting model reveals that, in terms of forecasting accuracy and utility gain, investors interested in the long-term realized variance benefit from explicitly modelling the jumps and signed estimators, which is unnecessary for the short-term realized variance forecast.” | Risk of Bitcoin Market: Volatility, Jumps, and Forecasts (2019) https://arxiv.org/abs/1912.05228v3 [abstract] |
| E11 | literature | C | neutral | descriptive / descriptive_statistics | The Bitcoin market is extremely risky, exhibiting high volatility, entangled jumps, and extensive consecutive jumps reflecting major worldwide incidents. | “The Bitcoin market is extremely risky in the sense of volatility, entangled jumps, and extensive consecutive jumps, which reflect the major incidents worldwide.” | Risk of Bitcoin Market: Volatility, Jumps, and Forecasts (2019) https://arxiv.org/abs/1912.05228v3 [abstract] |

Interpretation (model, kept separate from the evidence):
- E1: The paper provides methodology for probabilistic volatility forecasting of Bitcoin, which informs how to model the distribution (especially tails and uncertainty) of Bitcoin price movements. However, it does not directly predict price levels or direction, so it is relevant to modeling the distribution around the target but does not indicate whether Bitcoin will be above or below the threshold.
- E2: The robustness of ensemble probabilistic methods for Bitcoin volatility forecasting is relevant to understanding how to model uncertainty in Bitcoin price distributions, but does not inform the direction of price movement toward or away from the $44,500 threshold.
- E3: The characterization of extreme volatility in cryptocurrency markets suggests wide confidence intervals around any Bitcoin price forecast at the December 2026 horizon, which is relevant to assessing the probability of the target threshold being crossed but does not indicate a direction.
- E4: The paper studies Bitcoin volatility forecasting methods, which is relevant to modeling the distribution of Bitcoin prices (volatility structure), but the abstract alone provides no specific findings, accuracy metrics, or directional information about future Bitcoin price levels. It offers no evidence for or against BTC being above $44,499.99 in December 2026.
- E5: This study informs how to model Bitcoin volatility distributions using gradient boosting methods, which is relevant for understanding the uncertainty around future Bitcoin price levels, but it does not directly predict whether Bitcoin will be above or below a specific price threshold.
- E6: Identifying key volatility drivers (volume, lagged volatility, attention, market cap) informs which variables to monitor when assessing the likelihood of Bitcoin reaching a price threshold, though volatility drivers do not directly indicate price direction.
- E7: The probabilistic forecasting methodology could inform how to construct prediction intervals for Bitcoin volatility, which is a component of modeling the distribution of future Bitcoin prices, but the abstract provides no results on accuracy or calibration.
- E8: Volatility clustering in Bitcoin means that periods of high volatility beget further high volatility. This informs the distribution (volatility dynamics) of Bitcoin but does not directly indicate whether the price will be above or below a specific threshold in December 2026.
- E9: The asymmetric effect of jumps on future volatility is relevant for modeling the distribution of Bitcoin returns and tail risk, but does not directly indicate the direction of price movement toward or away from the $44,500 threshold.
- E10: This finding is relevant for anyone modeling the volatility distribution of Bitcoin over a longer horizon (such as to December 2026). Better volatility forecasts help calibrate the probability distribution around price thresholds, but do not by themselves indicate the direction of price.
- E11: High volatility and jump risk in Bitcoin imply wide uncertainty bands around any future price forecast. This is relevant to modeling the distribution of outcomes for the December 2026 threshold question, as fat tails increase the probability mass in both directions.

**Strongest evidence against the forecast's lean (YES, median 53.4%):** funding_liquidity, historical_analogues

## Scenario tree
- **S1 all simulated states** — branch probability 100.0%; P(event) 48.9% – 57.7% (median 53.4%, 90% interval); condition: unconditional posterior
  - **S1.1 low market model** — branch probability 33.3%; P(event) 47.6% – 54.3% (median 51.2%, 90% interval); condition: market_model draw in its lowest tercile
  - **S1.2 base market model** — branch probability 33.3%; P(event) 50.5% – 56.2% (median 53.4%, 90% interval); condition: market_model draw in its middle tercile
  - **S1.3 high market model** — branch probability 33.3%; P(event) 52.4% – 59.0% (median 55.6%, 90% interval); condition: market_model draw in its highest tercile

## Ablation (remove one family at a time)
| Removed | Median | Interval | Width | Δ width | Decision | Changed |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | 53.8% | 49.8%–57.7% | 7.9% | -0.9% | no_position | no |
| historical_analogues | 54.8% | 49.8%–59.5% | 9.7% | +0.9% | no_position | no |
| prediction_market | 50.6% | 43.4%–57.7% | 14.3% | +5.5% | no_position | no |
| funding_liquidity | 53.6% | 49.2%–57.9% | 8.7% | -0.1% | no_position | no |
| literature | 53.4% | 49.0%–57.8% | 8.8% | -0.0% | no_position | no |

## Sensitivity
| Parameter | Change | Median | Interval |
| --- | --- | --- | --- |
| weight[market_model] | ×0.5 | 53.6% | 49.8%–57.4% |
| weight[market_model] | ×2 | 53.2% | 47.6%–58.7% |
| weight[historical_analogues] | ×0.5 | 54.0% | 49.5%–58.6% |
| weight[historical_analogues] | ×2 | 52.4% | 48.0%–56.9% |
| weight[prediction_market] | ×0.5 | 52.5% | 47.2%–57.8% |
| weight[prediction_market] | ×2 | 54.4% | 50.5%–58.2% |
| log_lr[funding_liquidity] | ×0 | 53.6% | 49.2%–57.9% |
| log_lr[funding_liquidity] | ×2 | 53.2% | 48.6%–57.7% |
| log_lr[literature] | ×0 | 53.4% | 49.0%–57.8% |
| log_lr[literature] | ×2 | 53.4% | 49.0%–57.8% |
| market_model volatility | ×0.75 | 53.8% | 49.4%–58.2% |
| market_model volatility | ×1.25 | 53.1% | 48.7%–57.5% |

## Market vs model
| Field | Value |
| --- | --- |
| Market | kalshi `KXBTCD-26DEC1817-T44499.99` — Bitcoin price on Dec 18, 2026? |
| Same event as the target | yes — strike, comparator, close time and rules text match the target |
| YES bid / ask / mid / last | 0.5600 / 0.5700 / 0.5650 / 0.5400 |
| Depth at best ask | 992.00 |
| Model lower / median / upper | 0.4892 / 0.5340 / 0.5773 |
| Fees per contract (YES / NO) | 0.0172 / 0.0172 |
| Slippage | 0.0100 |
| All-in cost YES / NO | 0.5972 / 0.4672 |
| Conservative edge YES / NO | -0.1080 / -0.0446 |
| Quote provenance | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99 · KXBTCD-26DEC1817-T44499.99 · retrieved 2026-12-18T11:07:36.580590Z · fixture kalshi/market_KXBTCD-26DEC1817-T44499.99.json |

Settlement terms: _If the simple average of the sixty seconds of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 5 PM EST is above 44499.99 at 5 PM EST on Dec 18, 2026, then the market resolves to Yes. Not all cryptocurrency price data is the same. While checking a source like Google or Coinbase may help guide your decision, the price used to determine this market is based on CF Benchmarks' corresponding Real Time Index (RTI). At the last minute before expiration, 60 RTI prices are collected. The official and final value is the average of these prices._

## Equations
| Id | Kind | Expression | Meaning | Citation | Passage verified |
| --- | --- | --- | --- | --- | --- |
| M1 | model | `logit P = Σᵢ wᵢ·logit pᵢ + Σⱼ ℓⱼ` | posterior log-odds: weighted log pool of estimator families plus log likelihood ratios of adjustment families | — | — |
| M2 | model | `wᵢ ∝ w₀ᵢ·clip(1 + 2·BSSᵢ, 0.1, 2)·sᵢ, w ~ Dirichlet(60·w)` | declared base weight × walk-forward Brier-skill multiplier (losses penalised twice as hard as gains are rewarded) × market scale sᵢ (prediction markets only: same-event factor × liquidity clip(log₁₀(volume+1)/4, 0.5, 1.5)), with Dirichlet weight uncertainty | — | — |
| M3 | model | `P(S_T > K) = Φ((ln(S₀/K) + (μ − σ²/2)τ) / (σ√τ))` | lognormal price model from the last print; σ from EWMA(0.94) annualised at the series' empirical observation rate, μ = 0.25 × trailing 30-period drift, τ in years | — | — |
| M4 | model | `p ~ Beta(k_eff + ½, n_eff − k_eff + ½), n_eff = n / h` | base rate of the same relative move over the same horizon | — | — |
| M5 | model | `ℓ_lit = Σ_r 0.5^r·sign·g(grade)·rel, \|ℓ_lit\| ≤ 0.5` | graded evidence: A 0.20, B 0.12, C 0.05, D 0; relevance weights 1/0.6/0.3 | — | — |
| M6 | model | `f* = (p − c)/(1 − c), f = min(k·f*, f_max)` | fractional Kelly at the conservative probability bound | — | — |
| M7 | model | `CE = u⁻¹(p·u(W + n(1−c)) + (1−p)·u(W − n·c)) − W, u CRRA(γ)` | expected-utility check | — | — |

## Assumptions
- **A1** (model): Signal families are conditionally independent given the target after declared weighting; correlated literature is discounted geometrically.
- **A2** (model): Prediction markets are one prior among several, never ground truth; a market that resolves at a different time is context only, and one that settles on a different definition at the same time gets half weight and wider uncertainty; neither is ever traded.
- **A3** (model): The probability range is the central credible interval of the Monte Carlo posterior, not a frequentist confidence interval.
- **A4** (model): Prices follow a lognormal diffusion over the horizon; jumps and volatility regime shifts are represented only through parameter uncertainty.
- **A5** (data): Binance BTCUSDT is used as a proxy for the resolution index; basis between the two is not modelled.
- **A6** (extracted, arxiv:2508.15922v1): Log-transformation of realized volatility improves quantile estimation
- **A7** (extracted, arxiv:2508.15922v1): Linear base models are sufficient for capturing volatility dynamics
- **A8** (extracted, arxiv:2508.15922v1): Combining multiple base model forecasts via stacking improves probabilistic calibration
- **A9** (extracted, arxiv:1802.04065v3): Short-term price fluctuation patterns from 2016-2017 data may generalize to other periods
- **A10** (extracted, arxiv:2511.20105v1): 69 predictors encompassing market, behavioral, and macroeconomic indicators are sufficient to capture volatility dynamics
- **A11** (extracted, arxiv:2511.20105v1): Feature importance rankings from LGBM models reflect genuine predictive relationships
- **A12** (extracted, arxiv:1912.05228v3): Realized variance measures from high-frequency Bitcoin data
- **A13** (extracted, arxiv:1912.05228v3): Jump decomposition methodology applied to Bitcoin returns
- **A14** (extracted, arxiv:1912.05228v3): Out-of-sample evaluation framework for realized variance forecasting
- **A15** (extracted, arxiv:1912.05228v3): Distinction between short-term and long-term forecast horizons

## Limitations
- 5 document(s) had metadata only (no abstract or text) and were not used as evidence: Modeling and Forecasting Realized Volatility; Edgeworth Expansions for Realized Volatility and Related Estimators; Unruly by Design: Fee Volatility and Strategic Attacks in Bitcoin Mining
- funding venues skipped: 1024ex BTC-USDC: funding history too short

## Invalidation conditions
| Id | Condition | Metric | Rule | Current |
| --- | --- | --- | --- | --- |
| I1 | Spot crosses the level at which the market model alone gives same-event market mid (0.565). | BTCUSDT price | > 44,722.0373 | 44,622.9400 |
| I2 | A YES edge after costs opens: the ask falls far enough below the model's lower bound. (current fees and slippage, required edge included) | kalshi KXBTCD-26DEC1817-T44499.99 yes_ask | < 0.4320 | 0.5700 |
| I3 | A NO edge after costs opens: the bid rises far enough above the model's upper bound. (current fees and slippage, required edge included) | kalshi KXBTCD-26DEC1817-T44499.99 yes_bid | > 0.6345 | 0.5600 |

## Monitoring triggers
| Id | Trigger | Source | Condition | Action |
| --- | --- | --- | --- | --- |
| T1 | Re-run when the decision market quote moves materially. | kalshi KXBTCD-26DEC1817-T44499.99 | \|Δ mid\| ≥ 0.05 since this dossier | re-run ThesisLab; re-check edge after costs |
| T2 | Decision deadline approaching. | clock | ≤ 24 h | final re-run before the deadline |

## Forecast record (score later with `thesislab score`)
| Field | Value |
| --- | --- |
| Forecast id | `tl-ce495268dd7e34c87b28` |
| Issued / resolves | 2026-12-18T11:07:32Z → 2026-12-18T22:00:00Z |
| Range / scoring probability | 48.9%–57.7% / 0.5340 |
| Market probability at issue | 0.5650 |
| Model version / evidence hash | thesislab-model-2026.12.18 / `5e2e6406b31f8536…` |

## Sources
| Source | Resource | Status | Retrieved | Detail |
| --- | --- | --- | --- | --- |
| 1024ex | perp-funding:BTC-USDC | FIXTURE | 2026-12-18T11:07:36.631581Z | https://api-mainnet.1024ex.com/api/v1/perp/markets/BTC-USDC/ticker |
| arxiv | search:(all:bitcoin AND all:realized AND all:volatility AND all:forecasting) OR (all:prediction AND all:market AND all:calibration):max=6 | FIXTURE | 2026-12-18T11:07:37.902416Z | https://export.arxiv.org/api/query?search_query=%28all:bitcoin+AND+all:realized+AND+all:volatility+AND+all:forecasting%29+OR+%28all:prediction+AND+all:market+AND+all:calibration%29&start=0&max_results=6&sortBy=relevance |
| binance | klines:BTCUSDT:1d:1000 | FIXTURE | 2026-12-18T11:07:37.249047Z | https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=1000 |
| binance | klines:BTCUSDT:1h:1000 | FIXTURE | 2026-12-18T11:07:37.241406Z | https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000 |
| kalshi | market:KXBTCD-26DEC1817-T44499.99 | FIXTURE | 2026-12-18T11:07:36.580590Z | https://api.elections.kalshi.com/trade-api/v2/markets/KXBTCD-26DEC1817-T44499.99 |
| nber | search:bitcoin realized volatility forecasting prediction market calibration:rows=5 | FIXTURE | 2026-12-18T11:07:38.284046Z | https://api.crossref.org/works?filter=prefix:10.3386&query=bitcoin+realized+volatility+forecasting+prediction+market+calibration&rows=5&select=DOI,title,abstract,published,issued,author,URL |
| okx | funding:BTC-USDT-SWAP | FIXTURE | 2026-12-18T11:07:36.593156Z | https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP |
| riverbit | funding:BTC:from=1794960000000 | FIXTURE | 2026-12-18T11:07:37.813464Z | https://pre-api.riverbit.io/info (POST metaAndAssetCtxs, fundingHistory) |
| semantic_scholar | search:bitcoin realized volatility forecasting prediction market calibration:limit=6 | UNAVAILABLE | n/a | no fixture recorded for this resource (data mode: fixture) |

## Notices
_No warnings._

## Run metadata
- Request `the-3e2ef209874a4a10b7ed` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T11:07:32Z · started 2026-12-18T11:12:41.376050Z · 36 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=7)
- Code `1e754bde557a-dirty` · config `adbb92ccd5046d09` · input sha256 `6d5be317f2220c29…`
- Simulation seed `1834738455`
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:09:38.618389Z
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:09:56.270968Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:08:10.910183Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:09:16.632446Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:08:06.242838Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:09:18.583909Z
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:09:04.475853Z
