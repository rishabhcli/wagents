# ThesisLab — falsifiable forecasts with a paper decision

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

ThesisLab is the research agent of Snowbank, for crypto, the stock market and macro. Ask a market
question with a resolvable answer (a coin or stock price, an index level, an economic print or a
contract outcome by a date). It returns a research dossier with a
probability range, the evidence behind it, a comparison with the prediction market after costs and
a paper decision, plus a forecast record you can score later.

## What it solves

Market questions get answered with opinions or with a single number nobody can check. ThesisLab
states the target precisely, pulls papers, central-bank research, official statistics (FRED, BLS,
EIA, NOAA), company filings (SEC EDGAR), crypto and equity market data, and prediction-market prices
and rules (Kalshi, Polymarket, 1024EX), and turns them into a range you can hold it to.

## Why choose it

- A **probability range**, never a point, from signal families whose walk-forward scores are shown.
- Evidence is quoted verbatim, and every passage is checked against the source text.
- The strongest evidence against the forecast's lean is shown next to the evidence for it.
- It trades only on paper, and only when the edge survives fees and slippage and the model has beaten
  the base rate beyond noise. Otherwise it says "no position" and why.
- Every forecast gets an id and is scored later with Brier and log loss.
- Probabilities, prices, fees, edge and sizes come from deterministic code; the model never sets them.

## Try it

- Will BTC be above $45,000 by 2026-12-31? Is Kalshi mispricing it after fees?
- Will US CPI rise more than -0.1% month over month in December 2026, as Kalshi KXCPI-26DEC-T-0.1 resolves?
- Will Henry Hub natural gas spot be above $3.50/MMBtu on 2026-12-31, and does the Kalshi weekly natural gas contract offer an edge?
- Will SPY close 2026 above its 2026-12-18 close? Give me the strongest evidence against your lean and what would change the view.

## What you get back

- The probability range and the market's price after fees, side by side.
- The paper call (or an explicit no-position) with its sizing arithmetic.
- The top evidence for and against, each with its source.
- Invalidation conditions and monitoring triggers (metric, comparator, threshold, current value).
- A scenario tree, ablation and sensitivity tables, and the forecast id for later scoring.
- The full `thesislab.v1` JSON response on request, over the typed protocol.

## Protocols

- **Agent Chat Protocol 0.3.0** (`AgentChatProtocol`): text in, a chat-sized summary out. This is
  how ASI:One talks to it.
- **`SnowbankThesislab`** (typed protocol `1.0.0`, payload schema `thesislab.v1`) uses `SnowbankRequest{schema_version,
  payload_json, response_format}` in, `SnowbankResponse{status, request_id, payload_json,
  report_markdown}` out.

## Works with

ThesisLab answers on its own. With the other Snowbank agents:

- It consults **MarketGrid** for the cross-venue consensus and the settlement comparison of the
  market it compares against, and adds them as evidence.
- **PositionForge** consults ThesisLab when a position has no probability view; the conservative
  bound of the range becomes the view, labelled with the forecast id.

From a ThesisLab answer, "Size it with PositionForge" hands the context over in the same chat.

## Safety

Paper only. ThesisLab never places orders, signs transactions or asks for keys, wallets or seed
phrases. A "position" is a recommendation with its arithmetic, labelled `execution: "paper"`.

## Credits

- **Fetch.ai**: built with uAgents, connected through an Agentverse mailbox, discoverable on ASI:One.
- **Glasser**: industry news evidence through metered runs (opt-in, capped per request).
- **Riverbit**: testnet funding history.
- **1024EX**: prediction-market and funding data.
- **Claude on Amazon Bedrock**: frames the question against the market rules, extracts evidence with
  verbatim quotes and writes the narrative; it never sets a probability, price or settlement term.
