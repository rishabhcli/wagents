# MarketGrid

Multi-venue market snapshots for trading agents: perps, spot, oracles and prediction markets
(Riverbit testnet, 1024EX, Kalshi, Polymarket, Binance, OKX, Chainlink, Agentverse, Glasser) in
one normalised `marketgrid.v1` response where every number carries its source, endpoint,
retrieval and source time, units, symbol mapping, confidence and provenance. MarketGrid flags
stale, conflicting and non-comparable feeds against a robust consensus, interprets event-contract
settlement rules with verified verbatim quotes, states exact invalidation conditions and gives an
explicit sufficient / insufficient-evidence verdict. Read-only: no orders, no wallet.

Full documentation (contract tables, sources and live status, methods, examples, limitations):
[`docs/marketgrid.md`](../../docs/marketgrid.md).

```bash
uv run marketgrid --data-mode fixture --inference-mode fixture demo        # offline replay of real recordings
uv run marketgrid --data-mode live --inference-mode live ask "BTC funding on OKX vs 1024EX?"
uv run marketgrid serve --port 8101                                         # HTTP API, /docs for OpenAPI
uv run marketgrid agent --port 8001                                         # local uAgent (chat + typed)
uv run marketgrid schema request                                            # JSON Schema
```

Layout:

| path | contents |
| --- | --- |
| `src/marketgrid/schemas.py` | `marketgrid.v1` request/response models |
| `src/marketgrid/registry.py` | assets, venues, symbol normalisation, settlement-source names |
| `src/marketgrid/adapters/` | one adapter per venue, all through the core source gateway |
| `src/marketgrid/metrics.py`, `freshness.py` | deterministic market maths, staleness and confidence |
| `src/marketgrid/analytics.py`, `settlement.py` | consensus, flags, anomalies, invalidation, verdict; settlement terms |
| `src/marketgrid/prompts.py`, `pipeline.py` | Bedrock tasks (parse, match, extract, narrate) and orchestration |
| `src/marketgrid/render.py`, `service.py`, `cli.py` | Markdown report, service, CLI (ports 8101/8001) |
| `examples/requests`, `examples/outputs` | example requests (incl. `invalid_*`) and fixture-mode outputs |
| `fixtures/sources`, `fixtures/inference`, `fixtures/scenarios` | recorded payloads, recorded model outputs, labelled synthetic overlays |
| `tools/record_fixtures.py` | three-pass recorder for a consistent snapshot |
| `tests/` | unit, contract, integration, e2e and failure tests (fixture mode, no network) |
