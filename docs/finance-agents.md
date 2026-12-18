# Snowbank Finance agents

## Product thesis

Most agent marketplaces are full of thin wrappers: a price lookup, a sentiment label or a generic trading prompt. Snowbank targets the part builders still have to assemble themselves: clean market state, evidence-backed decisions and portfolio execution.

The three agents are independent marketplace listings. A buyer can run any one without installing the other two.

They may share low-level adapters in a future implementation, but there is no runtime chain such as Agent 1 feeding Agent 2 feeding Agent 3.

## Inference and deterministic finance logic

The agents need real model inference for natural-language parsing, paper extraction, evidence synthesis and explanations. The model should not decide arithmetic by itself. Market prices, timestamps, settlement rules, payoff tables, simulations, position sizing, fees, slippage and forecast scoring stay in deterministic code.

The Crewbase marketplace only transfers access to a listed agent or skill. Event credits are not model tokens, and a purchase does not transfer the seller's API keys or inference quota. Each seller's backend must run its own inference and return the result through the agent chat protocol. Never put model keys in this repository.

## Agent 1: MarketGrid

### Job

MarketGrid is a live data terminal for agents. It turns inconsistent market, event-contract and research feeds into a timestamped, source-aware market snapshot.

### Data sources

Candidate sources, subject to live access at kickoff:

The source set can include Riverbit testnet prices, order books, funding, open interest, mark prices and oracle prices; 1024EX event-market prices, volume and contract rules; Kalshi and Polymarket public prices, volume and settlement language; Binance reference candles; public on-chain RPC data; Agentverse insights such as interaction counts, response time and timeout share; and Glasser market, company and research data when sponsor access is available.

### Processing

MarketGrid does more than relay the newest number.

1. Map different symbols and contract names to a canonical instrument record.
2. Align source timestamps and label stale data.
3. Preserve the source URL, source time and raw value behind every derived number.
4. Compare venue prices, basis, funding, depth, volatility and implied probability.
5. Parse each prediction-market contract's source, strike, time window and settlement method.
6. Flag conflicts such as a Riverbit mark price moving while the reference index is stale.
7. Return a machine-readable snapshot and a short explanation of what changed.

### Output

A buyer receives:

The result includes current values by venue, source freshness and disagreement, basis, funding, volatility and liquidity measures, prediction-market implied probability, a settlement-rule summary, anomalies with possible explanations and the exact values that would invalidate the snapshot.

### Standalone buyer

A trading agent, research team or portfolio tool can buy MarketGrid just to obtain clean, comparable market state. It does not need ThesisLab or PositionForge.

### Edge

The value is the normalization and provenance layer. A normal price feed gives one number. MarketGrid shows whether the number is comparable, current and tied to the same settlement definition as the other number.

### Event price

Proposed listing: 5 credits for a full snapshot. A free public example can show one fixed market; custom instruments and cross-venue comparisons are paid.

## Agent 2: ThesisLab

### Job

ThesisLab is a research and decision engine for questions where market data alone is not enough.

It takes a market question or hypothesis and builds a falsifiable, evidence-backed decision model.

### Input

The buyer supplies a question or hypothesis, the asset, event or physical system, the time horizon, the decision deadline, acceptable uncertainty, capital and position limits and the allowed sources.

Example:

> Will a change in energy demand create a move in a related event contract or perpetual market over the next two weeks?

### Evidence sources

The source set can include academic papers from arXiv, Semantic Scholar, NBER and central-bank research; official economic and physical data from FRED, EIA, NOAA, BLS and BEA; company, industry and market research through Glasser; Kalshi and Polymarket prices, volume and contract rules; exchange prices, funding, volatility and open interest; historical events and comparable outcomes; and physical-system signals such as weather, storage, production, capacity and transport constraints where those mechanisms apply.

ThesisLab does not insert physics into every question. It uses a mechanistic model only when the proposed relationship is meaningful and the required data exists.

### Analysis pipeline

1. Define the target variable, event window and decision threshold.
2. Extract claims, equations, sample definitions and limitations from the research papers.
3. Separate causal evidence, predictive correlation and unsupported commentary.
4. Build separate signal families for market price and momentum, funding and liquidity, macro surprises, prediction-market probabilities, historical analogues, physical constraints and company or industry evidence.
5. Combine signals with Bayesian updating or model averaging rather than one arbitrary score.
6. Run Monte Carlo or scenario simulations.
7. Perform sensitivity and ablation tests by removing one signal family at a time.
8. Walk the model forward over historical cases.
9. Score forecasts with Brier score, log loss or another declared measure.
10. Compare the model probability with the market price after fees and slippage.
11. Apply an expected-utility decision rule and a capped position-size rule.

### Output

The result includes a probability range rather than a fake point estimate, expected value after fees, an evidence table with source passages, model assumptions and equations, a scenario tree, the strongest opposing evidence, invalidation conditions, a paper position or explicit no-position result, monitoring triggers and a forecast record that can be scored later.

### Standalone buyer

A research desk, investment committee or event-trading agent can buy ThesisLab for a complete research dossier. It fetches its own sources and does not require MarketGrid or PositionForge.

### Edge

ThesisLab produces a falsifiable forecast from multiple kinds of evidence. It does not summarize headlines or glance at a chart. Prediction markets are treated as one prior among several, not as ground truth.

### Event price

Proposed listing: 10 credits for one decision dossier with source passages, model assumptions, scenarios and an invalidation plan.

## Agent 3: PositionForge

### Job

PositionForge is a standalone portfolio construction and paper-execution agent for mixed market instruments.

It can start from a user's own thesis. No output from MarketGrid or ThesisLab is required.

### Input

The buyer supplies instruments or event contracts, views or probabilities, capital, maximum drawdown, concentration and position-size limits, allowed venues, time horizon and entry and exit constraints.

### Data sources

PositionForge retrieves its own current prices and market metadata from the allowed testnet and public sources. It does not assume that another Snowbank agent has already collected them.

Candidate venues:

Candidate venues include Riverbit testnet perpetuals, 1024EX event contracts, Kalshi and Polymarket contract metadata where read-only public access is available and Binance reference prices.

### Processing

1. Build a scenario matrix across continuous perpetuals and binary event contracts.
2. Calculate payoff, expected value and worst-case loss for every position.
3. Check whether a proposed hedge settles on the same event, source and time window.
4. Include fees, funding, spread, slippage, liquidity and time to expiry.
5. Size positions using capped Kelly, expected utility and CVaR constraints.
6. Create limit or market-entry instructions, exit rules, hedge rules and time stops.
7. Paper-execute on the chosen testnet surface.
8. Track open exposure, fills, settlement and realized results.
9. Recalculate when price, funding, liquidity or settlement terms change.

### Output

The result includes portfolio allocation, exact paper orders, expected and worst-case P&L, drawdown and concentration, a hedge explanation, entry, exit and rebalance triggers, a fill and settlement ledger and post-trade attribution.

### Standalone buyer

A trader or agent builder can give PositionForge a watchlist and a thesis and receive a complete paper portfolio and execution plan. It does not require MarketGrid or ThesisLab.

### Edge

Most simple trading agents produce a direction. PositionForge handles heterogeneous contracts, non-linear outcomes, settlement differences, funding, slippage and portfolio-level constraints in one decision.

### Event price

Proposed listing: 10 credits for a portfolio build and paper execution plan. Execution stays on testnet or paper data.

## Sponsor use

### Fetch.ai

Fetch coverage means three uAgents with the Agent Chat Protocol, Agentverse registration, ASI:One discoverability and a primary workflow that runs in an ASI:One conversation. Fetch Payment Protocol is a possible bonus for metered MarketGrid snapshots or successful paper-execution jobs, using testnet FET only. The targets are Fetch Best Use and Fetch Most Popular.

### Glasser

Use Glasser when its data changes the decision:

- MarketGrid for market and research inputs.
- ThesisLab for company, industry and market evidence.
- PositionForge only when an instrument's issuer or counterparty changes the portfolio decision.

### Finch

Publish one focused reusable skill rather than three weak skills:

**Market Contract Normalizer**: input a prediction-market rule page or structured contract, output the source, settlement timestamp, averaging window, strike, outcome condition and unresolved ambiguities.

A second team must install and run it for the Finch Best Skill entry.

### 1024EX and Riverbit

Their testnet surfaces are useful for the Finance demo. Their sponsor tasks were already closed or full in the latest check, so do not count their prizes in the cash plan.

### Shelled AI

The Shelled gift-card challenge is conditional. Only use Shelled if the organizer confirms a Finance entry qualifies and the winter market-shock scenario changes the product. A decorative visual layer is not enough.

### Excluded

BAND is the separate Agent-to-Agent Communication challenge and is not part of this Finance project. AdaL is outside the Finance core and has conflicting prize wording across event pages.
