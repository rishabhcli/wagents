# ThesisLab research dossier

**Status:** `PARTIAL` · **Question:** Will colder-than-normal weather and storage conditions push the Henry Hub natural gas spot price above $3.50/MMBtu on December 31, 2026, and does the related Kalshi weekly natural gas contract offer a tradable edge?
**Hypothesis:** A heating-demand shock over the next two weeks tightens storage enough to lift Henry Hub spot above $3.50/MMBtu by year end.

## Forecast
**P(target resolves YES): 19.3% – 36.9% (median 27.3%, 90% interval)** — interval width 17.6%, within the acceptable width.
Model-averaging alternative (linear pool): 19.7% – 37.0% (median 27.5%, 90% interval).
Method: Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; 20000 seeded Monte Carlo draws (seed 3636159153).

## Paper decision
**No position.**
- same_event: market closes 2026-12-18T22:00:00+00:00 vs target resolution 2026-12-31T23:00:00+00:00; market strike 3.499 ≠ target threshold 3.5; The Kalshi market resolves on December 18, 2026 at 5:00 PM EST, whereas the target resolves on December 31, 2026—a 13-day difference; The Kalshi market uses the Pyth NATGAS feed as its settlement source, whereas the target uses the EIA Henry Hub spot price series NG.RNGWHHD.D; The Kalshi threshold is 3.499 USD/MMBtu (strictly above), whereas the target threshold is 3.50 USD/MMBtu—a minor but nonzero difference
- demonstrated_skill: no non-market estimator beats the base rate out of sample beyond noise (one-sided Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: market_model BSS +0.033 (Brier 0.2009 vs 0.2077, difference -0.0068 ± 0.0079 SE over ~12 effective cases; not significant)

| Check | Passed | Detail |
| --- | --- | --- |
| interval_width | yes | width 0.176 vs acceptable 0.350 |
| decision_deadline | yes | as_of 2026-12-18T10:46:42+00:00 vs deadline 2026-12-18T21:00:00+00:00 |
| same_event | **no** | market closes 2026-12-18T22:00:00+00:00 vs target resolution 2026-12-31T23:00:00+00:00; market strike 3.499 ≠ target threshold 3.5; The Kalshi market resolves on December 18, 2026 at 5:00 PM EST, whereas the target resolves on December 31, 2026—a 13-day difference; The Kalshi market uses the Pyth NATGAS feed as its settlement source, whereas the target uses the EIA Henry Hub spot price series NG.RNGWHHD.D; The Kalshi threshold is 3.499 USD/MMBtu (strictly above), whereas the target threshold is 3.50 USD/MMBtu—a minor but nonzero difference |
| market_open | yes | closes 2026-12-18T22:00:00+00:00 |
| edge_after_costs | yes | best conservative edge 0.1725 vs required 0.03 |
| demonstrated_skill | **no** | no non-market estimator beats the base rate out of sample beyond noise (one-sided Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: market_model BSS +0.033 (Brier 0.2009 vs 0.2077, difference -0.0068 ± 0.0079 SE over ~12 effective cases; not significant) |

## Analyst summary (model-written, every number checked against computed facts)
The probability that the EIA Henry Hub spot price exceeds $3.50/MMBtu on December 31, 2026 is estimated at roughly 19%–37% (median ~27%), leaning NO. The spot price last printed at $3.29 with ~407 hours to resolution from that print. The market-model family (weight 0.681) gives ~39% probability; historical analogues (weight 0.319) give ~34%. Physical constraints—a heating-degree-day anomaly of −25% and storage surplus of +6.2% versus the five-year average—pull the estimate lower. The only available Kalshi contract is not the same event (different resolution date, source, and strike), and walk-forward testing shows no statistically significant skill, so the recommended action is no position.

The root node encompasses all simulated states, producing a 90% credible interval of 19.3%–36.9% (median 27.3%). This integrates the market model and historical analogues families with their respective weights.

The low market-model branch (probability 1/3) reflects scenarios where drift or volatility assumptions are conservatively low, yielding a median probability of ~23.7% (range 17.6%–31.2%). This is the most bearish sub-scenario for prices reaching $3.50.

The base market-model branch (probability 1/3) uses central parameter estimates: spot $3.29, strike $3.50, annualized vol 1.024, and shrunk annual drift 0.537. The median probability is ~27.3% (range 20.9%–34.8%).

The high market-model branch (probability 1/3) uses upper-range parameter estimates, producing a median probability of ~31.0% (range 23.7%–39.8%). Even in this most optimistic sub-scenario, the probability stays below 40%.

The strongest evidence against the NO lean is E11, which notes that colder U.S. weather forecasts provided some bullish support for natural gas prices. If cold weather materializes more intensely than currently forecast, it could boost heating demand and draw down the existing storage surplus (currently +6.2% vs. the five-year average per the physical_constraints family), pushing prices toward or above the $3.50 threshold. However, this bullish signal is only grade C and is offset by E9 (above-normal storage exerting downward pressure) and E10 (sell-off driven by abundant supplies and warm temperatures).

Two specific invalidation conditions (I1, I2) would prompt a reassessment. First (I1): if the EIA Henry Hub spot price crosses above ~$3.50 (the level at which the market model alone gives a 50% probability), currently at $3.29, the lean would shift. Second (I2): if the weighted NOAA heating-degree-day anomaly flips from the current −25% to above 0%, signaling colder-than-normal weather has arrived, the physical-constraints family would no longer oppose prices rising. A simultaneous storage draw well below the five-year average would further strengthen the case for revision toward YES.

## Target definition
| Field | Value |
| --- | --- |
| Resolution definition | EIA Henry Hub natural gas daily spot price (series NG.RNGWHHD.D) for December 31, 2026 is above 3.50 USD/MMBtu. |
| Observable | eia `NG.RNGWHHD.D` (level, daily) |
| Comparator / threshold | > 3.5 USD/MMBtu |
| Effective threshold (after reported rounding) | 3.5 |
| Resolution time / source | 2026-12-31T23:00:00Z · EIA Henry Hub Natural Gas Spot Price, daily (NG.RNGWHHD.D) |
| Horizon | 324.2 h |
| Fields proposed by the model (code-verified) | none |

Ambiguities flagged: December 31 may be a holiday or non-trading day; EIA may not publish a spot price for that date, raising the question of whether the most recent available price is used instead.; The question conflates two separate resolution mechanisms: (1) EIA Henry Hub spot price on Dec 31 and (2) the Kalshi weekly contract which settles on Dec 18 via Pyth NATGAS feed—these are different dates, sources, and thresholds.; The question asks whether weather and storage 'push' the price above $3.50, implying a causal attribution that is not directly resolvable from price data alone.; The EIA series NG.RNGWHHD.D reports a daily spot price, but the exact time-of-day cutoff for that price is not specified in the input.

Competing hypotheses: Storage 6% above the five-year average absorbs the weather shock without a price response; LNG feedgas and production changes dominate weather over a two-week window; (model-suggested) Mild or near-normal weather materializes, removing the heating-demand shock entirely; (model-suggested) Year-end trading thin liquidity and position squaring cause price moves unrelated to fundamentals

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | used | 0.681 | 29.8% – 49.2% (median 39.1%, 90% interval) | spot 3.29 at the last print (2026-12-15 00:00Z) vs strike 3.5; 407.0 h from that print to resolution (324.2 h from as_of); annualised vol 1.024 | lognormal (GBM) with EWMA(0.94) volatility and 25%-shrunk momentum drift; parameter uncertainty sampled |
| macro_model | estimator | not_applicable | 0.000 | — | target is not a transformed macro print | — |
| prediction_market | estimator | unavailable | 0.000 | — | supplied market(s) resolve at a different time than the target, so their prices are not estimates of this event (kept as context only): kalshi KXNATGASW-26DEC1817-T3.499 closes 2026-12-18T22:00:00+00:00 | — |
| historical_analogues | estimator | used | 0.319 | 17.7% – 56.0% (median 34.4%, 90% interval) | 64 of 187 historical windows met the condition (effective n 15.6) | Beta-Jeffreys posterior on the frequency of the same relative move over the same horizon (overlapping windows, effective n = n/steps) restricted to the same calendar months |
| funding_liquidity | adjustment | not_applicable | — | — | no perpetual venues supplied | — |
| physical_constraints | adjustment | used | — | log LR -0.406 (range -0.608…-0.203) | HDD anomaly -25.0%; storage vs 5-yr avg +6.2% | log LR = 0.25·(HDD anomaly/10%) − 0.2·(storage surplus/5%), capped at ±ln 1.5; range 0.5×–1.5× of the point effect (judgmental coefficients, no walk-forward) |
| literature | adjustment | used | — | log LR +0.000 (range 0.000…0.000) | 8 evidence item(s) considered (8 neutral, 0 directional but grade D or unverified): no update (log LR 0) | Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5 |
| company_industry | adjustment | used | — | log LR -0.068 (range -0.101…-0.034) | 3 directional evidence item(s) from E9, E10, E11 | Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5 |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

### Data inputs and provenance
| Family | Input | Value | Unit | Provenance |
| --- | --- | --- | --- | --- |
| market_model | spot | 3.29 | USD/MMBtu | eia [FIXTURE] · https://api.eia.gov/v2/seriesid/NG.RNGWHHD.D?api_key=[REDACTED]&length=2500 · source ts 2026-12-15T00:00:00Z · retrieved 2026-12-18T10:46:49.827699Z · fixture eia/series_NG.RNGWHHD.D_len=2500.json |
| historical_analogues | history_points | 2,499 | observations | eia [FIXTURE] · https://api.eia.gov/v2/seriesid/NG.RNGWHHD.D?api_key=[REDACTED]&length=2500 · source ts 2026-12-15T00:00:00Z · retrieved 2026-12-18T10:46:49.827699Z · fixture eia/series_NG.RNGWHHD.D_len=2500.json |
| physical_constraints | New York HDD 2026-12-18→2026-12-23 (forecast) | 123.5 | °F-days | noaa [FIXTURE] · https://api.weather.gov/gridpoints/OKX/34,45/forecast · retrieved 2026-12-18T10:46:49.515927Z · fixture noaa/forecast_40.7789_-73.9692.json |
| physical_constraints | New York normal HDD (1991-2020, same days) | 163.5 | °F-days | ncei [FIXTURE] · https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00094728&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json · retrieved 2026-12-18T10:46:49.844523Z · fixture ncei/normals-daily_USW00094728.json |
| physical_constraints | Chicago HDD 2026-12-18→2026-12-24 (forecast) | 187 | °F-days | noaa [FIXTURE] · https://api.weather.gov/gridpoints/LOT/66,77/forecast · retrieved 2026-12-18T10:46:49.520719Z · fixture noaa/forecast_41.9786_-87.9048.json |
| physical_constraints | Chicago normal HDD (1991-2020, same days) | 251.4 | °F-days | ncei [FIXTURE] · https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00094846&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json · retrieved 2026-12-18T10:46:49.772564Z · fixture ncei/normals-daily_USW00094846.json |
| physical_constraints | Philadelphia HDD 2026-12-18→2026-12-23 (forecast) | 123 | °F-days | noaa [FIXTURE] · https://api.weather.gov/gridpoints/PHI/48,75/forecast · retrieved 2026-12-18T10:46:49.722079Z · fixture noaa/forecast_39.8733_-75.2268.json |
| physical_constraints | Philadelphia normal HDD (1991-2020, same days) | 165.6 | °F-days | ncei [FIXTURE] · https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00013739&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json · retrieved 2026-12-18T10:46:50.087035Z · fixture ncei/normals-daily_USW00013739.json |
| physical_constraints | Boston HDD 2026-12-18→2026-12-23 (forecast) | 140 | °F-days | noaa [FIXTURE] · https://api.weather.gov/gridpoints/BOX/73,101/forecast · retrieved 2026-12-18T10:46:49.987590Z · fixture noaa/forecast_42.3606_-71.0097.json |
| physical_constraints | Boston normal HDD (1991-2020, same days) | 183.3 | °F-days | ncei [FIXTURE] · https://www.ncei.noaa.gov/access/services/data/v1?dataset=normals-daily-1991-2020&stations=USW00014739&startDate=2010-01-01&endDate=2010-12-31&dataTypes=DLY-HTDD-NORMAL,DLY-TAVG-NORMAL&format=json · retrieved 2026-12-18T10:46:50.049674Z · fixture ncei/normals-daily_USW00014739.json |
| physical_constraints | working gas in storage (lower 48) | 3,756 | Bcf | eia [FIXTURE] · https://ir.eia.gov/ngs/wngsr.json · source ts 2026-12-11T00:00:00Z · retrieved 2026-12-18T10:46:49.573498Z · fixture eia/storage_weekly_lower48.json |
| physical_constraints | 5-year average for the same week | 3,537 | Bcf | eia [FIXTURE] · https://ir.eia.gov/ngs/wngsr.json · source ts 2026-12-11T00:00:00Z · retrieved 2026-12-18T10:46:49.573498Z · fixture eia/storage_weekly_lower48.json |

## Walk-forward evaluation
| Family | Cases | Window | Brier | Log loss | Baseline | Baseline Brier | Brier skill | Difference ± SE (effective cases) | Beyond noise | Positives |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| market_model | 150 | 2026-04-29 → 2026-11-27 (daily, horizon 12 step(s)) | 0.2009 | 0.5902 | expanding-window base rate | 0.2077 | +0.033 | -0.0068 ± 0.0079 (~12) | no | 44 |

## Evidence table
| Id | Family | Grade | Direction | Type | Claim (model extraction) | Verified passage | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | literature | C | neutral | descriptive / descriptive_statistics | Natural gas prices are highly volatile and potentially contain 'roughness' (fractal-like irregular behavior), which is relevant for modeling the distribution of future prices. | “Natural gas prices are in general quite volatile and potentially contain "roughness".” | Stochastic Path-Dependent Volatility Models for Price-Storage Dynamics in Natural Gas Markets and Discrete-Time Swing Option Pricing (2024) https://arxiv.org/abs/2406.16400v2 [full_text] |
| E2 | literature | B | neutral | causal / time_series_econometric | Natural gas storage levels significantly influence spot prices, with prices more responsive to fundamentals when storage is low, and storage impacts the spot-futures relationship. | “They concluded that spot prices were more responsive to economic fundamentals when storage was low, and that the level of underground natural gas storage had a significant impact on the relationship between spot and future prices.” | Stochastic Path-Dependent Volatility Models for Price-Storage Dynamics in Natural Gas Markets and Discrete-Time Swing Option Pricing (2024) https://arxiv.org/abs/2406.16400v2 [full_text] |
| E3 | literature | C | neutral | descriptive / structural_model | The price-storage dynamics model incorporates mean-reversion in log-prices, path-dependent volatility, and a storage factor, allowing the model to capture the interplay between storage and price volatility especially near storage capacity limits. | “Incorporating path-dependency into both price and storage dynamics empowers our model to not only capture intricate price-storage dynamics in the natural gas market, but also to effectively elucidate the interplay between storage and price volatility which is particularly evident when the storage nears full capacity or approaches depletion” | Stochastic Path-Dependent Volatility Models for Price-Storage Dynamics in Natural Gas Markets and Discrete-Time Swing Option Pricing (2024) https://arxiv.org/abs/2406.16400v2 [full_text] |
| E4 | literature | C | neutral | descriptive / descriptive_statistics | U.S. natural gas prices have been on an upward trend with crude oil prices but with considerably independent movements, and the relationship is conditioned by weather, seasonality, storage, and Gulf of Mexico production shut-ins. | “U.S. natural gas prices have been on an upward trend with crude oil prices but with considerably independent movements. Natural gas analysts generally rely on weather and inventories as main drivers of natural gas prices.” | Stochastic Path-Dependent Volatility Models for Price-Storage Dynamics in Natural Gas Markets and Discrete-Time Swing Option Pricing (2024) https://arxiv.org/abs/2406.16400v2 [full_text] |
| E5 | literature | C | neutral | descriptive / descriptive_statistics | Natural gas price time series feature heavy tails, conditional heteroscedasticity, and asymmetric behavior in their differences, requiring non-normal distributional assumptions for adequate modeling. | “Extensive descriptive data analysis shows that both time series feature heavy tails, conditional heteroscedasticity, and show asymmetric behavior in their diﬀerences.” | Distributional Modeling and Forecasting of Natural Gas Prices (2020) https://arxiv.org/abs/2010.06227v2 [full_text] |
| E6 | literature | B | neutral | predictive_correlation / time_series_econometric | State-space models with skewed heavy-tailed distributions incorporating temperature, storage levels, EUA prices, and related fuel prices significantly outperform benchmarks in out-of-sample probabilistic forecasting. | “The proposed Day-Ahead (Month-Ahead) model leads to a 13% (9%) reduction in out-of-sample continuous ranked probability score (CRPS) compared to the best performing benchmark model, mainly due to adequate modeling of the volatility and heavy tails.” | Distributional Modeling and Forecasting of Natural Gas Prices (2020) https://arxiv.org/abs/2010.06227v2 [full_text] |
| E7 | literature | C | neutral | descriptive / descriptive_statistics | The tail-index estimate of the Day-Ahead natural gas price differences is barely above 2, indicating the second moment hardly exists and standard least-squares methods are unreliable. | “The tail-index estimate of the Day-Ahead time series is particularly low, with a value merely larger than 2. This indicates that the second moment hardly exists. Therefore standard least-squares methods likely lead to unreliable results due to the considerable inﬂuence of particular observations.” | Distributional Modeling and Forecasting of Natural Gas Prices (2020) https://arxiv.org/abs/2010.06227v2 [full_text] |
| E8 | literature | D | neutral | descriptive / time_series_econometric | Fundamental factors like demand, supply, and weather have become increasingly important determinants of natural gas prices while oil's impact has declined. | _not verified — not presented as sourced fact_ | Distributional Modeling and Forecasting of Natural Gas Prices (2020) https://arxiv.org/abs/2010.06227v2 [full_text] |
| E9 | company_industry | C | opposes | descriptive / none | Above-normal US natural gas storage levels are exerting downward pressure on prices in mid-December 2026. | “Above-Normal US Storage Weighs on Nat-Gas Prices (Barchart.com, 2026-12-16)” | Industry news headlines for "US natural gas prices cold weather storage December 2026" (8 articles) (2026) https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb [summary] |
| E10 | company_industry | C | opposes | descriptive / none | Natural gas prices experienced a sell-off driven by abundant supplies and warm US temperatures. | “Nat-Gas Prices Plummet on Abundant Supplies and Warm US Temps (Barchart.com, 2026-12-17)” | Industry news headlines for "US natural gas prices cold weather storage December 2026" (8 articles) (2026) https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb [summary] |
| E11 | company_industry | C | supports | descriptive / none | Colder US weather forecasts provided some bullish support for natural gas prices. | “Colder US Weather Forecasts Boost Nat-Gas Prices (Barchart.com, 2026-12-17)” | Industry news headlines for "US natural gas prices cold weather storage December 2026" (8 articles) (2026) https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb [summary] |
| E12 | company_industry | C | neutral | descriptive / none | Both supply and demand are forecast to grow during the winter heating season, with a storage overhang still present. | “Continued Growth Forecast For Both Supply, Demand This Winter Heating Season \| Cover Story \| Magazine (American Oil & Gas Reporter, 2026-12-16)” | Industry news headlines for "US natural gas prices cold weather storage December 2026" (8 articles) (2026) https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb [summary] |

Interpretation (model, kept separate from the evidence):
- E1: The documented high volatility and rough characteristics of natural gas prices inform the distributional properties (fat tails, volatility clustering) relevant to modeling whether Henry Hub prices exceed $3.50 at a future date, but do not indicate a directional effect.
- E2: Storage levels are identified as a key driver of natural gas spot prices. This mechanism is relevant for forecasting whether Henry Hub prices will exceed $3.50, but without current storage data, no directional inference can be drawn.
- E3: The structural model describes mechanisms (mean-reversion, storage-volatility interplay) that are relevant for understanding natural gas price dynamics and distributional modeling, but does not provide a directional forecast for the target.
- E4: Identifies key drivers (oil prices, weather, inventories, seasonality) of U.S. natural gas prices that would be needed for any forecast of whether Henry Hub exceeds $3.50, but provides no quantitative or directional forecast.
- E5: Documents key stylized facts of natural gas price distributions (heavy tails, volatility clustering, asymmetry) that are relevant for modeling the probability of exceeding a price threshold, though it does not directly predict Henry Hub levels.
- E6: Demonstrates that incorporating fundamental drivers and heavy-tailed distributions materially improves probabilistic natural gas price forecasts, relevant methodology for modeling probability of exceeding a threshold.
- E7: Extreme heavy tails in natural gas price changes mean that threshold-crossing probabilities are harder to estimate and standard models underestimate tail risk, relevant for assessing the probability of Henry Hub exceeding $3.50.
- E8: Suggests that modeling gas price levels for 2026 should weight supply/demand fundamentals and weather heavily, though no direct prediction about price level is made.
- E9: Persistent above-normal storage inventories create bearish pressure, reducing the likelihood of prices exceeding the $3.50 threshold by Dec 31.
- E10: Plummeting prices on abundant supply and warm weather suggests prices may be moving away from the $3.50 threshold rather than toward it.
- E11: If colder weather forecasts verify, increased heating demand could draw down storage and support prices toward $3.50, but competing bearish factors are also present.
- E12: Simultaneous growth in supply and demand creates an ambiguous price outlook; without knowing relative magnitudes, the net directional effect on the $3.50 threshold is unclear.

**Strongest evidence against the forecast's lean (NO, median 27.3%):** E11

## Scenario tree
- **S1 all simulated states** — branch probability 100.0%; P(event) 19.3% – 36.9% (median 27.3%, 90% interval); condition: unconditional posterior
  - **S1.1 low market model** — branch probability 33.3%; P(event) 17.5% – 31.2% (median 23.7%, 90% interval); condition: market_model draw in its lowest tercile
  - **S1.2 base market model** — branch probability 33.3%; P(event) 20.9% – 34.8% (median 27.3%, 90% interval); condition: market_model draw in its middle tercile
  - **S1.3 high market model** — branch probability 33.3%; P(event) 23.7% – 39.8% (median 31.0%, 90% interval); condition: market_model draw in its highest tercile

## Ablation (remove one family at a time)
| Removed | Median | Interval | Width | Δ width | Decision | Changed |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | 24.4% | 11.6%–44.5% | 32.9% | +15.2% | no_position | no |
| historical_analogues | 28.4% | 20.2%–38.5% | 18.3% | +0.7% | no_position | no |
| physical_constraints | 36.1% | 27.3%–45.6% | 18.4% | +0.7% | no_position | no |
| literature | 27.3% | 19.1%–37.1% | 17.9% | +0.3% | no_position | no |
| company_industry | 28.7% | 20.3%–38.7% | 18.4% | +0.8% | no_position | no |

## Sensitivity
| Parameter | Change | Median | Interval |
| --- | --- | --- | --- |
| weight[market_model] | ×0.5 | 26.7% | 17.6%–38.0% |
| weight[market_model] | ×2 | 27.9% | 19.9%–36.8% |
| weight[historical_analogues] | ×0.5 | 27.9% | 19.9%–36.8% |
| weight[historical_analogues] | ×2 | 26.7% | 17.6%–38.0% |
| log_lr[physical_constraints] | ×0 | 36.1% | 27.3%–45.6% |
| log_lr[physical_constraints] | ×2 | 19.9% | 12.6%–30.4% |
| log_lr[literature] | ×0 | 27.3% | 19.1%–37.1% |
| log_lr[literature] | ×2 | 27.3% | 19.1%–37.1% |
| log_lr[company_industry] | ×0 | 28.7% | 20.3%–38.7% |
| log_lr[company_industry] | ×2 | 26.0% | 18.1%–35.5% |
| market_model volatility | ×0.75 | 28.4% | 19.5%–39.4% |
| market_model volatility | ×1.25 | 28.1% | 19.2%–39.0% |

## Market vs model
| Field | Value |
| --- | --- |
| Market | kalshi `KXNATGASW-26DEC1817-T3.499` — Will the natural gas close price be above 3.499 USD/MMBtu on December 18, 2026 at 5:00 PM EST? |
| Same event as the target | **no** — market closes 2026-12-18T22:00:00+00:00 vs target resolution 2026-12-31T23:00:00+00:00; market strike 3.499 ≠ target threshold 3.5; The Kalshi market resolves on December 18, 2026 at 5:00 PM EST, whereas the target resolves on December 31, 2026—a 13-day difference; The Kalshi market uses the Pyth NATGAS feed as its settlement source, whereas the target uses the EIA Henry Hub spot price series NG.RNGWHHD.D; The Kalshi threshold is 3.499 USD/MMBtu (strictly above), whereas the target threshold is 3.50 USD/MMBtu—a minor but nonzero difference |
| YES bid / ask / mid / last | 0.0000 / 0.0100 / 0.0050 / 0.0100 |
| Depth at best ask | 200.00 |
| Model lower / median / upper | 0.1932 / 0.2730 / 0.3694 |
| Fees per contract (YES / NO) | 0.0007 / 0.0000 |
| Slippage | 0.0100 |
| All-in cost YES / NO | 0.0207 / n/a |
| Conservative edge YES / NO | +0.1725 / n/a |
| Quote provenance | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXNATGASW-26DEC1817-T3.499 · KXNATGASW-26DEC1817-T3.499 · retrieved 2026-12-18T10:46:49.504145Z · fixture kalshi/market_KXNATGASW-26DEC1817-T3.499.json |

Settlement terms: _If the close price of the 1-minute candlestick for natural gas on December 18, 2026 at 5:00 PM EST is above 3.499 USD/MMBtu, then the market resolves to Yes. The settlement value is rounded to the nearest 3 decimal places. When confirming the settlement value, note the close price for the 1-minute candlestick at a given time is the price at the end of the immediately preceding one-minute interval. For example, the candlestick timestamped 4:59 PM reflects trading during 4:59:00 PM to 4:59:59 PM and closes at 5:00:00 PM. If no data is published by the specified source agency for the specified ti_

## Equations
| Id | Kind | Expression | Meaning | Citation | Passage verified |
| --- | --- | --- | --- | --- | --- |
| M1 | model | `logit P = Σᵢ wᵢ·logit pᵢ + Σⱼ ℓⱼ` | posterior log-odds: weighted log pool of estimator families plus log likelihood ratios of adjustment families | — | — |
| M2 | model | `wᵢ ∝ w₀ᵢ·clip(1 + 2·BSSᵢ, 0.1, 2)·sᵢ, w ~ Dirichlet(60·w)` | declared base weight × walk-forward Brier-skill multiplier (losses penalised twice as hard as gains are rewarded) × market scale sᵢ (prediction markets only: same-event factor × liquidity clip(log₁₀(volume+1)/4, 0.5, 1.5)), with Dirichlet weight uncertainty | — | — |
| M3 | model | `P(S_T > K) = Φ((ln(S₀/K) + (μ − σ²/2)τ) / (σ√τ))` | lognormal price model from the last print; σ from EWMA(0.94) annualised at the series' empirical observation rate, μ = 0.25 × trailing 30-period drift, τ in years | — | — |
| M4 | model | `p ~ Beta(k_eff + ½, n_eff − k_eff + ½), n_eff = n / h` | base rate of the same relative move over the same horizon | — | — |
| M5 | model | `ℓ_phys = 0.25·(ΔHDD%/10) − 0.20·(storage surplus%/5), \|ℓ\| ≤ ln 1.5` | weather-driven demand and storage tightness (sign flips for downside targets) | — | — |
| M6 | model | `ℓ_lit = Σ_r 0.5^r·sign·g(grade)·rel, \|ℓ_lit\| ≤ 0.5` | graded evidence: A 0.20, B 0.12, C 0.05, D 0; relevance weights 1/0.6/0.3 | — | — |
| M7 | model | `f* = (p − c)/(1 − c), f = min(k·f*, f_max)` | fractional Kelly at the conservative probability bound | — | — |
| M8 | model | `CE = u⁻¹(p·u(W + n(1−c)) + (1−p)·u(W − n·c)) − W, u CRRA(γ)` | expected-utility check | — | — |
| Q1 | extracted | `dS(t) = (µ(t) − λS(t))dt + σ(t)dW(t), σ(t) = f(t, X(t), h((S)_t) + S(t) − S(0))` | The log-price S(t) follows a mean-reverting SDE with path-dependent volatility σ(t) that depends on time, storage deviation X(t), and a weighted moving average of past log-prices. | arxiv:2406.16400v2 | yes |
| Q2 | extracted | `S^α_t := ∫_0^t k_α(t, u) S(u) du · 1_{t>0} + S(0) · 1_{t=0}` | A weighted moving average of the log-price path using an α-parametrized power-law kernel, which captures path-dependence and potential roughness in the price process. | arxiv:2406.16400v2 | **no** |
| Q3 | extracted | `h(S_t) := (1 − α) ∫_0^t (S(u) − S(t)) / (t^{1−α}(t − u)^α) du` | The relative log price level function that captures path-dependence and can be identified with S^α_t − S(t) for α ∈ (1/2, 1]. | arxiv:2406.16400v2 | **no** |

## Assumptions
- **A1** (model): Signal families are conditionally independent given the target after declared weighting; correlated literature is discounted geometrically.
- **A2** (model): Prediction markets are one prior among several, never ground truth; a market that resolves at a different time is context only, and one that settles on a different definition at the same time gets half weight and wider uncertainty; neither is ever traded.
- **A3** (model): The probability range is the central credible interval of the Monte Carlo posterior, not a frequentist confidence interval.
- **A4** (model): Prices follow a lognormal diffusion over the horizon; jumps and volatility regime shifts are represented only through parameter uncertainty.
- **A5** (extracted, arxiv:2406.16400v2): Roughness in volatility is analogous to fractional Brownian motion with low Hurst exponent
- **A6** (extracted, arxiv:2406.16400v2): Storage-price relationship is structural and persistent over time
- **A7** (extracted, arxiv:2406.16400v2): Mean-reversion parameter λ > 0 for log-prices
- **A8** (extracted, arxiv:2406.16400v2): Volatility is a continuous function of time, storage deviation, and a path-dependent price moving average
- **A9** (extracted, arxiv:2406.16400v2): The relationship between crude oil and natural gas prices persists but is modulated by multiple factors
- **A10** (extracted, arxiv:2010.06227v2): Skewed student-t error distribution
- **A11** (extracted, arxiv:2010.06227v2): State-space model structure
- **A12** (extracted, arxiv:2010.06227v2): Generalized student-t distribution fitted to differenced series
- **A13** (extracted, arxiv:2010.06227v2): Dynamic model averaging framework
- **A14** (extracted, glasser:a738c02d-c8f8-4800-9e67-d3861aa258fb:headlines): Storage overhang persists through end of December
- **A15** (extracted, glasser:a738c02d-c8f8-4800-9e67-d3861aa258fb:headlines): Warm temperatures reduce heating demand
- **A16** (extracted, glasser:a738c02d-c8f8-4800-9e67-d3861aa258fb:headlines): Colder weather materializes and increases heating demand
- **A17** (extracted, glasser:a738c02d-c8f8-4800-9e67-d3861aa258fb:headlines): Supply and demand growth rates are roughly comparable

## Limitations
- 5 document(s) had metadata only (no abstract or text) and were not used as evidence: Natural Gas Price Elasticities and Optimal Cost Recovery Under Consumer Heteroge; The Allocative Cost of Price Ceilings in the U.S. Residential Market for Natural; Responses to Extreme Price Changes: Evidence from the Residential Demand for Nat
- physical inputs: New York: no GHCND observations published after the storage week ending 2026-12-11 (GHCND lags about a week); forecast days only; Chicago: no GHCND observations published after the storage week ending 2026-12-11 (GHCND lags about a week); forecast days only; Philadelphia: no GHCND observations published after the storage week ending 2026-12-11 (GHCND lags about a week); forecast days only; Boston: no GHCND observations published after the storage week ending 2026-12-11 (GHCND lags about a week); forecast days only

## Invalidation conditions
| Id | Condition | Metric | Rule | Current |
| --- | --- | --- | --- | --- |
| I1 | Spot crosses the level at which the market model alone gives a coin flip (0.500). | NG.RNGWHHD.D price | > 3.4979 | 3.2900 |
| I2 | The weighted NOAA heating-degree-day anomaly changes sign on the next forecast update. | weighted HDD anomaly (%) | > 0.0000 | -25.0000 |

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
| Range / scoring probability | 19.3%–36.9% / 0.2730 |
| Market probability at issue | 0.0050 |
| Model version / evidence hash | thesislab-model-2026.12.18 / `75702577dd660e38…` |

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
- Request `the-ea41a4bd0afd40d9ae54` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T10:46:42Z · started 2026-12-18T11:12:41.464193Z · 87 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=8)
- Code `1e754bde557a-dirty` · config `adbb92ccd5046d09` · input sha256 `d8bb62b1db184b32…`
- Simulation seed `3636159153`
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:12:40.959926Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:10:16.437827Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:10:00.959092Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:10:01.625353Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:10:14.029889Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:12:25.350941Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:10:24.405463Z
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:49:12.168490Z
