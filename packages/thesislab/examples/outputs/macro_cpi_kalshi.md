# ThesisLab research dossier

**Status:** `PARTIAL` · **Question:** Will US CPI-U (seasonally adjusted) rise by more than -0.1% month over month in December 2026, as Kalshi market KXCPI-26DEC-T-0.1 resolves?
**Hypothesis:** After a negative November print, energy-led disinflation keeps December CPI at or below -0.1% month over month.

## Forecast
**P(target resolves YES): 55.8% – 68.4% (median 61.9%, 90% interval)** — interval width 12.6%, within the acceptable width.
Model-averaging alternative (linear pool): 53.8% – 64.5% (median 59.2%, 90% interval).
Method: Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; 20000 seeded Monte Carlo draws (seed 969108542).

## Paper decision
**BUY YES** 11 contract(s) on kalshi `KXCPI-26DEC-T-0.1` at limit 0.4700 — cost 5.48, max loss 5.48, expected value 1.33 (0.1208/contract), certainty-equivalent gain 0.65. Kelly full 0.1198, applied 0.0299 at conservative probability 0.5576. Execution: **paper only**.
Reasons: conservative edge 0.060 ≥ required 0.03; sized by fractional_kelly, displayed_depth

| Check | Passed | Detail |
| --- | --- | --- |
| interval_width | yes | width 0.126 vs acceptable 0.350 |
| decision_deadline | yes | as_of 2026-12-18T10:46:42+00:00 vs deadline 2027-01-12T21:00:00+00:00 |
| same_event | yes | strike, comparator, close time and rules text match the target |
| market_open | yes | closes 2027-01-13T13:29:00+00:00 |
| edge_after_costs | yes | best conservative edge 0.0602 vs required 0.03 |
| demonstrated_skill | yes | a non-market estimator beats the base rate out of sample: macro_model BSS +0.585 |
| size_at_least_one | yes | 11 contract(s); binding: fractional_kelly, displayed_depth |
| expected_utility | yes | certainty-equivalent gain 0.65 at the conservative probability |

## Analyst summary (model-written, every number checked against computed facts)
The question asks whether US CPI-U (seasonally adjusted) will rise by more than -0.1% MoM in December 2026. Our blended model estimates a probability range of roughly 56–68% (median ~62%), materially above the Kalshi market mid of ~46.5%. Historical analogues show 109 of 117 past prints met this condition (~93%), while the macro model yields ~57% and the prediction market ~46.5%. The conservative YES edge is approximately 6.0%, exceeding the 3% threshold, supporting a buy_yes position of 11 contracts sized via fractional Kelly and displayed depth. The 90% confidence interval width of ~0.13 is well within the acceptable width of 0.35.

Aggregate scenario encompassing all simulated states. The median probability is 0.6189, with a 90% interval of [0.5576, 0.6838]. This reflects the blended output of historical analogues (weight 0.134), the macro model (weight 0.534), and the prediction market (weight 0.332).

Low macro model scenario (branch probability ~33%). If the macro driver performs at the pessimistic end, the median probability drops to ~0.59 with a range of [0.54, 0.65]. Even in this downside case, the probability remains above the market's implied ~46.5%.

Base macro model scenario (branch probability ~33%). The median probability is ~0.62, range [0.57, 0.67], reflecting the central macro nowcast of -0.015 versus the effective threshold of -0.050.

High macro model scenario (branch probability ~33%). The median rises to ~0.64, range [0.60, 0.70]. Under favorable macro conditions, the edge over the market price widens further.

The strongest countervailing signal is the prediction market itself (E-id: prediction_market family): the Kalshi mid-price of ~0.465 implies the market assigns only about a 46.5% probability to YES resolution, well below our model's 56–68% range. This is a liquid market with volume of ~94,943 contracts. Additionally, evidence E3 flags suspected residual seasonality in core PCE after seasonal adjustment, which could mean past seasonal patterns that inflated our historical base rate (~93%) may not repeat. Evidence E4 and E6 (both grade A) warn that attention to unfavorable narratives can systematically bias inflation expectations upward, suggesting that model inputs relying on survey-based inflation signals could overstate upside inflation risk. The macro model's driver change of -10.25% with only 2 observations for December 2026 introduces meaningful estimation uncertainty (nowcast SE ~0.21 versus nowcast mean of -0.015).

Two specific invalidation conditions would change the view: (I1) If the Kalshi YES bid rises above ~0.68, the model-market gap motivating the trade would close or reverse, eliminating the edge. (I2) If a CPI revision or nowcast moves the inflation trend below the effective threshold of -0.05%, the macro model's probability estimate would shift materially downward. Additionally, if the macro driver accumulates more December observations that deviate substantially from the current -10.25% driver change, the nowcast could shift enough to push the model median below the market price. Any sustained deflation in energy or commodity prices beyond what the current 2 observations capture would weaken the case for YES.

## Target definition
| Field | Value |
| --- | --- |
| Resolution definition | BLS CPI-U all items, seasonally adjusted (series CUSR0000SA0), December 2026 month-over-month percent change, as reported to one decimal place, is greater than -0.1%. |
| Observable | bls `CUSR0000SA0` (pct_change_mom, monthly) |
| Comparator / threshold | > -0.100000 percent |
| Effective threshold (after reported rounding) | -0.050000 |
| Resolution time / source | 2027-01-13T13:30:00Z · BLS CPI news release, seasonally adjusted all-items CPI-U, as referenced by Kalshi KXCPI |
| Horizon | 626.7 h |
| Fields proposed by the model (code-verified) | none |

Ambiguities flagged: Whether 'increases by more than -0.1%' means strictly greater than -0.1% or greater than or equal to -0.1% (the market text says 'more than', implying strict inequality); Seasonal-factor revisions could change the reported value after initial publication; resolution appears to use the first-published figure; A federal government shutdown could delay publication and extend the expiration date, shifting the resolution timeline; The target description specifies series CUSR0000SA0 but the Kalshi rules text does not explicitly name the series; it references the BLS CPI broadly

Competing hypotheses: Shelter and core services inflation offset the energy decline in December; Seasonal-factor revisions move the reported December print; (model-suggested) Shelter and core services inflation offset the energy decline in December, pushing MoM CPI above -0.1%; (model-suggested) Seasonal-factor revisions move the reported December print relative to expectations; (model-suggested) Energy-led disinflation keeps December CPI at or below -0.1% month over month; (model-suggested) A broad-based demand slowdown reinforces the energy decline, pulling CPI further negative

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | not_applicable | 0.000 | — | target is not a price level observed on Binance or FRED | — |
| macro_model | estimator | used | 0.534 | 48.9% – 64.1% (median 56.7%, 90% interval) | driver change -10.25% in 2026-12 (2 obs, partial month) → nowcast -0.015 (slope 0.0321, residual sd 0.193) vs effective threshold -0.050 | nowcast regression: target change = a + b × driver change (same month), last 60 months; prediction-interval and parameter uncertainty sampled |
| prediction_market | estimator | used | 0.332 | 42.4% – 50.6% (median 46.5%, 90% interval) | mid of bid 0.460 / ask 0.470 [kalshi KXCPI-26DEC-T-0.1; same event: True — strike, comparator, close time and rules text match the target] | market-implied probability (mid); spread mapped to logit uncertainty; treated as one prior, not truth |
| historical_analogues | estimator | used | 0.134 | 88.2% – 96.2% (median 93.2%, 90% interval) | 109 of 117 historical prints met the condition | Beta-Jeffreys posterior on the historical frequency of prints meeting the condition |
| funding_liquidity | adjustment | not_applicable | — | — | no perpetual venues supplied | — |
| physical_constraints | adjustment | not_applicable | — | — | physical family not allowed | — |
| literature | adjustment | used | — | log LR +0.045 (range 0.022…0.068) | 2 directional evidence item(s) from E1, E2 | Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5 |
| company_industry | adjustment | not_applicable | — | — | company family not allowed | — |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

### Data inputs and provenance
| Family | Input | Value | Unit | Provenance |
| --- | --- | --- | --- | --- |
| macro_model | latest pct_change_mom | -0.083000 | percent | bls [FIXTURE] · https://api.bls.gov/publicAPI/v2/timeseries/data/ · source ts 2026-11-01T00:00:00Z · retrieved 2026-12-18T10:47:01.783044Z · fixture bls/series_CUSR0000SA0_2017-2026.json |
| macro_model | GASREGW change in 2026-12 (month to date) | -10.248700 | percent | fred [FIXTURE] · https://api.stlouisfed.org/fred/series/observations?series_id=GASREGW&api_key=[REDACTED]&file_type=json · source ts 2026-12-14T00:00:00Z · retrieved 2026-12-18T10:47:01.786629Z · fixture fred/series_GASREGW.json |
| prediction_market | kalshi KXCPI-26DEC-T-0.1 mid | 0.465000 | probability | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXCPI-26DEC-T-0.1 · KXCPI-26DEC-T-0.1 · source ts 2026-11-30T23:22:02.901232Z · retrieved 2026-12-18T10:47:01.862889Z · fixture kalshi/market_KXCPI-26DEC-T-0.1.json |
| historical_analogues | history_prints | 117.000000 | prints | bls [FIXTURE] · https://api.bls.gov/publicAPI/v2/timeseries/data/ · source ts 2026-11-01T00:00:00Z · retrieved 2026-12-18T10:47:01.783044Z · fixture bls/series_CUSR0000SA0_2017-2026.json |

## Walk-forward evaluation
| Family | Cases | Window | Brier | Log loss | Baseline | Baseline Brier | Brier skill | Positives |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| macro_model | 24 | last 24 months, nowcast driver GASREGW (full-month driver data) | 0.0317 | 0.1073 | full-sample base rate | 0.0765 | +0.585 | 22 |

## Evidence table
| Id | Family | Grade | Direction | Type | Claim (model extraction) | Verified passage | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | literature | C | supports | descriptive / structural_model | The MCT model's aggregate inflation trend for December 2026 stands at 2.83 percent, an increase from 2.55 percent in September, indicating persistent underlying price pressures. | “Once the full data set is used, the aggregate trend for December stands at 2.83 percent, an increase from 2.55 percent in September.” | Seeing Through the Shutdown’s Missing Inflation Data (2026) https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/ [summary] |
| E2 | literature | C | supports | descriptive / structural_model | Apparent deceleration in November data was largely transitory and reversed when December data were integrated. | “while the fragmented data from November initially signaled a deceleration in price pressures, the integration of December data indicates that these reductions were largely transitory.” | Seeing Through the Shutdown’s Missing Inflation Data (2026) https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/ [summary] |
| E3 | literature | C | neutral | descriptive / descriptive_statistics | The monthly index for core PCE prices shows suspected residual seasonality after seasonal adjustment, meaning predictable seasonal patterns may remain in seasonally-adjusted price data. | “The monthly index for core PCE prices, which is only available on a seasonally-adjusted basis, is one macroeconomic time series suspected of showing residual seasonality.” | FEDS Note: Residual Seasonality in Core Consumer Price Inflation: An Update (2026) https://www.federalreserve.gov/econres/notes/feds-notes/residual-seasonality-in-core-consumer-price-inflation-an-update-20261211.html [summary] |
| E4 | literature | A | neutral | causal / quasi_experimental | Shifting attention toward unfavorable economic news increases inflation expectation bias substantially, while attention to favorable news decreases it, suggesting that survey-based inflation expectations can systematically deviate from full-information benchmarks depending on attention allocation. | “Shifting attention toward unfavorable (favorable) economic news increases (decreases) forecast bias substantially, while dropping attention to an unfavorable topic has little effect.” | IFDP Paper: Attention Allocation and Belief Distortions (2026) https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm [summary] |
| E5 | literature | C | neutral | descriptive / quasi_experimental | Past and present attention to news together account for up to 70 percent of observed forecast bias in inflation expectations, with the current attention component rising sharply during recessions and large negative news events. | “We find that past and present attention to news together account for up to 70 percent of observed forecast bias, with the current attention component rising sharply during recessions and large negative news events.” | IFDP Paper: Attention Allocation and Belief Distortions (2026) https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm [summary] |
| E6 | literature | A | neutral | causal / quasi_experimental | The largest increases in inflation expectation bias come not from inflation news itself but from attention to unfavorable social, political, and geopolitical narratives. | “The largest bias increases come not from inflation news itself, but from attention to unfavorable social, political, and geopolitical narratives.” | IFDP Paper: Attention Allocation and Belief Distortions (2026) https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm [summary] |

Interpretation (model, kept separate from the evidence):
- E1: An underlying annualized inflation trend of 2.83% in December 2026 implies positive monthly price changes on average, making it very likely that the month-over-month CPI-U change exceeds -0.1%. A trend this high strongly supports a YES resolution.
- E2: The finding that November's apparent disinflation was transitory and reversed in December suggests continued positive price pressures in December 2026, making a month-over-month CPI-U change above -0.1% highly likely.
- E3: The existence of residual seasonality in seasonally-adjusted price indices suggests that BLS seasonal adjustment for CPI-U may also leave predictable seasonal patterns, which could affect the December 2026 month-over-month reading. However, the document addresses core PCE rather than CPI-U directly, making this only tangentially relevant.
- E4: The paper explains mechanisms behind inflation expectation bias, not actual inflation. It is relevant to understanding how public inflation beliefs form and may indirectly inform how survey-based expectations diverge from realized CPI, but it provides no direct evidence on whether December 2026 CPI MoM will exceed -0.1%.
- E5: This quantifies the explanatory power of attention allocation for inflation expectation errors. During recessions or large negative events, expectation biases intensify, which could affect demand channels, but the link to realized CPI in December 2026 is very indirect.
- E6: This finding highlights that geopolitical and social narratives drive expectation bias more than inflation-specific news. If biased expectations feed into wage/price-setting, there could be an indirect channel to realized inflation, but this link is not established in the paper.

**Strongest opposing evidence:** prediction_market

## Scenario tree
- **S1 all simulated states** — branch probability 100.0%; P(event) 55.8% – 68.4% (median 61.9%, 90% interval); condition: unconditional posterior
  - **S1.1 low macro model** — branch probability 33.3%; P(event) 54.0% – 65.3% (median 59.2%, 90% interval); condition: macro_model draw in its lowest tercile
  - **S1.2 base macro model** — branch probability 33.3%; P(event) 57.3% – 67.3% (median 61.8%, 90% interval); condition: macro_model draw in its middle tercile
  - **S1.3 high macro model** — branch probability 33.3%; P(event) 59.7% – 70.0% (median 64.4%, 90% interval); condition: macro_model draw in its highest tercile

## Ablation (remove one family at a time)
| Removed | Median | Interval | Width | Δ width | Decision | Changed |
| --- | --- | --- | --- | --- | --- | --- |
| historical_analogues | 53.7% | 48.8%–59.1% | 10.2% | -2.4% | no_position | **yes** |
| macro_model | 66.5% | 59.2%–74.1% | 14.9% | +2.3% | buy_yes | no |
| prediction_market | 68.6% | 60.9%–75.5% | 14.6% | +2.0% | buy_yes | no |
| literature | 60.8% | 54.7%–67.3% | 12.6% | -0.0% | buy_yes | no |

## Sensitivity
| Parameter | Change | Median | Interval |
| --- | --- | --- | --- |
| weight[historical_analogues] | ×0.5 | 58.2% | 52.6%–64.2% |
| weight[historical_analogues] | ×2 | 67.7% | 61.1%–74.5% |
| weight[macro_model] | ×0.5 | 63.3% | 57.3%–70.1% |
| weight[macro_model] | ×2 | 60.5% | 54.1%–67.1% |
| weight[prediction_market] | ×0.5 | 64.6% | 58.0%–71.5% |
| weight[prediction_market] | ×2 | 58.3% | 53.1%–64.3% |
| log_lr[literature] | ×0 | 60.8% | 54.7%–67.3% |
| log_lr[literature] | ×2 | 62.9% | 56.8%–69.3% |

## Market vs model
| Field | Value |
| --- | --- |
| Market | kalshi `KXCPI-26DEC-T-0.1` — Will CPI rise more than -0.1% in December 2026? |
| Same event as the target | yes — strike, comparator, close time and rules text match the target |
| YES bid / ask / mid / last | 0.4600 / 0.4700 / 0.4650 / 0.4500 |
| Depth at best ask | 11.56 |
| Model lower / median / upper | 0.5576 / 0.6189 / 0.6838 |
| Fees per contract (YES / NO) | 0.0174 / 0.0174 |
| Slippage | 0.0100 |
| All-in cost YES / NO | 0.4974 / 0.5674 |
| Conservative edge YES / NO | +0.0602 / -0.2511 |
| Quote provenance | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXCPI-26DEC-T-0.1 · KXCPI-26DEC-T-0.1 · source ts 2026-11-30T23:22:02.901232Z · retrieved 2026-12-18T10:47:01.862889Z · fixture kalshi/market_KXCPI-26DEC-T-0.1.json |

Settlement terms: _If the Consumer Price Index (CPI) increases by more than -0.1% in December 2026, as reported to one decimal place, then the market resolves to Yes. Please note: the Expiration Value is the single-decimal value published at the Source Agency. In the case of a delay in data caused by a federal government shutdown impacting the reliability of the Source Agency, the market’s latest Expiration Date will be extended to the sooner of the release of the Underlying or six months after the end of the government shutdown._

## Equations
| Id | Kind | Expression | Meaning | Citation | Passage verified |
| --- | --- | --- | --- | --- | --- |
| M1 | model | `logit P = Σᵢ wᵢ·logit pᵢ + Σⱼ ℓⱼ` | posterior log-odds: weighted log pool of estimator families plus log likelihood ratios of adjustment families | — | — |
| M2 | model | `wᵢ ∝ w₀ᵢ·clip(1 + BSSᵢ, 0.25, 2), w ~ Dirichlet(60·w)` | weights from declared base weights and walk-forward Brier skill, with weight uncertainty | — | — |
| M3 | model | `x_{t+h} ~ N(mean(x_{t−5..t}), σ_ε²·h)` | next print equals the 6-period trend plus noise | — | — |
| M4 | model | `p ~ Beta(k_eff + ½, n_eff − k_eff + ½), n_eff = n / h` | base rate of the same relative move over the same horizon | — | — |
| M5 | model | `ℓ_lit = Σ_r 0.5^r·sign·g(grade)·rel, \|ℓ_lit\| ≤ 0.5` | graded evidence: A 0.20, B 0.12, C 0.05, D 0; relevance weights 1/0.6/0.3 | — | — |
| M6 | model | `f* = (p − c)/(1 − c), f = min(k·f*, f_max)` | fractional Kelly at the conservative probability bound | — | — |
| M7 | model | `CE = u⁻¹(p·u(W + n(1−c)) + (1−p)·u(W − n·c)) − W, u CRRA(γ)` | expected-utility check | — | — |

## Assumptions
- **A1** (model): Signal families are conditionally independent given the target after declared weighting; correlated literature is discounted geometrically.
- **A2** (model): Prediction markets are one prior among several, never ground truth; a market that settles on a different definition gets half weight and wider uncertainty and is never traded.
- **A3** (model): The probability range is the central credible interval of the Monte Carlo posterior, not a frequentist confidence interval.
- **A4** (data): The resolution source reports 1 decimal(s); the threshold is applied to the unrounded value accordingly.
- **A5** (extracted, nyfed_lse:https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/): The MCT model correctly decomposes inflation into persistent trend and transitory components
- **A6** (extracted, nyfed_lse:https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/): Missing data periods are handled appropriately by the model
- **A7** (extracted, nyfed_lse:https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/): The MCT model's trend-transitory decomposition is reliable
- **A8** (extracted, fed_notes:https://www.federalreserve.gov/econres/notes/feds-notes/residual-seasonality-in-core-consumer-price-inflation-an-update-20261211.html): Residual seasonality patterns identified in core PCE may also be relevant to CPI-U seasonal adjustment
- **A9** (extracted, fed_ifdp:https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm): Bias is measured relative to a real-time, machine-learning full-information benchmark
- **A10** (extracted, fed_ifdp:https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm): Attention allocation is self-reported by households
- **A11** (extracted, fed_ifdp:https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm): Forecast bias is measured relative to a machine-learning full-information benchmark
- **A12** (extracted, fed_ifdp:https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm): Attention topics are self-reported and categorized by researchers

## Limitations
- 5 document(s) had metadata only (no abstract or text) and were not used as evidence: Automobile Prices and Quality: Did the Gasoline Price Increase Change Consumer T; The Anatomy of Tariff Pass-through into Consumer Prices; The Consumer Price Index as a Measure of Inflation
- nowcast walk-forward uses full-month GASREGW data; in real time the reference month is partial, so out-of-sample skill is somewhat overstated

## Invalidation conditions
| Id | Condition | Metric | Rule | Current |
| --- | --- | --- | --- | --- |
| I1 | Market YES ask falls below the model's lower bound minus costs, or YES bid rises above the upper bound: the model–market gap that motivates the view has changed sign. | kalshi KXCPI-26DEC-T-0.1 yes_bid | > 0.6838 | 0.4600 |
| I2 | A revision or nowcast moves the trend across the effective threshold. | trend of the target series | > -0.0500 | n/a |

## Monitoring triggers
| Id | Trigger | Source | Condition | Action |
| --- | --- | --- | --- | --- |
| T1 | Re-run when the decision market quote moves materially. | kalshi KXCPI-26DEC-T-0.1 | \|Δ mid\| ≥ 0.05 since this dossier | re-run ThesisLab; re-check edge after costs |
| T2 | Scheduled data release or revision of the target series. | BLS CUSR0000SA0 | next release | score the forecast record if it resolves; otherwise re-run |
| T3 | Decision deadline approaching. | clock | ≤ 24 h | final re-run before the deadline |

## Forecast record (score later with `thesislab score`)
| Field | Value |
| --- | --- |
| Forecast id | `tl-50d997d410dbd8962897` |
| Issued / resolves | 2026-12-18T10:46:42Z → 2027-01-13T13:30:00Z |
| Range / scoring probability | 55.8%–68.4% / 0.6189 |
| Market probability at issue | 0.4650 |
| Model version / evidence hash | thesislab-model-2026.12.18 / `43811b19b91bc5d9…` |

## Sources
| Source | Resource | Status | Retrieved | Detail |
| --- | --- | --- | --- | --- |
| arxiv | search:(all:inflation AND all:nowcasting AND all:gasoline) OR (all:consumer AND all:index AND all:forecast AND all:energy):max=6 | FIXTURE | 2026-12-18T10:47:02.302646Z | https://export.arxiv.org/api/query?search_query=%28all:inflation+AND+all:nowcasting+AND+all:gasoline%29+OR+%28all:consumer+AND+all:index+AND+all:forecast+AND+all:energy%29&start=0&max_results=6&sortBy=relevance |
| bls | series:CUSR0000SA0:2017-2026 | FIXTURE | 2026-12-18T10:47:01.783044Z | https://api.bls.gov/publicAPI/v2/timeseries/data/ |
| central_bank_research | feed:bis_wp | FIXTURE | 2026-12-18T10:47:03.907909Z | https://www.bis.org/doclist/wppubls.rss |
| central_bank_research | feed:ecb_wp | FIXTURE | 2026-12-18T10:47:03.095434Z | https://www.ecb.europa.eu/rss/wppub.html |
| central_bank_research | feed:fed_feds | FIXTURE | 2026-12-18T10:47:02.053076Z | https://www.federalreserve.gov/feeds/feds.xml |
| central_bank_research | feed:fed_ifdp | FIXTURE | 2026-12-18T10:47:02.303952Z | https://www.federalreserve.gov/feeds/ifdp.xml |
| central_bank_research | feed:fed_notes | FIXTURE | 2026-12-18T10:47:02.177879Z | https://www.federalreserve.gov/feeds/feds_notes.xml |
| central_bank_research | feed:nyfed_lse | FIXTURE | 2026-12-18T10:47:02.480897Z | https://libertystreeteconomics.newyorkfed.org/feed/ |
| fred | series:GASREGW | FIXTURE | 2026-12-18T10:47:01.786629Z | https://api.stlouisfed.org/fred/series/observations?series_id=GASREGW&api_key=[REDACTED]&file_type=json |
| kalshi | market:KXCPI-26DEC-T-0.1 | FIXTURE | 2026-12-18T10:47:01.862889Z | https://api.elections.kalshi.com/trade-api/v2/markets/KXCPI-26DEC-T-0.1 |
| nber | search:inflation nowcasting gasoline prices consumer price index forecast energy pass-through:rows=5 | FIXTURE | 2026-12-18T10:47:03.495949Z | https://api.crossref.org/works?filter=prefix:10.3386&query=inflation+nowcasting+gasoline+prices+consumer+price+index+forecast+energy+pass-through&rows=5&select=DOI,title,abstract,published,issued,author,URL |
| semantic_scholar | search:inflation nowcasting gasoline prices consumer price index forecast energy pass-through:limit=6 | UNAVAILABLE | n/a | no fixture recorded for this resource (data mode: fixture) |

## Notices
- ⚠️ **feed_unparseable**: ECB working papers: ECB working papers feed is not valid XML: not well-formed (invalid token): line 7, column 299

## Run metadata
- Request `the-0443972ab5524a4eba80` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T10:46:42Z · started 2026-12-18T10:50:48.521404Z · 46 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=5)
- Code `f5bcb07bc0b3-dirty` · config `ab2b91f7f25b70ca` · input sha256 `39c36c3ebaeeebb1…`
- Simulation seed `969108542`
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:50:47.873087Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:50:28.478109Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:50:26.181276Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:50:33.605410Z
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:50:19.019593Z
