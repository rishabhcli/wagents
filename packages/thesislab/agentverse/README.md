# ThesisLab — falsifiable forecasts with a paper decision

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

**ThesisLab** transforms open-ended crypto, equity, macroeconomic, and energy questions into falsifiable research dossiers. Instead of ungrounded point guesses, it combines out-of-sample walk-forward baselines, official statistics, verbatim-checked academic & filing citations, and fee-adjusted prediction-market pricing to produce a calibrated probability interval and a paper-only trade recommendation.

---

## Forecasting Pipeline Architecture

```text
Question ─▶ Target Parser (exchange calendar & series validation)
              ├─▶ Market / Official History (Yahoo, Binance, Hyperliquid, FRED, BLS, EIA, NOAA)
              ├─▶ Literature & Filings (arXiv, Crossref/NBER, Central Bank feeds, SEC EDGAR)
              └─▶ Prediction Market Fees & Rules (Kalshi, Polymarket, 1024EX + MarketGrid check)
                    │
                    ▼
          Skill-Weighted Log-Pool + Bayesian LR Updates ──▶ 90% Credible Interval & Brier-Scorable Record
```

### Signal Family Inventory

- **Quantitative Estimators**: Historical realized diffusion (`market_model`), regime analogues (`historical_analogues`), seasonal macro nowcasts (`macro_model`), prediction-market mid priors (`prediction_market`).
- **Evidence Adjustments**: Verbatim-verified claims from peer-reviewed and working papers (`literature`), quarterly SEC filing context (`company`), perpetual funding imbalances (`funding_liquidity`), and weather/storage balance checks (`physical_constraints`).
- **Validation Gate**: Refuses to recommend a paper position (`no_position`) unless conservative interval edge clears maker/taker fees + slippage **and** historical walk-forward Brier skill beats the base rate beyond sampling noise.

---

## Prompts to Try

Ask about Bitcoin, US equities (with automatic early-close handling like Christmas Eve `13:00 ET`), CPI releases, or Henry Hub natural gas:

1. `Will BTC be above $45,000 by 2026-12-31? Is Kalshi mispricing it after fees?`
2. `Will US CPI rise more than -0.1% month over month in December 2026, as Kalshi KXCPI-26DEC-T-0.1 resolves?`
3. `Will Henry Hub natural gas spot be above $3.50/MMBtu on 2026-12-31, and does the Kalshi weekly natural gas contract offer an edge?`
4. `Will SPY close 2026 above its 2026-12-18 close? Give me the strongest evidence against your lean and what would change the view.`

---

## What Makes Every Dossier Auditable

| Section | Guarantee |
|---|---|
| **Probability Range** | Always outputs lower / median / upper bounds (`90%` interval by default), never a single point estimate |
| **Evidence For & Against** | Displays the strongest verbatim-verified evidence supporting AND opposing the lean, downgrading unverified quotes to Grade D (`0` LR weight) |
| **Exchange Calendar Check** | Automatically maps stock close dates (e.g. `December 24, 2026`) to exact NYSE/NASDAQ regular or early-close timestamps and rejects holiday targets with clear reasons |
| **Forecast Scoring ID** | Persists every forecast (`tl-...`) with its evidence SHA-256 so accuracy can be objectively scored with Brier and log loss after resolution |
| **Sources & Constraints** | Lists all endpoints, timestamps, paper DOIs/arXiv IDs, and explicitly discloses unavailable feeds or proxy basis gaps (e.g., Binance proxy for CF Benchmarks BRTI) |

---

## Integration & Protocol Specification

- **Agent Chat Protocol 0.3.0** (`AgentChatProtocol`): Interactive chat entrypoint with automatic sibling consultation to **MarketGrid**, live progress status (`status`), price/trigger watches (`watch this`), full dossier export (`full report`), and one-click **"Size it with PositionForge"** handoff.
- **`SnowbankThesislab`** (typed protocol `1.0.0`, payload schema `thesislab.v1`): Serves `SnowbankRequest{schema_version, payload_json, response_format}` and returns `SnowbankResponse{status, request_id, payload_json, report_markdown}` for programmatic forecasting and PositionForge conservative-bound lookups.

---

## Risk Notice & Credits

**Paper analysis only**—ThesisLab never executes live transactions, handles user credentials, or accesses wallets. Built using **Fetch.ai** uAgents / Agentverse Mailbox, **arXiv**, **NBER/Crossref**, **FRED**, **BLS**, **EIA**, **NOAA**, **SEC EDGAR**, **Yahoo Finance**, **Kalshi**, **Polymarket**, **Riverbit**, **1024EX**, opt-in **Glasser**, and **Amazon Bedrock (Claude)** for claim extraction and framing.
