# Snowbank demo

## Submission cut, 2 minutes 40 seconds

Use the [sponsor guide](sponsor-integrations.md) for commands and evidence. Label recorded clips on screen.
Use numbers from the actual output if switching to live data.

| Time | Show | Say |
| --- | --- | --- |
| 0:00–0:20 | PositionForge in ASI:One and its MarketGrid consultation | “I have a $100 loss limit. If the NVDA perpetual falls to the share low, what would I lose?” |
| 0:20–0:55 | Recorded MarketGrid response with Glasser quote, session and two testnets | “At a $5,000 position cap, that move would cost about $202 on Riverbit testnet and $194 on 1024EX testnet, before costs.” |
| 0:55–1:20 | PositionForge review, approval pending | “The proposed paper position is smaller. At 10.798 units the same scenario loses $59.42. Other moves could cost more.” |
| 1:20–1:45 | Separate ThesisLab natural-gas forecast | “Adding verified Glasser news changes the median by 1.36 percentage points. Both versions still say no position.” |
| 1:45–2:05 | Finch skill comparing the saved BTC contracts | “Source, observation time and strike differ. A one-minute candle close doesn't establish an averaging window.” |
| 2:05–2:40 | Actual outside contributions, receipts and ASI:One links | Name each creator and show the exact input or result their product contributed. Include only acquired and tested work. |

## Longer ASI:One walkthrough for rehearsal

Storyline: **BTC into tonight's US close** (Kalshi's KXBTCD contracts settle at 5 PM ET = 22:00 UTC).
Record after the agents are registered and running on the AWS box. Check the chat once off camera first, so
the caches are warm and nothing surprises you.

| Time | Screen | Say |
| --- | --- | --- |
| 0:00–0:20 | Title card: Snowbank, three Fetch.ai agents | "Trading agents act on numbers they can't trace. Snowbank's three agents make every number traceable, and they work together inside ASI:One." |
| 0:20–1:10 | ASI:One → MarketGrid: *"Compare BTC on Riverbit testnet, Binance, OKX and the nearest Kalshi contract"* | Progress message first, then the 3-line answer: consensus, which feed is stale or conflicting, implied probability vs the lognormal reference. Point at the verification line and the Detail card. |
| 1:10–1:40 | MarketGrid: *"Normalize this contract: <Polymarket BTC-above link>"* | "Kalshi settles on the BRTI 60-second average at 5 PM ET. Polymarket settles on a Binance 1-minute candle at noon. Same-looking bet, different contract." The quotes are verified verbatim. This is also our Finch skill. |
| 1:40–2:40 | Tap **Research this with ThesisLab** | The handoff runs in the same chat. ThesisLab consults MarketGrid (shown), then gives a probability *range* vs the market after fees, the paper call and the strongest evidence against. |
| 2:40–3:50 | Tap **Size it with PositionForge** | A form card asks for capital and a drawdown limit, so fill them in. PositionForge consults ThesisLab (range → conservative view) and MarketGrid (pre-trade check). A review card shows the exact orders, CVaR and hedge validity. Approve → paper fills plus a hash-chained ledger id. |
| 3:50–4:20 | Tap **Watch stops** | "It keeps watching, without model calls, and messages me when a stop or invalidation level is hit." Show a fired alert, or "alerts?". |
| 4:20–4:50 | Closing card | Show the Fetch agent handoffs and verified data sources used in this run. Credit each acquired Crewbase creation and show its contribution. |

Backup if live data is slow: the same prompts work in fixture mode locally
(`SNOWBANK_DATA_MODE=fixture SNOWBANK_INFERENCE_MODE=fixture`). Say so on camera if you use it.
