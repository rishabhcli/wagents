# ThesisLab research dossier

**Status:** `PARTIAL` · **Question:** Will US CPI-U (seasonally adjusted) rise by more than -0.1% month over month in December 2026, as Kalshi market KXCPI-26DEC-T-0.1 resolves?
**Hypothesis:** After a negative November print, energy-led disinflation keeps December CPI at or below -0.1% month over month.

## Forecast
**P(target resolves YES): 50.3% – 64.8% (median 57.1%, 90% interval)** — interval width 14.5%, within the acceptable width.
Model-averaging alternative (linear pool): 47.8% – 58.7% (median 53.1%, 90% interval).
Method: Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; 20000 seeded Monte Carlo draws (seed 969108542).

## Paper decision
**No position.**
- edge_after_costs: best conservative edge 0.0057 vs required 0.03
- demonstrated_skill: no non-market estimator beats the base rate out of sample beyond noise (one-sided Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: macro_model BSS -0.049 (Brier 0.0622 vs 0.0593, difference +0.0029 ± 0.0146 SE over ~81 effective cases; not significant)

| Check | Passed | Detail |
| --- | --- | --- |
| interval_width | yes | width 0.145 vs acceptable 0.350 |
| decision_deadline | yes | as_of 2026-12-18T10:46:42+00:00 vs deadline 2027-01-12T21:00:00+00:00 |
| same_event | yes | strike, comparator, close time and rules text match the target |
| market_open | yes | closes 2027-01-13T13:29:00+00:00 |
| edge_after_costs | **no** | best conservative edge 0.0057 vs required 0.03 |
| demonstrated_skill | **no** | no non-market estimator beats the base rate out of sample beyond noise (one-sided Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: macro_model BSS -0.049 (Brier 0.0622 vs 0.0593, difference +0.0029 ± 0.0146 SE over ~81 effective cases; not significant) |

## Analyst summary (model-written, every number checked against computed facts)
The model estimates a 50–65% probability (median ~57%) that US CPI-U will rise more than -0.1% MoM in December 2026, leaning YES. However, the forecast lean conflicts with the macro model (39.2%) and the prediction market mid (46.5%), which both sit well below 50%. Historical analogues strongly support YES (93.2%), but the blended estimate's edge over the Kalshi ask (0.6%) falls far short of the 3% required threshold, and the macro model shows no demonstrated out-of-sample skill (BSS -0.049, not significant over ~81 cases). Decision: no position. The 90% probability range width of 0.145 is well within the 0.35 acceptable width, indicating adequate precision.

The root node encompasses all simulated states and produces a 90% credible range of 50.3%–64.8% (median 57.1%). This blends three active families: prediction market (weight 0.47, median 46.5%), macro model (weight 0.341, median 39.2%), and historical analogues (weight 0.189, median 93.2%). The wide dispersion across families drives the moderate median.

The low macro-model branch (probability 1/3) captures adverse macro conditions. The range narrows slightly to 48.6%–62.7% (median 55.2%), reflecting a scenario where the macro driver's decline pulls the probability lower. Even in this branch, historical analogues' strong base rate keeps the median above 50%.

The base macro-model branch (probability 1/3) produces a 51.0%–64.4% range (median 56.9%), closely matching the overall root node. This represents the central macro scenario where the driver change of -10.25% yields a nowcast of -0.106 against an effective threshold of -0.050.

The high macro-model branch (probability 1/3) reflects favorable macro conditions with a range of 52.9%–66.3% (median 58.9%). This is the most supportive scenario for YES resolution, though even here the median remains well below the 93.2% implied by historical analogues alone.

The two strongest sources of evidence against the YES lean are the macro model and the prediction market. The macro model (family weight 0.341) estimates only a 39.2% probability of YES, driven by a -10.25% driver change in the first 2 observations of the December 2026 reference period, producing a nowcast of -0.106 against an effective threshold of -0.050 (family detail: slope 0.041, residual SD 0.197). Critically, walk-forward testing shows the macro model has negative Brier skill of -0.049 (Brier 0.0622 vs baseline 0.0593, difference +0.0029 ± 0.0146 SE over ~81 effective cases), meaning it has not demonstrated out-of-sample skill against an expanding-window base rate. The prediction market (weight 0.47, the highest-weighted family) prices YES at a mid of 46.5% (bid 0.46 / ask 0.47 on Kalshi KXCPI-26DEC-T-0.1), substantially below the blended median of 57.1%. Since the macro model lacks proven skill and the market price anchors nearly half the blend's weight below 50%, the case for a confident YES lean is substantially weakened.

Three invalidation conditions (I1, I2, I3) could change the view. Per I1, if the Kalshi YES ask falls below 0.4457 (currently 0.47), a YES edge after costs would open. Per I2, if the YES bid rises above 0.7057 (currently 0.46), a NO edge after costs would open. Per I3, if a data revision or nowcast moves the trend of the target series above -0.05 (current value not available), it would shift the macro model's signal. Additionally, if the macro model demonstrated statistically significant out-of-sample skill (currently BSS is -0.049 and not significant), or if additional directional evidence beyond E2 emerged altering the literature family's log-likelihood ratio (currently 0.015 from 1 item), the blend could shift materially. A substantial move in the prediction market mid away from 46.5% would also re-weight the overall estimate given its dominant 0.47 weight.

## Target definition
| Field | Value |
| --- | --- |
| Resolution definition | BLS CPI-U all items, seasonally adjusted (series CUSR0000SA0), December 2026 month-over-month percent change, as reported to one decimal place, is greater than -0.1%. |
| Observable | bls `CUSR0000SA0` (pct_change_mom, monthly) |
| Comparator / threshold | > -0.1 percent |
| Effective threshold (after reported rounding) | -0.05 |
| Resolution time / source | 2027-01-13T13:30:00Z · BLS CPI news release, seasonally adjusted all-items CPI-U, as referenced by Kalshi KXCPI |
| Horizon | 626.7 h |
| Fields proposed by the model (code-verified) | none |

Ambiguities flagged: Whether 'increases by more than -0.1%' means strictly greater than -0.1% or greater than or equal to -0.1% (the market text says 'more than', implying strict inequality); Seasonal-factor revisions could change the reported value after initial publication; resolution appears to use the first-published figure; A federal government shutdown could delay publication and extend the expiration date, shifting the resolution timeline; The target description specifies series CUSR0000SA0 but the Kalshi rules text does not explicitly name the series; it references the BLS CPI broadly

Competing hypotheses: Shelter and core services inflation offset the energy decline in December; Seasonal-factor revisions move the reported December print; (model-suggested) Shelter and core services inflation offset the energy decline in December, pushing MoM CPI above -0.1%; (model-suggested) Seasonal-factor revisions move the reported December print relative to expectations; (model-suggested) Energy-led disinflation keeps December CPI at or below -0.1% month over month; (model-suggested) A broad-based demand slowdown reinforces the energy decline, pulling CPI further negative

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | not_applicable | 0.000 | — | target is not a price level observed on Binance or FRED | — |
| macro_model | estimator | used | 0.341 | 31.5% – 47.4% (median 39.2%, 90% interval) | driver change -10.25% in 2026-12 (first 2 obs) → nowcast -0.106 (slope 0.0408, residual sd 0.197) vs effective threshold -0.050 | nowcast regression: target change = a + b × driver change (same month, first 2 driver observation(s) of each month), last 60 months; prediction-interval and parameter uncertainty sampled |
| prediction_market | estimator | used | 0.470 | 42.4% – 50.6% (median 46.5%, 90% interval) | mid of bid 0.460 / ask 0.470 [kalshi KXCPI-26DEC-T-0.1; same event: True — strike, comparator, close time and rules text match the target] | market-implied probability (mid); spread mapped to logit uncertainty; treated as one prior, not truth |
| historical_analogues | estimator | used | 0.189 | 88.2% – 96.2% (median 93.2%, 90% interval) | 109 of 117 historical prints met the condition | Beta-Jeffreys posterior on the historical frequency of prints meeting the condition |
| funding_liquidity | adjustment | not_applicable | — | — | no perpetual venues supplied | — |
| physical_constraints | adjustment | not_applicable | — | — | physical family not allowed | — |
| literature | adjustment | used | — | log LR +0.015 (range 0.007…0.022) | 1 directional evidence item(s) from E2 | Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5 |
| company_industry | adjustment | not_applicable | — | — | company family not allowed | — |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

### Data inputs and provenance
| Family | Input | Value | Unit | Provenance |
| --- | --- | --- | --- | --- |
| macro_model | latest pct_change_mom | -0.083 | percent | bls [FIXTURE] · https://api.bls.gov/publicAPI/v2/timeseries/data/ · source ts 2026-11-01T00:00:00Z · retrieved 2026-12-18T10:47:01.783044Z · fixture bls/series_CUSR0000SA0_2017-2026.json |
| macro_model | GASREGW change in 2026-12 (first 2 observation(s)) | -10.2487 | percent | fred [FIXTURE] · https://api.stlouisfed.org/fred/series/observations?series_id=GASREGW&api_key=[REDACTED]&file_type=json · source ts 2026-12-14T00:00:00Z · retrieved 2026-12-18T10:47:01.786629Z · fixture fred/series_GASREGW.json |
| prediction_market | kalshi KXCPI-26DEC-T-0.1 mid | 0.465 | probability | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXCPI-26DEC-T-0.1 · KXCPI-26DEC-T-0.1 · retrieved 2026-12-18T10:47:01.862889Z · fixture kalshi/market_KXCPI-26DEC-T-0.1.json |
| historical_analogues | history_prints | 117 | prints | bls [FIXTURE] · https://api.bls.gov/publicAPI/v2/timeseries/data/ · source ts 2026-11-01T00:00:00Z · retrieved 2026-12-18T10:47:01.783044Z · fixture bls/series_CUSR0000SA0_2017-2026.json |

## Walk-forward evaluation
| Family | Cases | Window | Brier | Log loss | Baseline | Baseline Brier | Brier skill | Difference ± SE (effective cases) | Beyond noise | Positives |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| macro_model | 81 | 2020-02 → 2026-11 (monthly prints; rolling 60-month refit; driver GASREGW limited to the first 2 observation(s) of each month, as at as_of) | 0.0622 | 0.2126 | expanding-window base rate | 0.0593 | -0.049 | +0.0029 ± 0.0146 (~81) | no | 76 |

## Evidence table
| Id | Family | Grade | Direction | Type | Claim (model extraction) | Verified passage | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | literature | D ⚠ | supports | descriptive / structural_model | The MCT model estimates that the aggregate inflation trend for December 2025 stands at 2.83 percent, up from 2.55 percent in September 2025, indicating persistent underlying inflation pressures. _(caveat: the claim states 2025, which the quoted passage does not; graded D (no weight) because the period it describes is not established by the source text)_ | “Once the full data set is used, the aggregate trend for December stands at 2.83 percent, an increase from 2.55 percent in September.” | Seeing Through the Shutdown’s Missing Inflation Data (2026) https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/ [summary] |
| E2 | literature | C | supports | descriptive / structural_model | The apparent deceleration in price pressures seen in November's fragmented data was largely transitory and reversed when December data were integrated. | “while the fragmented data from November initially signaled a deceleration in price pressures, the integration of December data indicates that these reductions were largely transitory.” | Seeing Through the Shutdown’s Missing Inflation Data (2026) https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/ [summary] |
| E3 | literature | C | neutral | descriptive / descriptive_statistics | The monthly index for core PCE prices shows suspected residual seasonality after seasonal adjustment, which is relevant to understanding potential seasonal distortions in related consumer price indices like CPI-U. | “The monthly index for core PCE prices, which is only available on a seasonally-adjusted basis, is one macroeconomic time series suspected of showing residual seasonality.” | FEDS Note: Residual Seasonality in Core Consumer Price Inflation: An Update (2026) https://www.federalreserve.gov/econres/notes/feds-notes/residual-seasonality-in-core-consumer-price-inflation-an-update-20261211.html [summary] |
| E4 | literature | A | neutral | causal / quasi_experimental | Attention allocation to unfavorable news increases household inflation expectation bias, while attention to favorable news decreases it, with past and present attention accounting for up to 70% of observed forecast bias. | “Shifting attention toward unfavorable (favorable) economic news increases (decreases) forecast bias substantially, while dropping attention to an unfavorable topic has little effect. ... We find that past and present attention to news together account for up to 70 percent of observed forecast bias, with the current attention component rising sharply during recessions and large negative news events.” | IFDP Paper: Attention Allocation and Belief Distortions (2026) https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm [summary] |
| E5 | literature | C | neutral | descriptive / quasi_experimental | The largest increases in inflation forecast bias come not from inflation news itself but from attention to unfavorable social, political, and geopolitical narratives. | “The largest bias increases come not from inflation news itself, but from attention to unfavorable social, political, and geopolitical narratives.” | IFDP Paper: Attention Allocation and Belief Distortions (2026) https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm [summary] |

Interpretation (model, kept separate from the evidence):
- E1: An underlying inflation trend of 2.83% annualized suggests monthly inflation readings are more likely to be positive (roughly +0.2% per month), making it very likely that any given month's CPI m/m change exceeds -0.1%. However, this pertains to a different period than the December 2026 target.
- E2: The finding that apparent disinflation was transitory rather than persistent suggests underlying inflation remains firm, which contextually supports the view that monthly CPI readings are unlikely to fall below -0.1%. However, this is about a different time period than the target.
- E3: The document addresses residual seasonality in seasonally adjusted consumer price data. While it focuses on core PCE rather than CPI-U, the concept of residual seasonality in price indices is methodologically relevant to understanding potential seasonal patterns in the CPI-U series that is the target. However, the available text provides no directional evidence on whether December 2026 CPI-U MoM change will exceed -0.1%.
- E4: This finding describes how consumer inflation expectations diverge from a rational benchmark due to attention allocation. It informs the mechanism of inflation expectation formation but does not directly bear on whether December 2026 CPI-U MoM will exceed -0.1%. It is relevant only as context for understanding survey-based inflation expectations, not realized inflation.
- E5: This suggests that inflation expectation bias is driven more by non-economic sentiment than by inflation-specific news. This is relevant to understanding why consumer inflation expectations may diverge from actual CPI outcomes but does not inform the direction of actual December 2026 CPI-U.

**Strongest evidence against the forecast's lean (YES, median 57.1%):** macro_model, prediction_market

## Scenario tree
- **S1 all simulated states** — branch probability 100.0%; P(event) 50.3% – 64.8% (median 57.1%, 90% interval); condition: unconditional posterior
  - **S1.1 low macro model** — branch probability 33.3%; P(event) 48.6% – 62.7% (median 55.1%, 90% interval); condition: macro_model draw in its lowest tercile
  - **S1.2 base macro model** — branch probability 33.3%; P(event) 51.0% – 64.4% (median 56.9%, 90% interval); condition: macro_model draw in its middle tercile
  - **S1.3 high macro model** — branch probability 33.3%; P(event) 52.9% – 66.3% (median 58.9%, 90% interval); condition: macro_model draw in its highest tercile

## Ablation (remove one family at a time)
| Removed | Median | Interval | Width | Δ width | Decision | Changed |
| --- | --- | --- | --- | --- | --- | --- |
| historical_analogues | 43.8% | 39.4%–48.0% | 8.6% | -6.0% | no_position | no |
| macro_model | 65.8% | 58.5%–73.5% | 15.0% | +0.5% | no_position | no |
| prediction_market | 66.0% | 56.1%–75.1% | 19.0% | +4.5% | no_position | no |
| literature | 56.8% | 49.9%–64.5% | 14.5% | -0.0% | no_position | no |

## Sensitivity
| Parameter | Change | Median | Interval |
| --- | --- | --- | --- |
| weight[historical_analogues] | ×0.5 | 51.1% | 45.3%–57.7% |
| weight[historical_analogues] | ×2 | 65.8% | 58.0%–74.1% |
| weight[macro_model] | ×0.5 | 60.6% | 53.6%–68.3% |
| weight[macro_model] | ×2 | 52.6% | 45.7%–60.3% |
| weight[prediction_market] | ×0.5 | 60.2% | 52.2%–68.7% |
| weight[prediction_market] | ×2 | 53.8% | 48.1%–60.5% |
| log_lr[literature] | ×0 | 56.8% | 49.9%–64.5% |
| log_lr[literature] | ×2 | 57.5% | 50.7%–65.1% |

## Market vs model
| Field | Value |
| --- | --- |
| Market | kalshi `KXCPI-26DEC-T-0.1` — Will CPI rise more than -0.1% in December 2026? |
| Same event as the target | yes — strike, comparator, close time and rules text match the target |
| YES bid / ask / mid / last | 0.4600 / 0.4700 / 0.4650 / 0.4500 |
| Depth at best ask | 11.56 |
| Model lower / median / upper | 0.5031 / 0.5706 / 0.6483 |
| Fees per contract (YES / NO) | 0.0174 / 0.0174 |
| Slippage | 0.0100 |
| All-in cost YES / NO | 0.4974 / 0.5674 |
| Conservative edge YES / NO | +0.0057 / -0.2157 |
| Quote provenance | kalshi [FIXTURE] · https://api.elections.kalshi.com/trade-api/v2/markets/KXCPI-26DEC-T-0.1 · KXCPI-26DEC-T-0.1 · retrieved 2026-12-18T10:47:01.862889Z · fixture kalshi/market_KXCPI-26DEC-T-0.1.json |

Settlement terms: _If the Consumer Price Index (CPI) increases by more than -0.1% in December 2026, as reported to one decimal place, then the market resolves to Yes. Please note: the Expiration Value is the single-decimal value published at the Source Agency. In the case of a delay in data caused by a federal government shutdown impacting the reliability of the Source Agency, the market’s latest Expiration Date will be extended to the sooner of the release of the Underlying or six months after the end of the government shutdown._

## Equations
| Id | Kind | Expression | Meaning | Citation | Passage verified |
| --- | --- | --- | --- | --- | --- |
| M1 | model | `logit P = Σᵢ wᵢ·logit pᵢ + Σⱼ ℓⱼ` | posterior log-odds: weighted log pool of estimator families plus log likelihood ratios of adjustment families | — | — |
| M2 | model | `wᵢ ∝ w₀ᵢ·clip(1 + 2·BSSᵢ, 0.1, 2)·sᵢ, w ~ Dirichlet(60·w)` | declared base weight × walk-forward Brier-skill multiplier (losses penalised twice as hard as gains are rewarded) × market scale sᵢ (prediction markets only: same-event factor × liquidity clip(log₁₀(volume+1)/4, 0.5, 1.5)), with Dirichlet weight uncertainty | — | — |
| M3 | model | `Δy_m = a + b·Δx_m + ε, ε ~ N(0, s²)` | nowcast: the target's change regressed on the same-month change of a higher-frequency driver; prediction-interval and parameter uncertainty sampled | — | — |
| M4 | model | `p ~ Beta(k_eff + ½, n_eff − k_eff + ½), n_eff = n / h` | base rate of the same relative move over the same horizon | — | — |
| M5 | model | `ℓ_lit = Σ_r 0.5^r·sign·g(grade)·rel, \|ℓ_lit\| ≤ 0.5` | graded evidence: A 0.20, B 0.12, C 0.05, D 0; relevance weights 1/0.6/0.3 | — | — |
| M6 | model | `f* = (p − c)/(1 − c), f = min(k·f*, f_max)` | fractional Kelly at the conservative probability bound | — | — |
| M7 | model | `CE = u⁻¹(p·u(W + n(1−c)) + (1−p)·u(W − n·c)) − W, u CRRA(γ)` | expected-utility check | — | — |

## Assumptions
- **A1** (model): Signal families are conditionally independent given the target after declared weighting; correlated literature is discounted geometrically.
- **A2** (model): Prediction markets are one prior among several, never ground truth; a market that resolves at a different time is context only, and one that settles on a different definition at the same time gets half weight and wider uncertainty; neither is ever traded.
- **A3** (model): The probability range is the central credible interval of the Monte Carlo posterior, not a frequentist confidence interval.
- **A4** (data): The resolution source reports 1 decimal(s); the threshold is applied to the unrounded value accordingly.
- **A5** (extracted, nyfed_lse:https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/): The MCT model correctly decomposes inflation into persistent trend and transitory components
- **A6** (extracted, nyfed_lse:https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/): Missing data are handled appropriately by the model's framework
- **A7** (extracted, nyfed_lse:https://libertystreeteconomics.newyorkfed.org/2026/02/seeing-through-the-shutdowns-missing-inflation-data/): MCT model's decomposition into trend and transitory components is reliable
- **A8** (extracted, fed_notes:https://www.federalreserve.gov/econres/notes/feds-notes/residual-seasonality-in-core-consumer-price-inflation-an-update-20261211.html): Residual seasonality in core PCE prices may imply analogous issues in other seasonally adjusted price indices
- **A9** (extracted, fed_ifdp:https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm): Inflation expectation bias is measured relative to a real-time machine-learning full-information benchmark
- **A10** (extracted, fed_ifdp:https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm): Attention allocation is self-reported by households
- **A11** (extracted, fed_ifdp:https://www.federalreserve.gov/econres/ifdp/attention-allocation-and-belief-distortions.htm): News topics are classifiable into inflation vs. social/political/geopolitical categories

## Limitations
- 5 document(s) had metadata only (no abstract or text) and were not used as evidence: Automobile Prices and Quality: Did the Gasoline Price Increase Change Consumer T; The Anatomy of Tariff Pass-through into Consumer Prices; The Consumer Price Index as a Measure of Inflation

## Invalidation conditions
| Id | Condition | Metric | Rule | Current |
| --- | --- | --- | --- | --- |
| I1 | A YES edge after costs opens: the ask falls far enough below the model's lower bound. (current fees and slippage, required edge included) | kalshi KXCPI-26DEC-T-0.1 yes_ask | < 0.4457 | 0.4700 |
| I2 | A NO edge after costs opens: the bid rises far enough above the model's upper bound. (current fees and slippage, required edge included) | kalshi KXCPI-26DEC-T-0.1 yes_bid | > 0.7057 | 0.4600 |
| I3 | A revision or nowcast moves the trend across the effective threshold. | trend of the target series | > -0.0500 | n/a |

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
| Range / scoring probability | 50.3%–64.8% / 0.5706 |
| Market probability at issue | 0.4650 |
| Model version / evidence hash | thesislab-model-2026.12.18 / `6e8f706b6c75b0f9…` |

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
- ℹ️ **claim_period_unsupported**: E1: the claim states 2025, which the quoted passage does not; graded D (no weight) because the period it describes is not established by the source text

## Run metadata
- Request `the-333dfff466ce4d3a9ca2` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T10:46:42Z · started 2026-12-18T11:12:41.630081Z · 48 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=5)
- Code `1e754bde557a-dirty` · config `adbb92ccd5046d09` · input sha256 `39c36c3ebaeeebb1…`
- Simulation seed `969108542`
  - inference `thesislab.dossier_narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:11:46.088906Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:11:13.655538Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:11:09.752193Z
  - inference `thesislab.extract_evidence` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T11:11:24.671527Z
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:50:19.019593Z
