# Snowbank

Finance-track plan for AgentVerse Winterhack, Friday, Dec 18, 2026.

Snowbank is a set of three independent Finance agents for live market research and testnet or paper execution:

1. **MarketGrid**: a multi-source market terminal that normalizes exchange data, prediction-market contracts and source freshness.
2. **ThesisLab**: a research and decision engine that combines market signals, prediction markets, academic papers, official data and physical-system evidence.
3. **PositionForge**: a portfolio construction and paper-execution agent for perpetuals and binary event contracts.

The agents do not depend on one another at runtime. Each one is a standalone marketplace product. They share no required output contract, so a buyer can purchase only the capability they need.

## Documents

- [Finance agent design](docs/finance-agents.md)
- [Market research](docs/finance-market-research.md)
- [Friday field guide](docs/finance-field-guide.md)
- [Finance-only event context](docs/winterhack-context.md)

## Scope

- Finance track only.
- Testnet and paper trading only.
- No private keys, seed phrases, passwords or real-money trades.
- No Agent-to-Agent Communication track work.
- No project code has been built or submitted in this planning repository.
