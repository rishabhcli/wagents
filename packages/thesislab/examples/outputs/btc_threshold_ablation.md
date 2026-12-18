# ThesisLab research dossier

**Status:** `PARTIAL` · **Question:** Ablation: the same BTC question with the prediction-market family removed. How much does the range widen and does the paper position survive?
**Hypothesis:** Short-horizon BTC volatility makes the market's implied probability for a near-the-money strike roughly fair after fees.

## Forecast
**P(target resolves YES): 45.3% – 59.4% (median 52.7%, 90% interval)** — interval width 14.0%, within the acceptable width.
Model-averaging alternative (linear pool): 45.4% – 59.2% (median 52.5%, 90% interval).
Method: Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; 20000 seeded Monte Carlo draws (seed 429749821).

## Paper decision
**No position.** edge_after_costs: best conservative edge -0.0711 vs required 0.03; demonstrated_skill: no non-market estimator beats the base rate out of sample; ThesisLab does not trade against a market on unproven models: market_model BSS -0.081

| Check | Passed | Detail |
| --- | --- | --- |
| interval_width | yes | width 0.140 vs acceptable 0.300 |
| decision_deadline | yes | as_of 2026-12-18T10:46:42+00:00 vs deadline 2026-12-18T21:30:00+00:00 |
| same_event | yes | strike, comparator, close time and rules text match the target |
| market_open | yes | closes 2026-12-18T22:00:00+00:00 |
| edge_after_costs | **no** | best conservative edge -0.0711 vs required 0.03 |
| demonstrated_skill | **no** | no non-market estimator beats the base rate out of sample; ThesisLab does not trade against a market on unproven models: market_model BSS -0.081 |

## Analyst summary (model-written, every number checked against computed facts)
This dossier evaluates whether BTC/USD will exceed $44,500 by Dec 18, 2026 (Kalshi KXBTCD-26DEC1817-T44499.99), with the prediction-market family disabled. The model estimates the probability at 52.7% (90% range: 45.3%–59.4%), versus the market mid of 55.5%. The best conservative edge is −7.1% (NO side), well below the 3% threshold required. Walk-forward testing shows the market model underperforms the base rate (Brier skill −8.1%). No non-market estimator demonstrates out-of-sample skill. Decision: no position. The 14.0% probability width is within the 30% acceptable threshold, so uncertainty is manageable, but insufficient edge and unproven skill preclude a trade.

The root node encompasses all simulated states. The median probability of BTC exceeding $44,500 is 52.7%, with a 90% credible interval of 45.3% to 59.4% (width 14.0%). This is derived from two active families: the market model (weight 62.6%) and historical analogues (weight 37.4%). The range sits below and straddles the market mid of 55.5%, indicating no exploitable gap after costs.

The low market-model branch (probability ~33.3%) represents scenarios where the drift or vol input is unfavorable. The median probability drops to 48.5% (range 43.0%–52.6%), placing BTC more likely below the $44,500 strike. Even in this bearish branch, the edge versus market pricing does not clear the cost hurdle.

The base market-model branch (probability ~33.3%) uses central parameter estimates. The median is 52.6% (range 49.5%–55.7%), closely aligned with the market mid of 55.5%. This confirms the model and the market largely agree under base conditions.

The high market-model branch (probability ~33.3%) reflects favorable drift scenarios. The median rises to 56.7% (range 53.3%–61.2%). Even in this optimistic case the probability overlaps the market's pricing, leaving no actionable YES-side edge after costs (YES cost is 58.7%).

The strongest challenge to our no-position conclusion would be evidence that the market is mispriced. Evidence E1 and E4 note that prediction markets exhibit persistent underconfidence (compression toward 50%) in political markets, but E4 clarifies this effect is not robust on Polymarket and pertains to political—not crypto—domains. Evidence E9 and E10 show prediction markets beat language models in forecasting accuracy via superior sorting, suggesting the market mid of 55.5% is a strong baseline. E5–E7 highlight extreme crypto volatility and the value of probabilistic frameworks, but these are descriptive and do not directionally favor a position. The walk-forward test shows the market model's Brier skill score is −8.1% versus the expanding-window base rate (Brier 0.262 vs 0.243 over 150 cases), meaning our non-market estimators have not demonstrated positive out-of-sample skill. All 11 evidence items are graded C with neutral direction, providing no directional support.

Two specific invalidation conditions would change the view: (I1) if BTC spot rises above $44,739.15, the market model alone would match the market mid probability of 55.5%, potentially opening YES-side edge; (I2) if the Kalshi YES bid rises above 59.4% (our model upper bound), the model-market gap would invert and could signal a NO-side opportunity. More fundamentally, if the market model demonstrated positive out-of-sample skill (Brier skill score above zero rather than the current −8.1%), we would gain confidence to trade against the market price. A material narrowing of the bid-ask spread or reduction in fees (currently ~1.7¢ per contract) could also bring edge above the 3% threshold. Finally, any new directional evidence graded above C—such as on-chain flow data or macro catalysts—could shift the probability range outside the market's pricing band.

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

Ambiguities flagged: The observable proxy is Binance BTCUSDT, but resolution is based on CF Benchmarks BRTI — these can diverge due to exchange-specific liquidity, latency, and index methodology differences; The question text asks about an ablation removing the prediction-market family, but resolution is still tied to the Kalshi contract's CF Benchmarks price; the ablation framing introduces ambiguity about whether the question is about the BTC price level itself or the value of a trading position; 'Simple average of the sixty seconds' — exact timestamp alignment (are seconds 16:59:00–16:59:59 or 16:59:01–17:00:00?) is not fully specified beyond the rules text; The strike of 44,499.99 is far below current BTC prices (Dec 2026 context), which could make this a deep-in-the-money contract — the question's framing about 'near-the-money strike' may not match the actual strike level

Competing hypotheses: A scheduled macro release moves BTC beyond diffusion-implied ranges before 5 PM EST; (model-suggested) BTC price is already far above 44,499.99 by Dec 2026, making this contract virtually certain to resolve Yes regardless of intraday volatility; (model-suggested) A large-scale crypto exchange outage or liquidity event causes BRTI to diverge materially from Binance BTCUSDT, invalidating the proxy-based position assessment; (model-suggested) An extreme black-swan sell-off (regulatory action, major hack, stablecoin collapse) drives BTC below the strike within the trading day

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | used | 0.626 | 34.1% – 54.5% (median 44.0%, 90% interval) | spot 44414.9 vs strike 44500 over 12.0 h with annualised vol 0.683 | lognormal (GBM) with EWMA(0.94) volatility and 25%-shrunk momentum drift; parameter uncertainty sampled |
| macro_model | estimator | not_applicable | 0.000 | — | target is not a transformed macro print | — |
| prediction_market | estimator | disabled | 0.000 | — | removed by request (disabled_families) | — |
| historical_analogues | estimator | used | 0.374 | 65.0% – 69.8% (median 67.4%, 90% interval) | 673 of 998 historical windows met the condition (effective n 998.0) | Beta-Jeffreys posterior on the frequency of the same relative move over the same horizon (overlapping windows, effective n = n/steps) |
| funding_liquidity | adjustment | used | — | log LR -0.013 (range -0.030…-0.003) | current funding 0.000032 is z = 0.40 vs 100 historical prints; current funding 0.000013 is z = 0.12 vs 500 historical prints | log LR = ∓0.05 × clip(z_funding, ±3); positive funding (crowded longs) weighs on upside targets |
| physical_constraints | adjustment | not_applicable | — | — | physical family not allowed | — |
| literature | adjustment | unavailable | — | — | 11 evidence item(s) extracted but none graded above D with a direction | — |
| company_industry | adjustment | not_applicable | — | — | company family not allowed | — |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

### Data inputs and provenance
| Family | Input | Value | Unit | Provenance |
| --- | --- | --- | --- | --- |
| market_model | spot | 44,414.950000 | USDT | binance [FIXTURE] · https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=1000 · source ts 2026-12-18T09:59:59.999000Z · retrieved 2026-12-18T10:46:46.731131Z · fixture binance/klines_BTCUSDT_1h_1000.json |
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
| E1 | literature | C | neutral | descriptive / descriptive_statistics | Prediction market prices on Kalshi exhibit persistent underconfidence in political markets, where prices compress toward 50%, and this pattern replicates on Polymarket. | “The most robust pattern is persistent underconfidence in political markets, where prices compress toward 50\%; it replicates on Polymarket.” | Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets (2026) https://arxiv.org/abs/2602.19520v2 [abstract] |
| E2 | literature | C | neutral | descriptive / descriptive_statistics | Calibration of prediction market prices is conditional on event domain, time-to-resolution, and trade size. | “Calibration is therefore conditional: a price's meaning depends on what, when and how much is traded.” | Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets (2026) https://arxiv.org/abs/2602.19520v2 [abstract] |
| E3 | literature | C | neutral | descriptive / descriptive_statistics | A descriptive decomposition of cell-level logistic recalibration slopes explains 87.3% of in-sample variance on Kalshi and 71.5% out-of-sample. | “A descriptive decomposition of cell-level logistic recalibration slopes explains 87.3\% of in-sample variance on Kalshi (71.5\% out-of-sample).” | Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets (2026) https://arxiv.org/abs/2602.19520v2 [abstract] |
| E4 | literature | C | neutral | predictive_correlation / descriptive_statistics | Large political trades on Kalshi are associated with further price compression toward 50%, but this effect is not robust on Polymarket. | “Large political trades on Kalshi are associated with further compression, with a calibration-slope gap of roughly one-half that survives market- and event-clustered bootstraps but is not robust on Polymarket.” | Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets (2026) https://arxiv.org/abs/2602.19520v2 [abstract] |
| E5 | literature | C | neutral | descriptive / none | Cryptocurrency markets are characterized by extreme volatility, making probabilistic forecasting approaches superior to deterministic point forecasts for capturing the full spectrum of potential volatility outcomes. | “Cryptocurrency markets are characterized by extreme volatility, making accurate forecasts essential for effective risk management and informed trading strategies. Traditional deterministic (point) forecasting methods are inadequate for capturing the full spectrum of potential volatility outcomes, underscoring the importance of probabilistic approaches.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E6 | literature | C | neutral | predictive_correlation / machine_learning | The Quantile Estimation through Residual Simulation (QRS) method applied to linear base models on log-transformed realized volatility data consistently outperforms more sophisticated alternatives for Bitcoin volatility forecasting. | “Our empirical results for Bitcoin demonstrate that the Quantile Estimation through Residual Simulation (QRS) method, particularly when applied to linear base models operating on log-transformed realized volatility data, consistently outperforms more sophisticated alternatives.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E7 | literature | C | neutral | descriptive / machine_learning | Probabilistic stacking framework is robust for providing comprehensive insights into uncertainty and risk in cryptocurrency volatility forecasting. | “Additionally, we highlight the robustness of the probabilistic stacking framework, providing comprehensive insights into uncertainty and risk inherent in cryptocurrency volatility forecasting.” | Probabilistic Forecasting Cryptocurrencies Volatility: From Point to Quantile Forecasts (2025) https://arxiv.org/abs/2508.15922v1 [abstract] |
| E8 | literature | C | neutral | descriptive / machine_learning | The paper studies short-term prediction of Bitcoin/USD exchange price fluctuations using realized volatility data and order information from 2016-2017, evaluating statistical and machine learning approaches. | “In this paper, we study the ability to make the short-term prediction of the exchange price fluctuations towards the United States dollar for the Bitcoin market. We use the data of realized volatility collected from one of the largest Bitcoin digital trading offices in 2016 and 2017 as well as order information. Experiments are performed to evaluate a variety of statistical and machine learning approaches.” | Bitcoin Volatility Forecasting with a Glimpse into Buy and Sell Orders (2018) https://arxiv.org/abs/1802.04065v3 [abstract] |
| E9 | literature | C | neutral | descriptive / descriptive_statistics | Prediction markets beat every language model tested in forecasting accuracy, with the gap attributable to sorting (discrimination) rather than calibration. | “The market beats every model. The gap is in sorting, not calibration: the models separate likely from unlikely outcomes less well than the crowd does.” | Sorting, Not Calibration: A Price-Blind Comparison of Language Models and Prediction Markets (2026) https://arxiv.org/abs/2612.19068v1 [abstract] |
| E10 | literature | C | neutral | descriptive / descriptive_statistics | No combination of the language models, whether equal-weighted or learned, matches the market's forecasting performance. | “No combination of the models, equal-weighted or learned, matches the market.” | Sorting, Not Calibration: A Price-Blind Comparison of Language Models and Prediction Markets (2026) https://arxiv.org/abs/2612.19068v1 [abstract] |
| E11 | literature | C | neutral | descriptive / descriptive_statistics | The accuracy gap between markets and models narrows in deeper order books, though returns are no worse in thin markets. | “Returns are no worse in thin markets, though the accuracy gap narrows in deeper order books, clearly on one window and less robustly on another.” | Sorting, Not Calibration: A Price-Blind Comparison of Language Models and Prediction Markets (2026) https://arxiv.org/abs/2612.19068v1 [abstract] |

Interpretation (model, kept separate from the evidence):
- E1: The target is a Kalshi binary contract on Bitcoin price. The finding that calibration varies by domain on Kalshi means that the market price of this Bitcoin contract may not be a well-calibrated probability; systematic biases (possibly different from political markets) may exist for crypto contracts. This informs how to interpret the contract price but does not indicate a direction for Bitcoin price.
- E2: For the target Kalshi Bitcoin contract, this means its market price should not be naively read as a probability. Time-to-resolution and trade size effects could distort the implied probability, which is relevant for modeling the distribution of outcomes but does not indicate a directional effect on Bitcoin price.
- E3: The out-of-sample validation suggests that calibration patterns on Kalshi are partially stable and predictable, which is useful for anyone using Kalshi contract prices (including the target Bitcoin contract) as probability estimates. However, the gap between in-sample and out-of-sample fit suggests caution.
- E4: The trade-size effect on calibration is domain-specific (political) and not robust across platforms, limiting its direct applicability to interpreting the target Bitcoin price contract on Kalshi. It does highlight that trade-size-dependent biases may exist in Kalshi contracts generally.
- E5: The characterization of extreme volatility in crypto markets is relevant to modeling the distribution of Bitcoin price, which affects the probability of crossing any given threshold. However, it does not indicate a directional effect on whether BTC will be above or below $44,500.
- E6: This finding is relevant to modeling the volatility distribution of Bitcoin, which informs uncertainty around future price levels and thus the probability of crossing any threshold. It does not directly predict price direction.
- E7: The robustness of ensemble probabilistic methods for volatility forecasting is relevant to modeling BTC price uncertainty, but provides no directional information about price levels relative to the $44,500 threshold.
- E8: The paper is about Bitcoin volatility forecasting methodology, which is relevant to modeling the distribution of BTC prices. However, the abstract alone provides no directional evidence about whether BTC will be above ~$44,500 in December 2026. The methods studied could inform how to model short-term BTC price uncertainty but the historical sample is distant from the target date.
- E9: The document benchmarks LLMs against prediction markets including Kalshi, which is the resolution source for the target. It suggests that Kalshi market prices are superior forecasts relative to LLM outputs, informing how one might model or trust the probability implied by the Kalshi contract price for this Bitcoin threshold question.
- E10: Even model ensembles cannot replicate market-level accuracy, reinforcing that the Kalshi contract price itself is likely a better estimator of the probability that BTC exceeds the threshold than any LLM-based forecast.
- E11: For the specific Kalshi Bitcoin contract in question, market liquidity/depth may affect how informative the contract price is about the true probability. In deeper markets, the crowd's informational advantage over models is clearer.

**Strongest opposing evidence:** funding_liquidity, market_model

## Scenario tree
- **S1 all simulated states** — branch probability 100.0%; P(event) 45.3% – 59.4% (median 52.7%, 90% interval); condition: unconditional posterior
  - **S1.1 low market model** — branch probability 33.3%; P(event) 43.0% – 52.6% (median 48.5%, 90% interval); condition: market_model draw in its lowest tercile
  - **S1.2 base market model** — branch probability 33.3%; P(event) 49.5% – 55.7% (median 52.6%, 90% interval); condition: market_model draw in its middle tercile
  - **S1.3 high market model** — branch probability 33.3%; P(event) 53.3% – 61.2% (median 56.7%, 90% interval); condition: market_model draw in its highest tercile

## Ablation (remove one family at a time)
| Removed | Median | Interval | Width | Δ width | Decision | Changed |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | 67.0% | 64.5%–69.6% | 5.0% | -9.0% | no_position | no |
| historical_analogues | 43.5% | 33.8%–54.4% | 20.6% | +6.6% | no_position | no |
| funding_liquidity | 53.2% | 45.8%–59.7% | 13.9% | -0.1% | no_position | no |

## Sensitivity
| Parameter | Change | Median | Interval |
| --- | --- | --- | --- |
| weight[market_model] | ×0.5 | 56.9% | 50.8%–61.9% |
| weight[market_model] | ×2 | 49.3% | 40.7%–57.2% |
| weight[historical_analogues] | ×0.5 | 49.3% | 40.7%–57.2% |
| weight[historical_analogues] | ×2 | 56.9% | 50.8%–61.9% |
| log_lr[funding_liquidity] | ×0 | 53.2% | 45.8%–59.7% |
| log_lr[funding_liquidity] | ×2 | 52.4% | 44.9%–58.9% |
| market_model volatility | ×0.75 | 51.7% | 44.2%–58.3% |
| market_model volatility | ×1.25 | 53.4% | 46.0%–59.8% |

## Market vs model
| Field | Value |
| --- | --- |
| Market | kalshi `KXBTCD-26DEC1817-T44499.99` — Bitcoin price on Dec 18, 2026? |
| Same event as the target | yes — strike, comparator, close time and rules text match the target |
| YES bid / ask / mid / last | 0.5500 / 0.5600 / 0.5550 / 0.5000 |
| Depth at best ask | 252.00 |
| Model lower / median / upper | 0.4534 / 0.5274 / 0.5937 |
| Fees per contract (YES / NO) | 0.0172 / 0.0173 |
| Slippage | 0.0100 |
| All-in cost YES / NO | 0.5872 / 0.4773 |
| Conservative edge YES / NO | -0.1338 / -0.0711 |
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
- **A6** (extracted, arxiv:2602.19520v2): Calibration patterns measured on historical data generalize to future contracts
- **A7** (extracted, arxiv:2602.19520v2): Logistic recalibration framework is an appropriate measure of calibration
- **A8** (extracted, arxiv:2602.19520v2): Cell-level logistic recalibration is a valid decomposition framework
- **A9** (extracted, arxiv:2602.19520v2): Logistic recalibration slope is the appropriate measure of miscalibration
- **A10** (extracted, arxiv:2602.19520v2): Trade size is a meaningful covariate for calibration
- **A11** (extracted, arxiv:2602.19520v2): Political market dynamics may generalize to other domains
- **A12** (extracted, arxiv:2508.15922v1): Log-transformation of realized volatility improves quantile estimation
- **A13** (extracted, arxiv:2508.15922v1): Linear base models are sufficient for capturing volatility dynamics
- **A14** (extracted, arxiv:1802.04065v3): Short-term price fluctuation patterns from 2016-2017 data may generalize to future periods
- **A15** (extracted, arxiv:2612.19068v1): Models never see a price or order book
- **A16** (extracted, arxiv:2612.19068v1): Most rows carry no news, so models work with less information than the market
- **A17** (extracted, arxiv:2612.19068v1): Ensemble methods tested include equal-weighted and learned combinations
- **A18** (extracted, arxiv:2612.19068v1): Depth of order book is a meaningful proxy for market informativeness

## Limitations
- 5 document(s) had metadata only (no abstract or text) and were not used as evidence: Modeling and Forecasting Realized Volatility; Edgeworth Expansions for Realized Volatility and Related Estimators; Unruly by Design: Fee Volatility and Strategic Attacks in Bitcoin Mining
- funding venues skipped: 1024ex BTC-USDC: funding history too short

## Invalidation conditions
| Id | Condition | Metric | Rule | Current |
| --- | --- | --- | --- | --- |
| I1 | Spot crosses the level at which the market model alone matches the market mid probability (0.555). | BTCUSDT price | > 44,739.1472 | 44,414.9500 |
| I2 | Market YES ask falls below the model's lower bound minus costs, or YES bid rises above the upper bound: the model–market gap that motivates the view has changed sign. | kalshi KXBTCD-26DEC1817-T44499.99 yes_bid | > 0.5937 | 0.5500 |

## Monitoring triggers
| Id | Trigger | Source | Condition | Action |
| --- | --- | --- | --- | --- |
| T1 | Re-run when the decision market quote moves materially. | kalshi KXBTCD-26DEC1817-T44499.99 | \|Δ mid\| ≥ 0.05 since this dossier | re-run ThesisLab; re-check edge after costs |
| T2 | Decision deadline approaching. | clock | ≤ 24 h | final re-run before the deadline |

## Forecast record (score later with `thesislab score`)
| Field | Value |
| --- | --- |
| Forecast id | `tl-4de05df282d0b8308409` |
| Issued / resolves | 2026-12-18T10:46:42Z → 2026-12-18T22:00:00Z |
| Range / scoring probability | 45.3%–59.4% / 0.5274 |
| Market probability at issue | 0.5550 |
| Model version / evidence hash | thesislab-model-2026.12.18 / `d4bcf439b754e297…` |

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
- Request `the-090525361f994a6c969c` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T10:46:42Z · started 2026-12-18T10:57:23.452617Z · 48 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=6)
- Code `7067ba3555ae-dirty` · config `856835e37f6d0fbd` · input sha256 `199d763dc37530d9…`
- Simulation seed `429749821`
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:47:54.468025Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:47:31.676920Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:47:36.049760Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:47:28.073616Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:47:30.634764Z
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:47:19.766736Z
