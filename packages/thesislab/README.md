# ThesisLab

Research and decision engine for investment questions. A request states a falsifiable target, the
sources it may use and optionally a paper decision. ThesisLab draws on papers, central-bank
research, FRED, BLS, EIA, NOAA, Kalshi, Polymarket, 1024EX, Binance, OKX, Riverbit funding and
opt-in Glasser news. It returns a `thesislab.v1` dossier with:

- a probability **range** from skill-weighted signal families
- walk-forward Brier and log-loss scores against the base rate, with a significance test
- evidence passages verified verbatim against their sources
- scenarios, ablation and sensitivity
- a model-versus-market comparison after fees and slippage
- a paper call that trades only on proven skill
- invalidation conditions and monitoring triggers
- a forecast record that `thesislab score` can score later

All numbers are deterministic Python. Claude on Bedrock frames the question, extracts evidence and
writes the narrative, and each of those outputs is checked. Paper-only: no orders, no wallet.

Full documentation (contracts, methodology and equations, sources and live status, examples,
limitations): [`docs/thesislab.md`](../../docs/thesislab.md).

```bash
uv run thesislab --data-mode fixture --inference-mode fixture demo   # offline replay of real recordings
uv run thesislab --data-mode live --inference-mode live run --request my_request.json
uv run thesislab score                                               # list and score forecast records
uv run thesislab serve --port 8102                                   # HTTP API, /docs for OpenAPI
uv run thesislab agent --port 8002                                   # local uAgent (chat + typed)
uv run thesislab schema request                                      # JSON Schema
```

Layout:

| path | contents |
| --- | --- |
| `src/thesislab/schemas.py` | `thesislab.v1` request/response models |
| `src/thesislab/adapters/` | papers, central-bank feeds, official data, weather, markets, exchanges, Glasser (all via the core source gateway) |
| `src/thesislab/model/` | `stats` (log-odds, scoring, effective thresholds), `families`, `combine` (Monte Carlo pooling, ablation, scenarios), `walkforward`, `decision` (fees, Kelly, CRRA) |
| `src/thesislab/prompts.py`, `pipeline.py` | Bedrock tasks (frame, extract, narrate) and orchestration |
| `src/thesislab/render.py`, `service.py`, `cli.py`, `forecasts.py` | Markdown dossier, service and validation, CLI (ports 8102/8002, `score` verb), forecast store |
| `examples/requests`, `examples/outputs` | example requests (incl. `invalid_*`) and fixture-mode outputs |
| `fixtures/sources`, `fixtures/inference` | recorded real payloads and recorded real model outputs |
| `scripts/record_fixtures.py` | two-pass recorder (sources first, then model outputs, then offline regeneration) |
| `tests/` | unit, contract, failure and end-to-end tests (fixture mode, no network) |
