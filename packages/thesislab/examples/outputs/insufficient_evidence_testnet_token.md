# ThesisLab research dossier

**Status:** `INSUFFICIENT_EVIDENCE` · **Question:** Will the Riverbit testnet RBT token trade above 150 before January 8, 2027?

## Forecast
**Insufficient evidence.** No estimator family could form a probability from the allowed sources. ThesisLab does not guess; see notices for what is missing.

## Paper decision
**No position.**
- no paper decision was requested

## Analyst summary
_Narrative not_applicable: no probability was formed, so no narrative was written_

## Target definition
| Field | Value |
| --- | --- |
| Resolution definition | Riverbit testnet RBT mark price exceeds 150 at any time before 2027-01-08T00:00:00Z. |
| Observable | none |
| Comparator / threshold | > 150 testnet USD |
| Effective threshold (after reported rounding) | 150 |
| Resolution time / source | 2027-01-08T00:00:00Z · Riverbit testnet metaAndAssetCtxs markPx |
| Horizon | 493.2 h |
| Fields proposed by the model (code-verified) | none |

Ambiguities flagged: 'Riverbit testnet' is not a widely known or publicly documented exchange; resolution source clarity depends on the availability and reliability of the Riverbit testnet metaAndAssetCtxs markPx endpoint.; Whether the mark price must be sustained above 150 or merely touch it once ('at any time') — the target description suggests any single observation suffices.; Testnet tokens typically have no real economic value; price dynamics may be driven by artificial liquidity, test participants, or manipulative behavior rather than genuine market forces.; It is unclear what order book depth or trading volume underpins the mark price, making it susceptible to anomalous prints.; No specification of how frequently the mark price is sampled or whether there is a minimum duration above the threshold.

Competing hypotheses: (model-suggested) Low liquidity on the testnet allows a single participant to push the mark price above 150 through a large or manipulative order.; (model-suggested) The testnet remains inactive or thinly traded enough that the mark price stays near current levels and never reaches 150.; (model-suggested) A coordinated testnet event, airdrop, or promotional campaign drives speculative activity that pushes the price above 150.; (model-suggested) Technical issues or resets on the Riverbit testnet cause the mark price data to become unreliable or unavailable, leaving the question unresolvable.

## Signal families
| Family | Role | Status | Weight | Output | Rationale / reason | Method |
| --- | --- | --- | --- | --- | --- | --- |
| market_model | estimator | not_applicable | 0.000 | — | target is not a price level observed on Binance or FRED | — |
| macro_model | estimator | not_applicable | 0.000 | — | target is not a transformed macro print | — |
| prediction_market | estimator | not_applicable | 0.000 | — | prediction_markets family not allowed | — |
| historical_analogues | estimator | not_applicable | 0.000 | — | historical_analogues family not allowed | — |
| funding_liquidity | adjustment | not_applicable | — | — | no perpetual venues supplied | — |
| physical_constraints | adjustment | not_applicable | — | — | physical family not allowed | — |
| literature | adjustment | unavailable | — | — | no relevant evidence extracted | — |
| company_industry | adjustment | not_applicable | — | — | company family not allowed | — |
| prior | estimator | not_applicable | 0.000 | — | no prior supplied | — |

## Evidence table
_No literature or company evidence was extracted._


## Equations
| Id | Kind | Expression | Meaning | Citation | Passage verified |
| --- | --- | --- | --- | --- | --- |
| M1 | model | `logit P = Σᵢ wᵢ·logit pᵢ + Σⱼ ℓⱼ` | posterior log-odds: weighted log pool of estimator families plus log likelihood ratios of adjustment families | — | — |
| M2 | model | `wᵢ ∝ w₀ᵢ·clip(1 + 2·BSSᵢ, 0.1, 2)·sᵢ, w ~ Dirichlet(60·w)` | declared base weight × walk-forward Brier-skill multiplier (losses penalised twice as hard as gains are rewarded) × market scale sᵢ (prediction markets only: same-event factor × liquidity clip(log₁₀(volume+1)/4, 0.5, 1.5)), with Dirichlet weight uncertainty | — | — |

## Assumptions
- **A1** (model): Signal families are conditionally independent given the target after declared weighting; correlated literature is discounted geometrically.
- **A2** (model): Prediction markets are one prior among several, never ground truth; a market that resolves at a different time is context only, and one that settles on a different definition at the same time gets half weight and wider uncertainty; neither is ever traded.
- **A3** (model): The probability range is the central credible interval of the Monte Carlo posterior, not a frequentist confidence interval.

## Limitations
- evidence extraction skipped: no observable, market or prior is available to the allowed source families, so literature alone cannot form a probability

## Invalidation conditions
_None computable from the available families._

## Monitoring triggers
| Id | Trigger | Source | Condition | Action |
| --- | --- | --- | --- | --- |
| T1 | Decision deadline approaching. | clock | ≤ 24 h | final re-run before the deadline |

## Sources
| Source | Resource | Status | Retrieved | Detail |
| --- | --- | --- | --- | --- |
| arxiv | search:(all:riverbit AND all:rbt AND all:token):max=6 | FIXTURE | 2026-12-18T10:46:59.945152Z | https://export.arxiv.org/api/query?search_query=%28all:riverbit+AND+all:rbt+AND+all:token%29&start=0&max_results=6&sortBy=relevance |
| nber | search:Riverbit RBT token price:rows=5 | FIXTURE | 2026-12-18T10:47:00.518133Z | https://api.crossref.org/works?filter=prefix:10.3386&query=Riverbit+RBT+token+price&rows=5&select=DOI,title,abstract,published,issued,author,URL |
| semantic_scholar | search:Riverbit RBT token price:limit=6 | UNAVAILABLE | n/a | no fixture recorded for this resource (data mode: fixture) |

## Notices
- ⛔ **insufficient_evidence**: No estimator family could produce a probability from the allowed sources; ThesisLab does not guess. Allow more source families or supply an observable or a market.

## Run metadata
- Request `the-d2e74be6b25448548db8` · thesislab 0.1.0 · schema thesislab.v1
- As of 2026-12-18T10:46:42Z · started 2026-12-18T11:12:41.617641Z · 3 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=1)
- Code `1e754bde557a-dirty` · config `adbb92ccd5046d09` · input sha256 `7e167580442a4b05…`
- Simulation seed `2115401088`
  - inference `thesislab.frame_question` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:50:06.410534Z
