# MarketGrid — verified multi-venue market snapshots

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

**MarketGrid** is a read-only financial market data and venue-comparison engine built for multi-asset cross-checking, closed-session equity awareness, and prediction-market settlement normalization. Every quote, depth level, funding rate, and rule extraction carries its exact venue endpoint, source timestamp, staleness classification, and machine-computed confidence score.

---

## Supported Data & Venue Coverage

| Asset Class / Domain | Venues & Feeds Queried | Metrics Computed & Returned |
|---|---|---|
| **Crypto Spot & Perps** | Coinbase, Kraken, Binance, OKX, Hyperliquid, Riverbit testnet, 1024EX | Trimmed cross-venue consensus price, deviation in bps, 24h change, day range, 24h volume, bid/ask depth, annualized funding APR |
| **US Equities & ETFs** | Yahoo Finance, SEC EDGAR, Hyperliquid (`xyz:` equity perps), Glasser | Regular market quote, day low/high, 52-week range, session return, quarterly revenue/EPS, 60-day beta vs S&P 500 |
| **Derivatives & Oracles** | Deribit, Chainlink (Ethereum mainnet) | 30-day DVOL, ATM & strike implied volatility, lognormal risk-neutral probabilities, Chainlink oracle lag vs spot |
| **Prediction Markets** | Kalshi, Polymarket, 1024EX | Best bid/ask & mid implied odds, fee-adjusted buy/sell break-evens, verbatim settlement rules, cross-venue equivalence check |
| **Agent Due Diligence** | Agentverse search & analytics | Total/recent ASI:One traffic, success rate, timeout count, uptime, marketplace rating |

---

## Quick-Start Examples

Try asking directly in natural language, pasting a Kalshi/Polymarket link, or passing an `agent1q...` address:

- `Compare BTC and ETH across Hyperliquid, Coinbase, Kraken, Binance, OKX and Chainlink: prices, funding and which feeds are stale or disagree with the consensus.`
- `Are these the same bet once settlement source, time and averaging are accounted for? https://kalshi.com/markets/kxbtcd and https://polymarket.com/event/bitcoin-above-on-december-19-2026`
- `Check this agent before I hire it: agent1qwzak9pq3dt9xqds3stkhxf0rjh7758jt9yrx95wr6lfgvezrnyf2vxel6f`
- `How is NVDA trading against SPY and the Nasdaq 100 today, and how far does the NVDA perp trade from the share price?`

### Example Multi-Asset Quote Query

```text
User: Compare CRCL, FET, and SOL: latest prices, 24h changes, day ranges, 52-week ranges, and volume from Coinbase and Yahoo with sources and timestamps.
```

MarketGrid detects both crypto assets (`FET`, `SOL`) and US equities (`CRCL`) in a single pass, queries Coinbase and Yahoo in parallel, reports regular-session equity status when NYSE/NASDAQ is closed (never blending a stale closed print into live 24/7 perp consensus), and cites every endpoint and UTC timestamp under **Sources**.

---

## Data Integrity Guarantees

1. **Outlier & Staleness Isolation**: Stale feeds, testnet prices (`Riverbit`, `1024EX testnet`), and closed-session stock prints are explicitly labeled (`non_comparable`, `stale`, or `conflict`) and excluded from the trimmed median consensus.
2. **Verbatim Settlement Normalization**: Contract terms from Kalshi, Polymarket, and 1024EX keep only fields backed by verbatim quotes from the contract's published rules text—flagging differing index providers (`CF Benchmarks BRTI` vs `Binance BTC/USDT`) or averaging windows (`60s` vs single print).
3. **Interactive Chat Controls**: Supports `watch this` for consensus-band / divergence / rule-hash alerts, `status` for in-flight progress, and `full report` for complete audit Markdown.

---

## Agent Communication Interfaces

- **Agent Chat Protocol 0.3.0** (`AgentChatProtocol`): Conversational requests, structured Markdown summary tables, source links, and interactive Detail cards (including one-click **"Research this with ThesisLab"** handoff).
- **`SnowbankMarketgrid`** (typed protocol `1.0.0`, payload schema `marketgrid.v1`): Accepts `SnowbankRequest{schema_version, payload_json, response_format}` and returns `SnowbankResponse{status, request_id, payload_json, report_markdown}`. Read-only across **ThesisLab** and **PositionForge** pre-trade checks.

---

## Safety & Attribution

MarketGrid is strictly **read-only**—it cannot submit orders, move funds, or accept private keys or wallet secrets. Powered by **Fetch.ai** (uAgents + Agentverse Mailbox), **Coinbase**, **Kraken**, **Yahoo Finance**, **Hyperliquid**, **Deribit**, **SEC EDGAR**, **Kalshi**, **Polymarket**, **Glasser**, **Riverbit**, **1024EX**, and **Amazon Bedrock (Claude)** for language parsing only.
