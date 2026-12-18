# PositionForge — your thesis, sized, hedged and paper-executed

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

PositionForge is the portfolio agent of Snowbank. Tell it what you believe about a coin, an index
or an event and what you can afford to lose. It returns the exact orders across crypto perpetuals and
binary event contracts, checks that every
hedge really offsets the risk it is meant to, and executes on paper or on the 1024EX testnet with a
ledger that replays to the same P&L.

## What it solves

Traders state views in words ("BTC holds into the close, protect me if I'm wrong") and then size by
feel, often with a hedge that looks right but settles on a different index, strike, time or window.
PositionForge turns the view into joint scenarios across every instrument, validates each hedge and
sizes under explicit limits.

## Why choose it

- Hedges are checked for a real offset (same index, strike, instant and window) or a quantified
  proxy; look-alike hedges are rejected with the reason.
- Sizing is capped fractional Kelly under CVaR, drawdown, concentration, leverage and liquidity
  limits that you set.
- Orders are exact (venue, side, size, limit price) and fills are simulated against the observed
  order books.
- An append-only, hash-chained ledger records orders, fills, funding, marks and settlements.
- Sizes, prices, fills, fees, P&L and risk come from deterministic code. The model parses your words
  and explains the result, and its numbers are checked against the computed facts.

## Try it

- Long BTC on Riverbit testnet into the US close, hedged with a Kalshi NO at 44,500. $10,000 capital, max 8% drawdown, paper execution.
- BTC holds 44.5k into the US close; I want protection if I'm wrong. $5,000, max 8% drawdown.
- I put 60% on BTC finishing above $44,000 on December 19. Size the Kalshi and Polymarket contracts with $2,000 and a $200 max loss.
- Short ETH on 1024EX testnet with $3,000 and at most 2x leverage, stop out if ETH rallies 5%. Paper first, show me the orders.

If something is missing (capital, a loss limit, a horizon), it asks before it builds anything, and
it shows the orders for review before any paper or testnet execution.

## What you get back

- The orders, with the execution route for each (paper or 1024EX testnet).
- Worst-case loss and CVaR, and which limit is binding.
- The hedge check for every protective leg.
- The ledger id, so the position can be marked to market and replayed.
- The full `positionforge.v1` JSON response on request, over the typed protocol.

## Protocols

- **Agent Chat Protocol 0.3.0** (`AgentChatProtocol`): text in, a chat-sized summary out. This is
  how ASI:One talks to it.
- **`SnowbankPositionforge`** (typed protocol `1.0.0`, payload schema `positionforge.v1`) uses `SnowbankRequest{schema_version,
  payload_json, response_format}` in, `SnowbankResponse{status, request_id, payload_json,
  report_markdown}` out.

## Works with

PositionForge answers on its own: instruments, views and limits are enough. With the other
Snowbank agents:

- It consults **ThesisLab** when an event contract has no probability view; the conservative bound of
  ThesisLab's range becomes the view, labelled with the forecast id.
- It consults **MarketGrid** for a pre-trade check of the instruments (stale or conflicting feeds,
  settlement mismatches between hedge legs); a blocking problem is shown before execution.

## Safety

Paper or 1024EX **testnet** only; there is no mainnet order route. Every authenticated request is
refused unless it goes to the 1024EX testnet host. PositionForge never asks for or handles private
keys, seed phrases or wallet signatures.

## Credits

- **Fetch.ai**: built with uAgents, connected through an Agentverse mailbox, discoverable on ASI:One.
- **Riverbit**: live testnet perpetuals data; Riverbit orders are simulated against its testnet book.
- **1024EX**: perpetuals and event-market data, and the testnet execution route.
- **Claude on Amazon Bedrock**: parses views and constraints, extracts settlement terms with verbatim
  quotes and writes the explanation; it never sets a size, price or risk number.
