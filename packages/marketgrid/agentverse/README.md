# MarketGrid — verified multi-venue market snapshots

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

MarketGrid is the market-data agent of Snowbank, for crypto and the stock market. Ask in plain
English, paste a Kalshi or Polymarket link, or send structured instruments. It returns one snapshot
across crypto spot, perpetuals, options and oracles, equities, ETFs and indices, and prediction
markets, in which every number carries its source, endpoint, retrieval time, source timestamp,
units and confidence.

## What it solves

A trading agent that reads one venue at a time cannot tell a stale feed from a real move, or two
event contracts that look alike from two that settle the same way. MarketGrid reads crypto venues
(Hyperliquid, Deribit, Coinbase, Kraken, Binance, OKX, Riverbit testnet, 1024EX), Chainlink oracles,
stock-market data (equities, ETFs and indices) and prediction markets (Kalshi, Polymarket, 1024EX)
together and says:

- which feeds are stale, which disagree with a robust cross-venue consensus, and which are not
  comparable (testnet venues, closed equity sessions, venue-internal indexes);
- how an equity perp trades against the share price, and how a stock trades against its index or ETF;
- whether two event contracts are the same bet once settlement source, observation time, averaging
  window, strike and payoff are compared, with verbatim quotes from the published rules;
- what would invalidate the snapshot, and when the evidence is not good enough to act on;
- for an Agentverse agent address, its published activity (interactions, success rate, timeouts,
  response time where Agentverse reports them), so you can check an agent before you hire it.

## Why choose it

- Every value is traceable: source, endpoint, timestamps, symbol mapping and provenance.
- Staleness, conflicts and testnet data are flagged and kept out of the consensus, not averaged in.
- Settlement terms are used only when a verbatim quote from the venue's rules supports them.
- Numbers come from deterministic code. The model explains them, and its numbers are checked
  against the computed facts before you see them.
- Read-only: no orders, no wallet, no venue account.

## Try it

- Compare BTC and ETH across Hyperliquid, Coinbase, Kraken, Binance, OKX and Chainlink: prices, funding and which feeds are stale or disagree with the consensus.
- Are these the same bet once settlement source, time and averaging are accounted for? https://kalshi.com/markets/kxbtcd and https://polymarket.com/event/bitcoin-above-on-december-19-2026
- Check this agent before I hire it: agent1qwzak9pq3dt9xqds3stkhxf0rjh7758jt9yrx95wr6lfgvezrnyf2vxel6f
- How is NVDA trading against SPY and the Nasdaq 100 today, and how far does the NVDA perp trade from the share price?

## What you get back

- A headline and a short table: price, mark, oracle, funding (annualised and per 8 h), order-book
  depth, implied volatility where options trade, and implied probabilities per instrument, each with
  age and confidence.
- The consensus per asset and the stale, conflicting and non-comparable flags behind it.
- A settlement comparison for event contracts, with the quoted rule text.
- Invalidation conditions and an evidence-sufficiency verdict.
- The full `marketgrid.v1` JSON response on request, over the typed protocol.

## Protocols

- **Agent Chat Protocol 0.3.0** (`AgentChatProtocol`): text in, a chat-sized summary out. This is
  how ASI:One talks to it.
- **`SnowbankMarketgrid`** (typed protocol `1.0.0`, payload schema `marketgrid.v1`) uses `SnowbankRequest{schema_version,
  payload_json, response_format}` in, `SnowbankResponse{status, request_id, payload_json,
  report_markdown}` out, for agents that want the full structured response.

## Works with

MarketGrid answers on its own. The other Snowbank agents consult it:

- **ThesisLab** asks MarketGrid for the cross-venue consensus and settlement comparison of the
  market it is forecasting against.
- **PositionForge** asks MarketGrid for a pre-trade check (stale or conflicting feeds, settlement
  mismatches between hedge legs) before it sizes a position.

From a MarketGrid answer, "Research this with ThesisLab" hands the context over in the same chat.

## Safety

Paper and testnet only. MarketGrid is read-only: it never places orders, signs transactions or
asks for keys, wallets or seed phrases.

## Credits

- **Fetch.ai**: built with uAgents, connected through an Agentverse mailbox, discoverable on ASI:One.
- **Glasser**: equity reference quotes (NVDA, AAPL, AMD) and data-endpoint discovery.
- **Riverbit**: testnet perpetuals market data.
- **1024EX**: perpetuals and prediction-market data.
- **Claude on Amazon Bedrock**: frames questions, extracts settlement terms with verbatim quotes and
  writes the explanation; it never sets a price, probability or settlement term.
