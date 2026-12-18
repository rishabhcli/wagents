# ThesisLab research dossier

**Status:** `PARTIAL` · **Question:** Ablation: the same BTC question with the prediction-market family removed. How much does the range widen and does the paper position survive?
**Hypothesis:** Short-horizon BTC volatility makes the market's implied probability for a near-the-money strike roughly fair after fees.

## Forecast
**P(target resolves YES): 43.4% – 57.7% (median 50.6%, 90% interval)** — interval width 14.3%, within the acceptable width.
Model-averaging alternative (linear pool): 43.5% – 57.6% (median 50.6%, 90% interval).
Method: Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; 20000 seeded Monte Carlo draws (seed 3984688730).

## Paper decision
**No position.**
- edge_after_costs: best conservative edge -0.0445 vs required 0.03
- demonstrated_skill: no non-market estimator beats the base rate out of sample beyond noise (one-sided Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: market_model BSS -0.026 (Brier 0.2591 vs 0.2525, difference +0.0065 ± 0.0210 SE over ~14 effective cases; not significant)

| Check | Passed | Detail |
| --- | --- | --- |
| interval_width | yes | width 0.143 vs acceptable 0.300 |
| decision_deadline | yes | as_of 2026-12-18T11:07:32+00:00 vs deadline 2026-12-18T21:30:00+00:00 |
| same_event | yes | strike, comparator, close time and rules text match the target |
| market_open | yes | closes 2026-12-18T22:00:00+00:00 |
| edge_after_costs | **no** | best conservative edge -0.0445 vs required 0.03 |
| demonstrated_skill | **no** | no non-market estimator beats the base rate out of sample beyond noise (one-sided Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: market_model BSS -0.026 (Brier 0.2591 vs 0.2525, difference +0.0065 ± 0.0210 SE over ~14 effective cases; not significant) |

## Analyst summary (model-written, every number checked against computed facts)
BTC spot at 44,622.94 sits modestly above the 44,500 strike with ~11 hours to resolution. The model median probability of YES is 0.5061 (90% range 0.4343–0.5773, width 0.1429). The Kalshi mid is 0.565, implying the market is slightly more confident than our model. No position is recommended: the best conservative edge is −0.0445 versus a required 0.03, and the market_model has not demonstrated out-of-sample skill (BSS −0.026, Brier difference +0.0065 ± 0.021 SE over ~14 effective cases). The forecast leans YES but the edge is insufficient to trade.

The root node encompasses all simulated states. The median probability is 0.5061 with a 90% credible interval of 0.4343–0.5773 (width 0.1429), well within the acceptable width of 0.3. This reflects a near-coin-flip with a slight YES lean given spot (44,622.94) is above the strike (44,500).

The low market model branch (probability 0.3333) captures scenarios where drift or volatility push BTC down. The median here is 0.4648 (range 0.4125–0.5044), meaning even in the bearish branch the probability of YES does not collapse, since spot is only ~0.3% above the strike.

The base market model branch (probability 0.3333) uses the central vol and drift estimate. Median is 0.5069 (range 0.4694–0.542), very close to the overall median, consistent with annualised vol of 0.671 and tau of 0.001255 years.

The high market model branch (probability 0.3333) captures favorable drift or reduced vol scenarios. Median is 0.5473 (range 0.5049–0.6001), the most bullish branch, yet still below the Kalshi mid of 0.565.

The forecast leans YES, but two evidence families push back. First, the funding_liquidity family: current funding rates are near-neutral (z-scores of 0.43 and −0.23 relative to historical distributions), contributing a slightly negative log likelihood ratio of −0.0051. This suggests no directional funding pressure supporting BTC upside. Second, historical_analogues: 466 of 988 analogous windows met the condition (effective n 89.8), yielding a median probability of 0.4726—below 0.50 and below the market_model's 0.5275. This historical base rate mildly favors NO. All seven literature evidence items (E1–E7) are neutral, providing no directional support. E6 notes that cryptocurrency markets exhibit extreme volatility, underscoring the uncertainty around any directional lean over short horizons.

Three invalidation conditions (I1, I2, I3) would alter the assessment. Per I1, if BTC spot rises above 44,722.04, the market model alone would match the same-event Kalshi mid of 0.565, strengthening the YES case. Per I2, if the Kalshi YES ask falls below 0.3771 (currently 0.57), a YES edge after costs would open. Per I3, if the Kalshi YES bid rises above 0.6345 (currently 0.56), a NO edge after costs would open. Additionally, demonstrated out-of-sample forecasting skill would change the view: the walk-forward test shows market_model BSS of −0.026 with a Brier difference of +0.0065 ± 0.021 SE over ~14 effective cases, which is not statistically significant. If the model achieved significant positive BSS, the committee could consider trading the lean.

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

Ambiguities flagged: The observable proxy is Binance BTCUSDT while actual resolution uses CF Benchmarks BRTI — these can diverge due to exchange-specific liquidity, latency, and index construction methodology; The question text asks about an ablation removing the prediction-market family and whether the paper position survives, which is an analytical/meta question layered on top of the threshold resolution — it is unclear whether the question resolves purely on the BRTI threshold or on the analytical conclusion about the position; Whether 'above 44499.99' is strictly greater than (>) or greater-than-or-equal (>=) — the rules say 'above' which typically means strictly greater; CF Benchmarks index methodology (which exchanges feed the BRTI, weighting, handling of outliers) could affect the final value vs. Binance spot price

Competing hypotheses: A scheduled macro release moves BTC beyond diffusion-implied ranges before 5 PM EST; (model-suggested) A scheduled macro release (e.g., FOMC decision, CPI) moves BTC beyond diffusion-implied ranges before 5 PM EST; (model-suggested) BTC is trading far above 44,499.99 by Dec 18 2026 making the threshold trivially resolved Yes with near-certainty; (model-suggested) BTC has experienced a significant drawdown and is trading well below 44,499.99 making resolution No near-certain regardless of short-horizon volatility; (model-suggested) Short-horizon realized volatility around the strike is low enough that the implied probability is mispriced relative to the actual probability, making the paper position profitable even without the prediction-market signal family

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | used | 0.655 | 42.7% – 62.6% (median 52.8%, 90% interval) | spot 44622.9 at the last print (2026-12-18 10:59Z) vs strike 44500; 11.0 h from that print to resolution (10.9 h from as_of); annualised vol 0.671 | lognormal (GBM) with EWMA(0.94) volatility and 25%-shrunk momentum drift; parameter uncertainty sampled |
| macro_model | estimator | not_applicable | 0.000 | — | target is not a transformed macro print | — |
| prediction_market | estimator | disabled | 0.000 | — | removed by request (disabled_families) | — |
| historical_analogues | estimator | used | 0.345 | 38.7% – 56.0% (median 47.3%, 90% interval) | 466 of 988 historical windows met the condition (effective n 89.8) | Beta-Jeffreys posterior on the frequency of the same relative move over the same horizon (overlapping windows, effective n = n/steps) |
| funding_liquidity | adjustment | used | — | log LR -0.005 (range -0.032…0.017) | current funding 0.000033 is z = 0.43 vs 100 historical prints; current funding 0.000013 is z = -0.23 vs 669 historical prints | log LR = ∓0.05 × clip(z_funding, ±3); positive funding (crowded longs) weighs on upside targets |
| physical_constraints | adjustment | not_applicable | — | — | physical family not allowed | — |
| literature | adjustment | used | — | log LR +0.000 (range 0.000…0.000) | 7 evidence item(s) considered (7 neutral, 0 directional but grade D or unverified): no update (log LR 0) | Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5 |
| company_industry | adjustment | not_applicable | — | — | company family not allowed | — |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

### Data inputs and provenance
| Family | Input | Value | Unit | Provenance |
| --- | --- | --- | --- | --- |
| market_model | spot | 44,622.94 | USDT | binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000 · source ts 2026-12-18T10:59:59.999000Z · retrieved 2026-12-18T11:07:37.241406Z · fixture binance/klines_BTCUSDT_1h_1000.json |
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
| E1 | literature | C | neutral | descriptive / descriptive_statistics | Prediction market prices on Kalshi exhibit persistent underconfidence in political markets, where prices compress toward 50%, but calibration varies systematically by event domain, time-to-resolution, and trade size. | “The most robust pattern is persistent underconfidence in political markets, where prices compress toward 50\%; it replicates on Polymarket.” | Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets (2026) https://arxiv.org/abs/2602.19520v2 [abstract] |
| E2 | literature | C | neutral | descriptive / descriptive_statistics | A descriptive decomposition of cell-level logistic recalibration slopes explains 87.3% of in-sample variance on Kalshi and 71.5% out-of-sample. | “A descriptive decomposition of cell-level logistic recalibration slopes explains 87.3\% of in-sample variance on Kalshi (71.5\% out-of-sample).” | Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets (2026) https://arxiv.org/abs/2602.19520v2 [abstract] |
| E3 | literature | C | neutral | descriptive / descriptive_statistics | Calibration is conditional: a price's meaning depends on what, when and how much is traded. | “Calibration is therefore conditional: a price's meaning depends on what, when and how much is traded.” | Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets (2026) https://arxiv.org/abs/2602.19520v2 [abstract] |
| E4 | literature | C | neutral | predictive_correlation / machine_learning | The Quantile Estimation through Residual Simulation (QRS) method applied to linear base models on log-transformed realized volatility data consistently outperforms more sophisticated alternatives for probabilistic forecasting of Bitcoin variance. | “Our empirical results for Bitcoin demonstrate that the Quantile Estimation through Residual Simulation (QRS) method, particularly when applied to linear base models operating on log-transformed realized volatility data, consistently outperforms more sophisticated alternatives.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E5 | literature | C | neutral | predictive_correlation / machine_learning | Probabilistic stacking framework is robust for cryptocurrency volatility forecasting, providing comprehensive insights into uncertainty and risk. | “Additionally, we highlight the robustness of the probabilistic stacking framework, providing comprehensive insights into uncertainty and risk inherent in cryptocurrency volatility forecasting.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E6 | literature | C | neutral | descriptive / none | Cryptocurrency markets are characterized by extreme volatility, making deterministic point forecasts inadequate for capturing the full spectrum of potential outcomes. | “Cryptocurrency markets are characterized by extreme volatility, making accurate forecasts essential for effective risk management and informed trading strategies. Traditional deterministic (point) forecasting methods are inadequate for capturing the full spectrum of potential volatility outcomes, underscoring the importance of probabilistic approaches.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E7 | literature | C | neutral | descriptive / machine_learning | Statistical and machine learning approaches can be used for short-term prediction of Bitcoin exchange price fluctuations and realized volatility. | “In this paper, we study the ability to make the short-term prediction of the exchange price fluctuations towards the United States dollar for the Bitcoin market. We use the data of realized volatility collected from one of the largest Bitcoin digital trading offices in 2016 and 2017 as well as order information. Experiments are performed to evaluate a variety of statistical and machine learning approaches.” | Bitcoin Volatility Forecasting with a Glimpse into Buy and Sell Orders (2018) https://arxiv.org/abs/1802.04065v3 [abstract] |

Interpretation (model, kept separate from the evidence):
- E1: The target is a Kalshi binary contract on Bitcoin price. The finding that calibration varies by event domain means Kalshi prices on crypto contracts may not be well-calibrated probabilities. However, the specific underconfidence result is about political markets, not crypto, so the direction of any miscalibration for the target contract is unknown.
- E2: Demonstrates that systematic miscalibration patterns on Kalshi are predictable and decomposable, which is relevant for interpreting any Kalshi contract price (including the target KXBTCD contract) as a probability. However, the specific adjustment needed for Bitcoin contracts is not stated.
- E3: This general finding implies that the Kalshi KXBTCD contract price should not be naively read as a probability without domain-specific calibration adjustment, but the paper does not provide the specific adjustment for Bitcoin threshold contracts.
- E4: The paper provides methodology for probabilistic volatility forecasting of Bitcoin, which informs how to model the distribution (especially tails and uncertainty) of Bitcoin price movements. However, it does not directly predict price levels or direction, so it is relevant to modeling the distribution around the target but does not indicate whether Bitcoin will be above or below the threshold.
- E5: The robustness of ensemble probabilistic methods for Bitcoin volatility forecasting is relevant to understanding how to model uncertainty in Bitcoin price distributions, but does not inform the direction of price movement toward or away from the $44,500 threshold.
- E6: The characterization of extreme volatility in cryptocurrency markets suggests wide confidence intervals around any Bitcoin price forecast at the December 2026 horizon, which is relevant to assessing the probability of the target threshold being crossed but does not indicate a direction.
- E7: The paper studies Bitcoin volatility forecasting methods, which is relevant to modeling the distribution of Bitcoin prices (volatility structure), but the abstract alone provides no specific findings, accuracy metrics, or directional information about future Bitcoin price levels. It offers no evidence for or against BTC being above $44,499.99 in December 2026.

**Strongest evidence against the forecast's lean (YES, median 50.6%):** funding_liquidity, historical_analogues

## Scenario tree
- **S1 all simulated states** — branch probability 100.0%; P(event) 43.4% – 57.7% (median 50.6%, 90% interval); condition: unconditional posterior
  - **S1.1 low market model** — branch probability 33.3%; P(event) 41.2% – 50.4% (median 46.5%, 90% interval); condition: market_model draw in its lowest tercile
  - **S1.2 base market model** — branch probability 33.3%; P(event) 46.9% – 54.2% (median 50.7%, 90% interval); condition: market_model draw in its middle tercile
  - **S1.3 high market model** — branch probability 33.3%; P(event) 50.5% – 60.0% (median 54.7%, 90% interval); condition: market_model draw in its highest tercile

## Ablation (remove one family at a time)
| Removed | Median | Interval | Width | Δ width | Decision | Changed |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | 46.9% | 38.4%–55.9% | 17.5% | +3.2% | no_position | no |
| historical_analogues | 52.4% | 42.3%–62.5% | 20.2% | +5.9% | no_position | no |
| funding_liquidity | 51.0% | 43.7%–58.2% | 14.5% | +0.2% | no_position | no |
| literature | 50.7% | 43.5%–58.1% | 14.5% | +0.3% | no_position | no |

## Sensitivity
| Parameter | Change | Median | Interval |
| --- | --- | --- | --- |
| weight[market_model] | ×0.5 | 49.9% | 43.2%–56.5% |
| weight[market_model] | ×2 | 51.5% | 43.4%–59.8% |
| weight[historical_analogues] | ×0.5 | 51.5% | 43.4%–59.8% |
| weight[historical_analogues] | ×2 | 49.9% | 43.2%–56.5% |
| log_lr[funding_liquidity] | ×0 | 51.0% | 43.7%–58.2% |
| log_lr[funding_liquidity] | ×2 | 50.6% | 43.2%–57.9% |
| log_lr[literature] | ×0 | 50.7% | 43.5%–58.1% |
| log_lr[literature] | ×2 | 50.7% | 43.5%–58.1% |
| market_model volatility | ×0.75 | 51.5% | 44.3%–58.8% |
| market_model volatility | ×1.25 | 50.2% | 43.0%–57.5% |

## Market vs model
| Field | Value |
| --- | --- |
| Market | kalshi `KXBTCD-26DEC1817-T44499.99` — Bitcoin price on Dec 18, 2026? |
| Same event as the target | yes — strike, comparator, close time and rules text match the target |
| YES bid / ask / mid / last | 0.5600 / 0.5700 / 0.5650 / 0.5400 |
| Depth at best ask | 992.00 |
| Model lower / median / upper | 0.4343 / 0.5061 / 0.5773 |
| Fees per contract (YES / NO) | 0.0172 / 0.0172 |
| Slippage | 0.0100 |
| All-in cost YES / NO | 0.5972 / 0.4672 |
| Conservative edge YES / NO | -0.1628 / -0.0445 |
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
- **A6** (extracted, arxiv:2602.19520v2): Prediction market prices can be interpreted as probabilities after recalibration
- **A7** (extracted, arxiv:2602.19520v2): Cell-level logistic recalibration is an appropriate framework
- **A8** (extracted, arxiv:2602.19520v2): Logistic recalibration is an appropriate model for capturing miscalibration
- **A9** (extracted, arxiv:2602.19520v2): Market microstructure factors systematically affect price informativeness
- **A10** (extracted, arxiv:2508.15922v1): Log-transformation of realized volatility improves quantile estimation
- **A11** (extracted, arxiv:2508.15922v1): Linear base models are sufficient for capturing volatility dynamics
- **A12** (extracted, arxiv:2508.15922v1): Combining multiple base model forecasts via stacking improves probabilistic calibration
- **A13** (extracted, arxiv:1802.04065v3): Short-term price fluctuation patterns from 2016-2017 data may generalize to other periods

## Limitations
- 5 document(s) had metadata only (no abstract or text) and were not used as evidence: Modeling and Forecasting Realized Volatility; Edgeworth Expansions for Realized Volatility and Related Estimators; Unruly by Design: Fee Volatility and Strategic Attacks in Bitcoin Mining
- funding venues skipped: 1024ex BTC-USDC: funding history too short

## Invalidation conditions
| Id | Condition | Metric | Rule | Current |
| --- | --- | --- | --- | --- |
| I1 | Spot crosses the level at which the market model alone gives same-event market mid (0.565). | BTCUSDT price | > 44,722.0373 | 44,622.9400 |
| I2 | A YES edge after costs opens: the ask falls far enough below the model's lower bound. (current fees and slippage, required edge included) | kalshi KXBTCD-26DEC1817-T44499.99 yes_ask | < 0.3771 | 0.5700 |
| I3 | A NO edge after costs opens: the bid rises far enough above the model's upper bound. (current fees and slippage, required edge included) | kalshi KXBTCD-26DEC1817-T44499.99 yes_bid | > 0.6345 | 0.5600 |

## Monitoring triggers
| Id | Trigger | Source | Condition | Action |
| --- | --- | --- | --- | --- |
| T1 | Re-run when the decision market quote moves materially. | kalshi KXBTCD-26DEC1817-T44499.99 | \|Δ mid\| ≥ 0.05 since this dossier | re-run ThesisLab; re-check edge after costs |
| T2 | Decision deadline approaching. | clock | ≤ 24 h | final re-run before the deadline |

## Forecast record (score later with `thesislab score`)
| Field | Value |
| --- | --- |
| Forecast id | `tl-54ec603f9dfa5d2d74f7` |
| Issued / resolves | 2026-12-18T11:07:32Z → 2026-12-18T22:00:00Z |
| Range / scoring probability | 43.4%–57.7% / 0.5061 |
| Market probability at issue | 0.5650 |
| Model version / evidence hash | thesislab-model-2026.12.18 / `fcb5ba313791f97a…` |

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
- Request `the-e1dfcd152edf4a92a732` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T11:07:32Z · started 2026-12-18T11:12:41.269330Z · 51 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=7)
- Code `1e754bde557a-dirty` · config `adbb92ccd5046d09` · input sha256 `ed81865af46b3b50…`
- Simulation seed `3984688730`
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:08:48.564816Z
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:08:31.691364Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:08:10.910183Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:08:02.412287Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:08:11.963467Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:08:06.242838Z
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:07:57.468278Z
