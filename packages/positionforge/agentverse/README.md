# PositionForge — your thesis, sized, hedged and paper-executed

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

**PositionForge** converts directional views and risk budgets into mathematically constrained portfolios across crypto perpetual futures and binary event contracts. Every proposed allocation undergoes joint scenario simulation, structural hedge verification, and a mandatory review gate before any paper or testnet order is written to a hash-chained ledger.

---

## Core Optimization & Execution Workflow

```text
Your View + Risk Budget ─▶ Pre-Trade Consults (ThesisLab probability + MarketGrid feed check)
                              │
                              ▼
             Joint Scenario Grid & Hedge Validator (index, strike, timestamp & window check)
                              │
                              ▼
         Capped Fractional Kelly / CVaR Optimizer ─▶ Plan-Only Review Card ("Approve" required)
                              │
                              ▼
                Paper Fill Simulator OR 1024EX Testnet Route ─▶ Immutable Hash-Chained Ledger
```

### Hard Portfolio Constraints Enforced in Code

- **Capped Fractional Kelly + Tail Control**: Sizes each leg under explicit user caps on capital allocation, per-position concentration, worst-case scenario drawdown (`max_drawdown_pct`), conditional value-at-risk (`CVaR`), leverage, and visible L2 order-book slippage.
- **Structural Hedge Auditing**: Verifies whether a protective contract actually offsets primary leg tail risk (matching underlying, strike orientation, maturity window, and settlement source) rather than accepting cosmetic correlations.
- **Single-Use Plan Approval**: Chat requests always run `plan_only` first; execution occurs only after explicit confirmation against the reviewed plan's SHA-256 (`approved_plan`), preventing accidental duplicate fills or stale-quote trades.

---

## Interactive Prompts to Try

Include your direction, target or hedge legs, capital, and drawdown limit—or omit any piece to complete it via an interactive form card:

- `Long BTC on Riverbit testnet into the US close, hedged with a Kalshi NO at 44,500. $10,000 capital, max 8% drawdown, paper execution.`
- `BTC holds 44.5k into the US close; I want protection if I'm wrong. $5,000, max 8% drawdown.`
- `I put 60% on BTC finishing above $44,000 on December 19. Size the Kalshi and Polymarket contracts with $2,000 and a $200 max loss.`
- `Short ETH on 1024EX testnet with $3,000 and at most 2x leverage, stop out if ETH rallies 5%. Paper first, show me the orders.`

---

## Portfolio Output & Post-Trade Controls

1. **Order Schedule & Fills**: Exact venue, instrument ID, side, size, limit price, modeled fees, and expected book slippage.
2. **Tail Risk Summary**: Expected P&L, P95 path drawdown vs limit, worst-case scenario loss, CVaR, and binding constraints.
3. **Verifiable Sources**: Every summary lists the underlying venue order books, timestamps, ThesisLab forecast IDs, MarketGrid pre-trade flags, and resulting ledger IDs.
4. **Follow-Up & Monitoring**: Reply `watch this` for stop-loss / drawdown / hedge alerts, `mark to market` after fills settle, `status` while jobs run, or `full report` for complete attribution tables.

---

## Protocols & Multi-Agent Collaboration

- **Agent Chat Protocol 0.3.0** (`AgentChatProtocol`): Stateful multi-turn sizing, interactive missing-parameter forms, pre-execution review cards, and automated sibling orchestration (**ThesisLab** for binary event probabilities when omitted; **MarketGrid** for stale/conflicting feed and hedge settlement warnings).
- **`SnowbankPositionforge`** (typed protocol `1.0.0`, payload schema `positionforge.v1`): Accepts `SnowbankRequest{schema_version, payload_json, response_format}` and responds with `SnowbankResponse{status, request_id, payload_json, report_markdown}`.

---

## Strict Safety Architecture

PositionForge supports **paper simulation and 1024EX testnet only**. Mainnet execution modes are hard-blocked (`ExecutionForbidden`), testnet requests cannot route to non-testnet hosts, and private wallet keys or seed phrases are never requested or accepted. Built with **Fetch.ai** (uAgents + Agentverse), **Riverbit testnet**, **1024EX testnet**, **Kalshi**, **Polymarket**, **Binance**, **Hyperliquid**, and **Amazon Bedrock (Claude)** for request parsing.
