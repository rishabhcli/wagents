# positionforge

PositionForge turns your own thesis into a constrained, sized and paper-executed portfolio across
perpetuals (Riverbit testnet, 1024EX) and binary event contracts (Kalshi, Polymarket, 1024EX):
joint scenarios with entropy-pooled views, hedge validation (same index, strike, instant and window,
or a quantified proxy), capped fractional Kelly under CVaR, drawdown, concentration, leverage and
liquidity limits, exact orders, simulated fills against observed books, and a hash-chained ledger
that replays to the same P&L. Paper or 1024EX **testnet** only; no mainnet order route, no wallets.

Full documentation (contract tables, methodology and equations, venues and live status, safety
model, examples, limitations): [`docs/positionforge.md`](../../docs/positionforge.md).

```bash
uv run positionforge --data-mode fixture --inference-mode fixture demo        # offline replay of real recordings
uv run positionforge --data-mode live --inference-mode live run --request my_request.json --format both
uv run positionforge ledger list | show <id> | replay <id> | mark <id> [--execute-exits]
uv run positionforge testnet status                                           # 1024EX testnet auth, balance, faucet
uv run positionforge serve --port 8103                                        # HTTP API, /docs for OpenAPI
uv run positionforge agent --port 8003                                        # local uAgent (chat + typed)
uv run positionforge schema request                                           # JSON Schema (positionforge.v1)
```

Layout:

| path | contents |
| --- | --- |
| `src/positionforge/schemas.py` | `positionforge.v1` request/response models |
| `src/positionforge/adapters/` | Riverbit, 1024EX, Kalshi, Polymarket, Binance adapters (through the core source gateway) |
| `src/positionforge/terms.py`, `prompts.py` | settlement terms with verified quotes; Bedrock tasks |
| `src/positionforge/scenarios.py`, `payoff.py`, `costs.py`, `risk.py` | paths, entropy pooling, per-unit payoffs, book walks, fees, funding, CVaR, drawdown, Kelly, CE |
| `src/positionforge/hedges.py`, `optimizer.py` | hedge verdicts and ratios; constrained sizing |
| `src/positionforge/orders.py`, `execution/` | exact orders; paper fills; safety allowlist; 1024EX testnet client with record/replay |
| `src/positionforge/ledger.py`, `ledger_ops.py` | event-sourced ledger, replay, mark-to-market, settlement, triggers |
| `src/positionforge/pipeline.py`, `service.py`, `render.py`, `cli.py` | orchestration, service, Markdown report, CLI (ports 8103/8003) |
| `src/positionforge/testnet_ops.py` | `positionforge testnet status` / `faucet` |
| `examples/requests`, `examples/outputs` | example requests (incl. `invalid_*`) and fixture-mode outputs |
| `fixtures/sources`, `fixtures/inference` | recorded venue payloads (incl. the testnet order reply) and recorded model outputs |
| `tests/` | unit, contract, integration, e2e and failure tests, all offline |
