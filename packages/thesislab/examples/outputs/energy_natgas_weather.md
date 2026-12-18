# ThesisLab research dossier

**Status:** `PARTIAL` · **Question:** Will colder-than-normal weather and storage conditions push the Henry Hub natural gas spot price above $3.50/MMBtu on December 31, 2026, and does the related Kalshi weekly natural gas contract offer a tradable edge?
**Hypothesis:** A heating-demand shock over the next two weeks tightens storage enough to lift Henry Hub spot above $3.50/MMBtu by year end.

## Forecast
**P(target resolves YES): 16.9% – 44.8% (median 28.9%, 90% interval)** — interval width 27.9%, within the acceptable width.
Model-averaging alternative (linear pool): 17.6% – 44.6% (median 29.1%, 90% interval).
Method: Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; 20000 seeded Monte Carlo draws (seed 3636159153).

## Paper decision
**No position.** same_event: market closes 2026-12-18T22:00:00+00:00 vs target resolution 2026-12-31T23:00:00+00:00; market strike 3.499 ≠ target threshold 3.5; The Kalshi market resolves on December 18, 2026 at 5:00 PM EST, whereas the target resolves on December 31, 2026—a 13-day difference.; The Kalshi market uses the Pyth NATGAS feed as its settlement source, whereas the target uses the EIA Henry Hub spot price series NG.RNGWHHD.D.; The Kalshi threshold is 3.499 USD/MMBtu (strictly above), whereas the target threshold is 3.50 USD/MMBtu—a minor but nonzero difference.; demonstrated_skill: no non-market estimator beats the base rate out of sample; ThesisLab does not trade against a market on unproven models: market_model BSS -0.341

| Check | Passed | Detail |
| --- | --- | --- |
| interval_width | yes | width 0.279 vs acceptable 0.350 |
| decision_deadline | yes | as_of 2026-12-18T10:46:42+00:00 vs deadline 2026-12-18T21:00:00+00:00 |
| same_event | **no** | market closes 2026-12-18T22:00:00+00:00 vs target resolution 2026-12-31T23:00:00+00:00; market strike 3.499 ≠ target threshold 3.5; The Kalshi market resolves on December 18, 2026 at 5:00 PM EST, whereas the target resolves on December 31, 2026—a 13-day difference.; The Kalshi market uses the Pyth NATGAS feed as its settlement source, whereas the target uses the EIA Henry Hub spot price series NG.RNGWHHD.D.; The Kalshi threshold is 3.499 USD/MMBtu (strictly above), whereas the target threshold is 3.50 USD/MMBtu—a minor but nonzero difference. |
| market_open | yes | closes 2026-12-18T22:00:00+00:00 |
| edge_after_costs | yes | best conservative edge 0.1483 vs required 0.03 |
| demonstrated_skill | **no** | no non-market estimator beats the base rate out of sample; ThesisLab does not trade against a market on unproven models: market_model BSS -0.341 |

## Analyst summary (model-written, every number checked against computed facts)
The probability that the EIA Henry Hub spot price exceeds $3.50/MMBtu on December 31, 2026 is estimated at roughly 17%–45% (median ~29%). The spot price currently sits at $3.29 with annualised volatility of ~1.24 and only ~407 hours to resolution. Historical analogues (72 of 187 windows met the condition) anchor the estimate at ~38%, while the market model yields ~41%. Physical constraints are bearish: heating-degree-day anomaly is −25% and storage is +6.2% above the five-year average (E10, E11). The Kalshi contract (mid $0.005) is not the same event—it resolves 13 days earlier, uses a different feed, and a slightly different strike. No position is recommended because no non-market model beats the base rate out of sample.

The root node encompasses all simulated states and produces a 90% credible interval of 16.9%–44.8% (median 28.95%). This blends the historical-analogues family (weight 0.611) and the market model (weight 0.389), adjusted by physical-constraints and company/industry log-likelihood ratios.

The low historical-analogues branch (one-third weight) reflects periods where fewer analogous windows breached the threshold. The probability range narrows to 14.3%–28.6% (median ~21.6%), representing a scenario where current bearish fundamentals—warm weather (E9, E11) and above-average storage (E10)—persist through year-end.

The base historical-analogues branch (one-third weight) uses the central estimate from 72/187 historical windows meeting the condition. The range is 23.0%–36.0% (median ~29.0%), reflecting a continuation of mixed signals: some cold-weather support (E11, E12) offset by storage overhang (E10).

The high historical-analogues branch (one-third weight) represents scenarios where colder weather materialises more forcefully. The range widens to 29.3%–49.7% (median ~37.8%). This aligns with evidence E11 (colder forecasts providing upward support) and E12 (signs of recovery and demand growth in the heating season).

The strongest opposing evidence comes from current physical conditions and near-term market dynamics. Evidence E9 notes a sell-off driven by abundant supplies and warm temperatures. Evidence E10 highlights above-normal U.S. storage levels weighing on prices (+6.2% above the five-year average per the physical-constraints family). The HDD anomaly stands at −25%, indicating significantly warmer-than-normal conditions that suppress heating demand. Additionally, the walk-forward test shows the market model has a Brier skill score of −0.341 over 150 cases, meaning it underperforms a simple expanding-window base rate—providing no demonstrated forecasting edge.

Three specific observations (invalidation conditions) would materially change the view: (I3) If the weighted NOAA heating-degree-day anomaly flips from the current −25% to above 0%, signalling a genuine cold snap that would boost demand and tighten supply. (I2) If the Kalshi YES bid rises above ~0.448, indicating the market is pricing the event much higher than our model upper bound and the model-market gap has reversed. (I1) If the spot price drops below ~$1.76, the market model alone would match the near-zero market mid. More broadly, a substantial drawdown in storage inventories below the five-year average or a sustained cold front through late December would shift the probability range materially upward.

## Target definition
| Field | Value |
| --- | --- |
| Resolution definition | EIA Henry Hub natural gas daily spot price (series NG.RNGWHHD.D) for December 31, 2026 is above 3.50 USD/MMBtu. |
| Observable | eia `NG.RNGWHHD.D` (level, daily) |
| Comparator / threshold | > 3.500000 USD/MMBtu |
| Effective threshold (after reported rounding) | 3.500000 |
| Resolution time / source | 2026-12-31T23:00:00Z · EIA Henry Hub Natural Gas Spot Price, daily (NG.RNGWHHD.D) |
| Horizon | 324.2 h |
| Fields proposed by the model (code-verified) | none |

Ambiguities flagged: December 31 may be a holiday or non-trading day; EIA may not publish a spot price for that date, raising the question of whether the most recent available price is used instead.; The question conflates two separate resolution mechanisms: (1) EIA Henry Hub spot price on Dec 31 and (2) the Kalshi weekly contract which settles on Dec 18 via Pyth NATGAS feed—these are different dates, sources, and thresholds.; The question asks whether weather and storage 'push' the price above $3.50, implying a causal attribution that is not directly resolvable from price data alone.; The EIA series NG.RNGWHHD.D reports a daily spot price, but the exact time-of-day cutoff for that price is not specified in the input.

Competing hypotheses: Storage 6% above the five-year average absorbs the weather shock without a price response; LNG feedgas and production changes dominate weather over a two-week window; (model-suggested) Mild or near-normal weather materializes, removing the heating-demand shock entirely; (model-suggested) Year-end trading thin liquidity and position squaring cause price moves unrelated to fundamentals

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | used | 0.389 | 29.6% – 53.4% (median 41.0%, 90% interval) | spot 3.29 vs strike 3.5 over 407.0 h with annualised vol 1.240 | lognormal (GBM) with EWMA(0.94) volatility and 25%-shrunk momentum drift; parameter uncertainty sampled |
| macro_model | estimator | not_applicable | 0.000 | — | target is not a transformed macro print | — |
| prediction_market | estimator | unavailable | 0.000 | — | supplied market(s) resolve at a different time than the target, so their prices are not estimates of this event (kept as context only): kalshi KXNATGASW-26DEC1817-T3.499 closes 2026-12-18T22:00:00+00:00 | — |
| historical_analogues | estimator | used | 0.611 | 18.3% – 63.5% (median 38.4%, 90% interval) | 72 of 187 historical windows met the condition (effective n 11.0) | Beta-Jeffreys posterior on the frequency of the same relative move over the same horizon (overlapping windows, effective n = n/steps) restricted to the same calendar months |
| funding_liquidity | adjustment | not_applicable | — | — | no perpetual venues supplied | — |
| physical_constraints | adjustment | used | — | log LR -0.406 (range -0.608…-0.203) | HDD anomaly -25.0%; storage vs 5-yr avg +6.2% | log LR = 0.25·(HDD anomaly/10%) − 0.2·(storage surplus/5%), capped at ±ln 1.5; range 0.5×–1.5× of the point effect (judgmental coefficients, no walk-forward) |
| literature | adjustment | unavailable | — | — | 8 evidence item(s) extracted but none graded above D with a direction | — |
| company_industry | adjustment | used | — | log LR -0.064 (range -0.096…-0.032) | 4 directional evidence item(s) from E9, E10, E11, E12 | Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5 |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

### Data inputs and provenance
| Family | Input | Value | Unit | Provenance |
| --- | --- | --- | --- | --- |
| market_model | spot | 3.290000 | USD/MMBtu | eia [FIXTURE] · https://api.eia.gov/v2/seriesid/NG.RNGWHHD.D?api_key=[REDACTED]&length=2500 · source ts 2026-12-15T00:00:00Z · retrieved 2026-12-18T10:46:49.827699Z · fixture eia/series_NG.RNGWHHD.D_len=2500.json |
| historical_analogues | history_points | 2,499.000000 | observations | eia [FIXTURE] · https://api.eia.gov/v2/seriesid/NG.RNGWHHD.D?api_key=[REDACTED]&length=2500 · source ts 2026-12-15T00:00:00Z · retrieved 2026-12-18T10:46:49.827699Z · fixture eia/series_NG.RNGWHHD.D_len=2500.json |
| physical_constraints | New York HDD 2026-12-18→2026-12-23 (forecast) | 123.500000 | °F-days | noaa [FIXTURE] · https://api.weather.gov/gridpoints/OKX/34,45/forecast · retrieved 2026-12-18T10:46:49.515927Z · fixture noaa/forecast_40.7789_-73.9692.json |
| physical_constraints | New York normal HDD (1991-2020, same days) | 163.500000 | °F-days | ncei [FIXTURE] · https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00094728&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json · retrieved 2026-12-18T10:46:49.844523Z · fixture ncei/normals-daily_USW00094728.json |
| physical_constraints | Chicago HDD 2026-12-18→2026-12-24 (forecast) | 187.000000 | °F-days | noaa [FIXTURE] · https://api.weather.gov/gridpoints/LOT/66,77/forecast · retrieved 2026-12-18T10:46:49.520719Z · fixture noaa/forecast_41.9786_-87.9048.json |
| physical_constraints | Chicago normal HDD (1991-2020, same days) | 251.400000 | °F-days | ncei [FIXTURE] · https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00094846&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json · retrieved 2026-12-18T10:46:49.772564Z · fixture ncei/normals-daily_USW00094846.json |
| physical_constraints | Philadelphia HDD 2026-12-18→2026-12-23 (forecast) | 123.000000 | °F-days | noaa [FIXTURE] · https://api.weather.gov/gridpoints/PHI/48,75/forecast · retrieved 2026-12-18T10:46:49.722079Z · fixture noaa/forecast_39.8733_-75.2268.json |
| physical_constraints | Philadelphia normal HDD (1991-2020, same days) | 165.600000 | °F-days | ncei [FIXTURE] · https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00013739&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json · retrieved 2026-12-18T10:46:50.087035Z · fixture ncei/normals-daily_USW00013739.json |
| physical_constraints | Boston HDD 2026-12-18→2026-12-23 (forecast) | 140.000000 | °F-days | noaa [FIXTURE] · https://api.weather.gov/gridpoints/BOX/73,101/forecast · retrieved 2026-12-18T10:46:49.987590Z · fixture noaa/forecast_42.3606_-71.0097.json |
| physical_constraints | Boston normal HDD (1991-2020, same days) | 183.300000 | °F-days | ncei [FIXTURE] · https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00014739&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json · retrieved 2026-12-18T10:46:50.049674Z · fixture ncei/normals-daily_USW00014739.json |
| physical_constraints | working gas in storage (lower 48) | 3,756.000000 | Bcf | eia [FIXTURE] · https://ir.eia.gov/ngs/wngsr.json · source ts 2026-12-11T00:00:00Z · retrieved 2026-12-18T10:46:49.573498Z · fixture eia/storage_weekly_lower48.json |
| physical_constraints | 5-year average for the same week | 3,537.000000 | Bcf | eia [FIXTURE] · https://ir.eia.gov/ngs/wngsr.json · source ts 2026-12-11T00:00:00Z · retrieved 2026-12-18T10:46:49.573498Z · fixture eia/storage_weekly_lower48.json |

## Walk-forward evaluation
| Family | Cases | Window | Brier | Log loss | Baseline | Baseline Brier | Brier skill | Positives |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| market_model | 150 | 2026-04-22 → 2026-11-19 (daily, horizon 17 step(s)) | 0.3078 | 0.8121 | expanding-window base rate | 0.2295 | -0.341 | 53 |

## Evidence table
| Id | Family | Grade | Direction | Type | Claim (model extraction) | Verified passage | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | literature | C | neutral | descriptive / descriptive_statistics | Natural gas prices exhibit high volatility and potentially contain 'roughness' (fractal-like irregular behavior), which is relevant for modeling the distribution and tails of price dynamics. | “Natural gas prices are in general quite volatile and potentially contain "roughness".” | Stochastic Path-Dependent Volatility Models for Price-Storage Dynamics in Natural Gas Markets and Discrete-Time Swing Option Pricing (2024) https://arxiv.org/abs/2406.16400v2 [full_text] |
| E2 | literature | B | neutral | causal / time_series_econometric | Underground natural gas storage levels have a significant impact on price dynamics, with spot prices more responsive to fundamentals when storage is low. | “They concluded that spot prices were more responsive to economic fundamentals when storage was low, and that the level of underground natural gas storage had a significant impact on the relationship between spot and future prices.” | Stochastic Path-Dependent Volatility Models for Price-Storage Dynamics in Natural Gas Markets and Discrete-Time Swing Option Pricing (2024) https://arxiv.org/abs/2406.16400v2 [full_text] |
| E3 | literature | C | neutral | descriptive / structural_model | The proposed stochastic path-dependent volatility model incorporates mean-reversion in log-prices and path-dependent volatility driven by storage dynamics, capturing price-storage interplay in natural gas markets. | “A possible mean-reverting behaviour is embedded into the log-price if λ > 0.” | Stochastic Path-Dependent Volatility Models for Price-Storage Dynamics in Natural Gas Markets and Discrete-Time Swing Option Pricing (2024) https://arxiv.org/abs/2406.16400v2 [full_text] |
| E4 | literature | C | neutral | descriptive / descriptive_statistics | U.S. natural gas prices have been on an upward trend with crude oil prices but with considerably independent movements, and the relationship is conditioned by weather, seasonality, storage, and Gulf of Mexico production shut-ins. | “U.S. natural gas prices have been on an upward trend with crude oil prices but with considerably independent movements. Natural gas analysts generally rely on weather and inventories as main drivers of natural gas prices.” | Stochastic Path-Dependent Volatility Models for Price-Storage Dynamics in Natural Gas Markets and Discrete-Time Swing Option Pricing (2024) https://arxiv.org/abs/2406.16400v2 [full_text] |
| E5 | literature | C | neutral | descriptive / descriptive_statistics | Natural gas price first differences exhibit very heavy tails (tail index τ ≈ 2.26 for Day-Ahead, 2.86 for Month-Ahead), indicating that the second moment hardly exists and standard least-squares methods are unreliable. | “The tail-index estimate of the Day-Ahead time series is particularly low, with a value merely larger than 2. This indicates that the second moment hardly exists. Therefore standard least-squares methods likely lead to unreliable results due to the considerable inﬂuence of particular observations.” | Distributional Modeling and Forecasting of Natural Gas Prices (2020) https://arxiv.org/abs/2010.06227v2 [full_text] |
| E6 | literature | B | neutral | predictive_correlation / time_series_econometric | The proposed state-space models with skewed heavy-tailed distributions achieve a 13% (Day-Ahead) and 9% (Month-Ahead) reduction in out-of-sample CRPS compared to the best benchmark, mainly due to adequate modeling of volatility and heavy tails. | “The proposed Day-Ahead (Month-Ahead) model leads to a 13% (9%) reduction in out-of-sample continuous ranked probability score (CRPS) compared to the best performing benchmark model, mainly due to adequate modeling of the volatility and heavy tails.” | Distributional Modeling and Forecasting of Natural Gas Prices (2020) https://arxiv.org/abs/2010.06227v2 [full_text] |
| E7 | literature | C | neutral | descriptive / descriptive_statistics | Both Day-Ahead and Month-Ahead natural gas price series exhibit conditional heteroscedasticity, asymmetric behavior in differences, and volatility clustering. | “Extensive descriptive data analysis shows that both time series feature heavy tails, conditional heteroscedasticity, and show asymmetric behavior in their diﬀerences.” | Distributional Modeling and Forecasting of Natural Gas Prices (2020) https://arxiv.org/abs/2010.06227v2 [full_text] |
| E8 | literature | D | neutral | descriptive / time_series_econometric | Fundamental factors like demand, supply, and weather have become increasingly important determinants of natural gas prices, while the impact of oil has declined from 2001 to 2018. | _not verified — not presented as sourced fact_ | Distributional Modeling and Forecasting of Natural Gas Prices (2020) https://arxiv.org/abs/2010.06227v2 [full_text] |
| E9 | company_industry | C | opposes | descriptive / none | Natural gas prices are experiencing a sell-off driven by abundant supplies and warm temperatures, which pressures prices downward. | “Nat-Gas Prices Plummet on Abundant Supplies and Warm US Temps (Barchart.com, 2026-12-17)” | Industry news headlines for "US natural gas prices cold weather storage December 2026" (8 articles) (2026) https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb [summary] |
| E10 | company_industry | C | opposes | descriptive / none | Above-normal US storage levels are weighing on natural gas prices, creating a storage overhang. | “Above-Normal US Storage Weighs on Nat-Gas Prices (Barchart.com, 2026-12-16)” | Industry news headlines for "US natural gas prices cold weather storage December 2026" (8 articles) (2026) https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb [summary] |
| E11 | company_industry | C | supports | descriptive / none | Colder US weather forecasts are providing some upward support to natural gas prices. | “Colder US Weather Forecasts Boost Nat-Gas Prices (Barchart.com, 2026-12-17)” | Industry news headlines for "US natural gas prices cold weather storage December 2026" (8 articles) (2026) https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb [summary] |
| E12 | company_industry | C | supports | descriptive / none | Natural gas futures are showing signs of recovery despite the bearish storage overhang, and both supply and demand growth are forecast for the winter heating season. | “Despite Storage Overhang, Natural Gas Futures Show Signs of Life (Natural Gas Intelligence, 2026-12-17)” | Industry news headlines for "US natural gas prices cold weather storage December 2026" (8 articles) (2026) https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb [summary] |

Interpretation (model, kept separate from the evidence):
- E1: High volatility and roughness in natural gas prices implies wide distributional tails, meaning the probability of being above or below a given threshold like $3.50 is subject to substantial uncertainty. This informs distributional modeling but does not indicate a directional effect.
- E2: Storage levels are a key driver of natural gas price dynamics. When storage is low, prices tend to be more sensitive to supply/demand fundamentals, which could push prices higher. This identifies a mechanism relevant to whether Henry Hub exceeds $3.50 but does not predict a specific direction for end-2026.
- E3: Mean-reversion in log-prices suggests prices tend to revert toward a long-run level, which is relevant for modeling the probability of exceeding a threshold at a future date. However, the paper does not estimate or report what that mean-reversion level is for Henry Hub.
- E4: This identifies the key fundamental drivers (oil prices, weather, storage, seasonality) of U.S. natural gas prices. These drivers determine whether Henry Hub will be above $3.50 at end-2026, but the paper provides no forecasts of these drivers.
- E5: Heavy-tailed distributions in natural gas prices imply that extreme price movements are more likely than a normal distribution would suggest, which is relevant for modeling the probability of exceeding a specific threshold like $3.50/MMBtu.
- E6: Demonstrates that probabilistic models capturing volatility clustering and heavy tails significantly improve natural gas price forecasting, which is relevant methodology for assessing the probability distribution of future gas prices at any threshold.
- E7: Volatility clustering and asymmetric effects are important distributional features to account for when modeling the probability that gas prices exceed a given threshold at a future date.
- E8: Suggests that for forecasting whether Henry Hub gas exceeds $3.50/MMBtu in Dec 2026, fundamental supply-demand factors and weather are more important drivers than oil price co-movement.
- E9: Plummeting prices due to abundant supplies and warm temperatures suggest downward pressure on Henry Hub prices, reducing the probability of exceeding $3.50/MMBtu by Dec 31.
- E10: A storage overhang implies bearish supply fundamentals, which would tend to keep prices suppressed and reduce the likelihood of Henry Hub exceeding $3.50/MMBtu.
- E11: Colder weather forecasts could increase heating demand and push prices higher, supporting the possibility of reaching $3.50/MMBtu, but conflicting headlines suggest the effect may be limited.
- E12: Signs of life in futures and forecast demand growth offer some bullish counterbalance, but the persistent storage overhang theme across multiple headlines suggests bearish fundamentals dominate.

**Strongest opposing evidence:** E11, E12

## Scenario tree
- **S1 all simulated states** — branch probability 100.0%; P(event) 16.9% – 44.8% (median 28.9%, 90% interval); condition: unconditional posterior
  - **S1.1 low historical analogues** — branch probability 33.3%; P(event) 14.3% – 28.5% (median 21.6%, 90% interval); condition: historical_analogues draw in its lowest tercile
  - **S1.2 base historical analogues** — branch probability 33.3%; P(event) 23.0% – 36.0% (median 28.9%, 90% interval); condition: historical_analogues draw in its middle tercile
  - **S1.3 high historical analogues** — branch probability 33.3%; P(event) 29.3% – 49.7% (median 37.8%, 90% interval); condition: historical_analogues draw in its highest tercile

## Ablation (remove one family at a time)
| Removed | Median | Interval | Width | Δ width | Decision | Changed |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | 27.8% | 12.1%–52.2% | 40.2% | +12.3% | no_position | no |
| historical_analogues | 30.2% | 20.2%–42.6% | 22.3% | -5.5% | no_position | no |
| physical_constraints | 38.1% | 23.8%–54.2% | 30.5% | +2.6% | no_position | no |
| company_industry | 30.4% | 17.8%–46.4% | 28.6% | +0.7% | no_position | no |

## Sensitivity
| Parameter | Change | Median | Interval |
| --- | --- | --- | --- |
| weight[market_model] | ×0.5 | 28.8% | 15.0%–47.6% |
| weight[market_model] | ×2 | 29.4% | 18.8%–42.5% |
| weight[historical_analogues] | ×0.5 | 29.4% | 18.8%–42.5% |
| weight[historical_analogues] | ×2 | 28.8% | 15.0%–47.6% |
| log_lr[physical_constraints] | ×0 | 38.1% | 23.8%–54.2% |
| log_lr[physical_constraints] | ×2 | 21.3% | 11.1%–36.7% |
| log_lr[company_industry] | ×0 | 30.4% | 17.8%–46.4% |
| log_lr[company_industry] | ×2 | 27.8% | 16.0%–43.1% |
| market_model volatility | ×0.75 | 29.1% | 16.9%–44.9% |
| market_model volatility | ×1.25 | 28.9% | 16.8%–44.6% |

## Market vs model
| Field | Value |
| --- | --- |
| Market | kalshi `KXNATGASW-26DEC1817-T3.499` — Will the natural gas close price be above 3.499 USD/MMBtu on December 18, 2026 at 5:00 PM EST? |
| Same event as the target | **no** — market closes 2026-12-18T22:00:00+00:00 vs target resolution 2026-12-31T23:00:00+00:00; market strike 3.499 ≠ target threshold 3.5; The Kalshi market resolves on December 18, 2026 at 5:00 PM EST, whereas the target resolves on December 31, 2026—a 13-day difference.; The Kalshi market uses the Pyth NATGAS feed as its settlement source, whereas the target uses the EIA Henry Hub spot price series NG.RNGWHHD.D.; The Kalshi threshold is 3.499 USD/MMBtu (strictly above), whereas the target threshold is 3.50 USD/MMBtu—a minor but nonzero difference. |
| YES bid / ask / mid / last | 0.0000 / 0.0100 / 0.0050 / 0.0100 |
| Depth at best ask | 200.00 |
| Model lower / median / upper | 0.1690 / 0.2895 / 0.4476 |
| Fees per contract (YES / NO) | 0.0007 / 0.0000 |
| Slippage | 0.0100 |
| All-in cost YES / NO | 0.0207 / n/a |
| Conservative edge YES / NO | +0.1483 / n/a |
| Quote provenance | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXNATGASW-26DEC1817-T3.499 · KXNATGASW-26DEC1817-T3.499 · source ts 2026-12-11T22:00:02.632802Z · retrieved 2026-12-18T10:46:49.504145Z · fixture kalshi/market_KXNATGASW-26DEC1817-T3.499.json |

Settlement terms: _If the close price of the 1-minute candlestick for natural gas on December 18, 2026 at 5:00 PM EST is above 3.499 USD/MMBtu, then the market resolves to Yes. The settlement value is rounded to the nearest 3 decimal places. When confirming the settlement value, note the close price for the 1-minute candlestick at a given time is the price at the end of the immediately preceding one-minute interval. For example, the candlestick timestamped 4:59 PM reflects trading during 4:59:00 PM to 4:59:59 PM and closes at 5:00:00 PM. If no data is published by the specified source agency for the specified ti_

## Equations
| Id | Kind | Expression | Meaning | Citation | Passage verified |
| --- | --- | --- | --- | --- | --- |
| M1 | model | `logit P = Σᵢ wᵢ·logit pᵢ + Σⱼ ℓⱼ` | posterior log-odds: weighted log pool of estimator families plus log likelihood ratios of adjustment families | — | — |
| M2 | model | `wᵢ ∝ w₀ᵢ·clip(1 + BSSᵢ, 0.25, 2), w ~ Dirichlet(60·w)` | weights from declared base weights and walk-forward Brier skill, with weight uncertainty | — | — |
| M3 | model | `P(S_T > K) = Φ((ln(S₀/K) + (μ − σ²/2)τ) / (σ√τ))` | lognormal price model; σ from EWMA(0.94), μ = 0.25 × trailing 30-period drift | — | — |
| M4 | model | `p ~ Beta(k_eff + ½, n_eff − k_eff + ½), n_eff = n / h` | base rate of the same relative move over the same horizon | — | — |
| M5 | model | `ℓ_phys = 0.25·(ΔHDD%/10) − 0.20·(storage surplus%/5), \|ℓ\| ≤ ln 1.5` | weather-driven demand and storage tightness (sign flips for downside targets) | — | — |
| M6 | model | `ℓ_lit = Σ_r 0.5^r·sign·g(grade)·rel, \|ℓ_lit\| ≤ 0.5` | graded evidence: A 0.20, B 0.12, C 0.05, D 0; relevance weights 1/0.6/0.3 | — | — |
| M7 | model | `f* = (p − c)/(1 − c), f = min(k·f*, f_max)` | fractional Kelly at the conservative probability bound | — | — |
| M8 | model | `CE = u⁻¹(p·u(W + n(1−c)) + (1−p)·u(W − n·c)) − W, u CRRA(γ)` | expected-utility check | — | — |
| Q1 | extracted | `dS(t) = (µ(t) − λS(t))dt + σ(t)dW(t), σ(t) = f(t, X(t), h((S)_t) + S(t) − S(0))` | The log-price S(t) follows mean-reverting dynamics with drift depending on a mean-reversion parameter λ and stochastic path-dependent volatility σ(t) that depends on time, a storage deviation process X(t), and a path-dependent function h of past log-prices. | arxiv:2406.16400v2 | yes |
| Q2 | extracted | `S^α_t := ∫_0^t k_α(t, u) S(u) du 1_{t>0} + S(0) 1_{t=0}` | A weighted moving average of past log-prices using an α-parameterized power-law kernel, which introduces path-dependence and captures both short and long memory in price dynamics. | arxiv:2406.16400v2 | **no** |
| Q3 | extracted | `h(S_t) := (1 − α) ∫_0^t (S(u) − S(t)) / (t^{1−α}(t − u)^α) du` | The relative log-price level function that measures how far the current log-price is from its weighted historical average, serving as the source of path-dependence in the volatility model. | arxiv:2406.16400v2 | **no** |

## Assumptions
- **A1** (model): Signal families are conditionally independent given the target after declared weighting; correlated literature is discounted geometrically.
- **A2** (model): Prediction markets are one prior among several, never ground truth; a market that settles on a different definition gets half weight and wider uncertainty and is never traded.
- **A3** (model): The probability range is the central credible interval of the Monte Carlo posterior, not a frequentist confidence interval.
- **A4** (model): Prices follow a lognormal diffusion over the horizon; jumps and volatility regime shifts are represented only through parameter uncertainty.
- **A5** (extracted, arxiv:2406.16400v2): Observations from Canadian natural gas daily prices generalize to broader natural gas market behavior
- **A6** (extracted, arxiv:2406.16400v2): Storage-price relationship is a persistent structural feature of U.S. natural gas markets
- **A7** (extracted, arxiv:2406.16400v2): Log-price follows mean-reverting dynamics with path-dependent volatility
- **A8** (extracted, arxiv:2406.16400v2): Storage dynamics and price volatility are interlinked
- **A9** (extracted, arxiv:2406.16400v2): Multiple fundamental factors jointly determine natural gas prices
- **A10** (extracted, arxiv:2010.06227v2): Generalized student-t distribution fitted to differenced time series
- **A11** (extracted, arxiv:2010.06227v2): State-space model with skewed heavy-tailed error distributions
- **A12** (extracted, arxiv:2010.06227v2): Inclusion of temperature, storage levels, EUA prices, oil, coal, and electricity prices as regressors
- **A13** (extracted, arxiv:2010.06227v2): Dynamic model averaging framework from cited study
- **A14** (extracted, glasser:a738c02d-c8f8-4800-9e67-d3861aa258fb:headlines): Colder weather materializes as forecast
- **A15** (extracted, glasser:a738c02d-c8f8-4800-9e67-d3861aa258fb:headlines): Demand growth materializes sufficiently to offset supply growth

## Limitations
- 5 document(s) had metadata only (no abstract or text) and were not used as evidence: Natural Gas Price Elasticities and Optimal Cost Recovery Under Consumer Heteroge; The Allocative Cost of Price Ceilings in the U.S. Residential Market for Natural; Responses to Extreme Price Changes: Evidence from the Residential Demand for Nat
- physical inputs: New York: no GHCND observations published after the storage week ending 2026-12-11 (GHCND lags about a week); forecast days only; Chicago: no GHCND observations published after the storage week ending 2026-12-11 (GHCND lags about a week); forecast days only; Philadelphia: no GHCND observations published after the storage week ending 2026-12-11 (GHCND lags about a week); forecast days only; Boston: no GHCND observations published after the storage week ending 2026-12-11 (GHCND lags about a week); forecast days only

## Invalidation conditions
| Id | Condition | Metric | Rule | Current |
| --- | --- | --- | --- | --- |
| I1 | Spot crosses the level at which the market model alone matches the market mid probability (0.005). | NG.RNGWHHD.D price | < 1.7573 | 3.2900 |
| I2 | Market YES ask falls below the model's lower bound minus costs, or YES bid rises above the upper bound: the model–market gap that motivates the view has changed sign. | kalshi KXNATGASW-26DEC1817-T3.499 yes_bid | > 0.4476 | 0.0000 |
| I3 | The weighted NOAA heating-degree-day anomaly changes sign on the next forecast update. | weighted HDD anomaly (%) | > 0.0000 | -25.0000 |

## Monitoring triggers
| Id | Trigger | Source | Condition | Action |
| --- | --- | --- | --- | --- |
| T1 | Re-run when the decision market quote moves materially. | kalshi KXNATGASW-26DEC1817-T3.499 | \|Δ mid\| ≥ 0.05 since this dossier | re-run ThesisLab; re-check edge after costs |
| T2 | New EIA Weekly Natural Gas Storage Report. | EIA ir.eia.gov/ngs/wngsr.json | every Thursday 10:30 ET release | update the physical family and re-run |
| T3 | NOAA forecast update changes the weighted HDD anomaly. | api.weather.gov | \|Δ\| ≥ 5 percentage points | re-run the physical family |
| T4 | Decision deadline approaching. | clock | ≤ 24 h | final re-run before the deadline |

## Forecast record (score later with `thesislab score`)
| Field | Value |
| --- | --- |
| Forecast id | `tl-529b1c4a9110ed3ca42a` |
| Issued / resolves | 2026-12-18T10:46:42Z → 2026-12-31T23:00:00Z |
| Range / scoring probability | 16.9%–44.8% / 0.2895 |
| Market probability at issue | 0.0050 |
| Model version / evidence hash | thesislab-model-2026.12.18 / `46188f779f12ca26…` |

## Sources
| Source | Resource | Status | Retrieved | Detail |
| --- | --- | --- | --- | --- |
| arxiv | ids:2010.06227,2406.16400 | FIXTURE | 2026-12-18T10:46:50.467725Z | https://export.arxiv.org/api/query?id_list=2010.06227,2406.16400&max_results=2 |
| arxiv | search:(all:natural AND all:gas AND all:weather AND all:heating) OR (all:natural AND all:gas AND all:storage AND all:surprise):max=6 | FIXTURE | 2026-12-18T10:46:53.477605Z | https://export.arxiv.org/api/query?search_query=%28all:natural+AND+all:gas+AND+all:weather+AND+all:heating%29+OR+%28all:natural+AND+all:gas+AND+all:storage+AND+all:surprise%29&start=0&max_results=6&sortBy=relevance |
| arxiv_pdf | fulltext:2010.06227v2 | FIXTURE | 2026-12-18T10:46:56.483702Z | https://arxiv.org/pdf/2010.06227v2 |
| arxiv_pdf | fulltext:2406.16400v2 | FIXTURE | 2026-12-18T10:46:59.354275Z | https://arxiv.org/pdf/2406.16400v2 |
| central_bank_research | feed:bis_wp | FIXTURE | 2026-12-18T10:47:03.907909Z | https://www.bis.org/doclist/wppubls.rss |
| central_bank_research | feed:ecb_wp | FIXTURE | 2026-12-18T10:47:03.095434Z | https://www.ecb.europa.eu/rss/wppub.html |
| central_bank_research | feed:fed_feds | FIXTURE | 2026-12-18T10:47:02.053076Z | https://www.federalreserve.gov/feeds/feds.xml |
| central_bank_research | feed:fed_ifdp | FIXTURE | 2026-12-18T10:47:02.303952Z | https://www.federalreserve.gov/feeds/ifdp.xml |
| central_bank_research | feed:fed_notes | FIXTURE | 2026-12-18T10:47:02.177879Z | https://www.federalreserve.gov/feeds/feds_notes.xml |
| central_bank_research | feed:nyfed_lse | FIXTURE | 2026-12-18T10:47:02.480897Z | https://libertystreeteconomics.newyorkfed.org/feed/ |
| eia | series:NG.RNGWHHD.D:len=2500 | FIXTURE | 2026-12-18T10:46:49.827699Z | https://api.eia.gov/v2/seriesid/NG.RNGWHHD.D?api_key=[REDACTED]&length=2500 |
| eia | storage:weekly:lower48 | FIXTURE | 2026-12-18T10:46:49.573498Z | https://ir.eia.gov/ngs/wngsr.json |
| glasser | serper_news:US natural gas prices cold weather storage December 2026 | FIXTURE | 2026-12-18T10:56:07.598695Z | https://api.glasser.ai/v1/runs |
| kalshi | market:KXNATGASW-26DEC1817-T3.499 | FIXTURE | 2026-12-18T10:46:49.504145Z | https://api.elections.kalshi.com/trade-api/v2/markets/KXNATGASW-26DEC1817-T3.499 |
| nber | search:natural gas price weather heating degree days natural gas storage surprise price:rows=5 | FIXTURE | 2026-12-18T10:46:51.292285Z | https://api.crossref.org/works?filter=prefix:10.3386&query=natural+gas+price+weather+heating+degree+days+natural+gas+storage+surprise+price&rows=5&select=DOI,title,abstract,published,issued,author,URL |
| ncei | normals-daily:USW00013739 | FIXTURE | 2026-12-18T10:46:50.087035Z | https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00013739&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json |
| ncei | normals-daily:USW00014739 | FIXTURE | 2026-12-18T10:46:50.049674Z | https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00014739&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json |
| ncei | normals-daily:USW00094728 | FIXTURE | 2026-12-18T10:46:49.844523Z | https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00094728&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json |
| ncei | normals-daily:USW00094846 | FIXTURE | 2026-12-18T10:46:49.772564Z | https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00094846&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json |
| ncei_cdo | ghcnd:USW00013739:2026-12-08:2026-12-17 | FIXTURE | 2026-12-18T10:46:50.013737Z | https://www.ncei.noaa.gov/cdo-web/api/v2/data?datasetid=GHCND&stationid=GHCND:USW00013739&startdate=2026-12-08&enddate=2026-12-17&datatypeid=TMAX,TMIN&units=standard&limit=1000 |
| ncei_cdo | ghcnd:USW00014739:2026-12-08:2026-12-17 | FIXTURE | 2026-12-18T10:46:49.975614Z | https://www.ncei.noaa.gov/cdo-web/api/v2/data?datasetid=GHCND&stationid=GHCND:USW00014739&startdate=2026-12-08&enddate=2026-12-17&datatypeid=TMAX,TMIN&units=standard&limit=1000 |
| ncei_cdo | ghcnd:USW00094728:2026-12-08:2026-12-17 | FIXTURE | 2026-12-18T10:46:49.719098Z | https://www.ncei.noaa.gov/cdo-web/api/v2/data?datasetid=GHCND&stationid=GHCND:USW00094728&startdate=2026-12-08&enddate=2026-12-17&datatypeid=TMAX,TMIN&units=standard&limit=1000 |
| ncei_cdo | ghcnd:USW00094846:2026-12-08:2026-12-17 | FIXTURE | 2026-12-18T10:46:49.924602Z | https://www.ncei.noaa.gov/cdo-web/api/v2/data?datasetid=GHCND&stationid=GHCND:USW00094846&startdate=2026-12-08&enddate=2026-12-17&datatypeid=TMAX,TMIN&units=standard&limit=1000 |
| noaa | forecast:39.8733,-75.2268 | FIXTURE | 2026-12-18T10:46:49.722079Z | https://api.weather.gov/gridpoints/PHI/48,75/forecast |
| noaa | forecast:40.7789,-73.9692 | FIXTURE | 2026-12-18T10:46:49.515927Z | https://api.weather.gov/gridpoints/OKX/34,45/forecast |
| noaa | forecast:41.9786,-87.9048 | FIXTURE | 2026-12-18T10:46:49.520719Z | https://api.weather.gov/gridpoints/LOT/66,77/forecast |
| noaa | forecast:42.3606,-71.0097 | FIXTURE | 2026-12-18T10:46:49.987590Z | https://api.weather.gov/gridpoints/BOX/73,101/forecast |
| semantic_scholar | search:natural gas price weather heating degree days natural gas storage surprise price:limit=6 | UNAVAILABLE | n/a | no fixture recorded for this resource (data mode: fixture) |

## Notices
- ⚠️ **feed_unparseable**: ECB working papers: ECB working papers feed is not valid XML: not well-formed (invalid token): line 7, column 299
- ℹ️ **passage_unverified**: E8: the model's quoted passage was not found verbatim in arxiv:2010.06227v2; graded D and not presented as sourced fact
- ⚠️ **stale_price**: latest NG.RNGWHHD.D observation is 82.8 h old at as_of

## Run metadata
- Request `the-203b067bda1b4323b3ed` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T10:46:42Z · started 2026-12-18T10:57:23.647871Z · 87 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=8)
- Code `7067ba3555ae-dirty` · config `856835e37f6d0fbd` · input sha256 `d8bb62b1db184b32…`
- Simulation seed `3636159153`
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:57:23.070997Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:57:00.808566Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:57:06.728783Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:56:52.564833Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:49:15.800959Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:49:14.684081Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:49:37.522168Z
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:49:12.168490Z
