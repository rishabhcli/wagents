# Snowbank sponsor demo

**Can a paper position stay inside a $100 loss limit if the perpetual falls to the underlying share's reported low?** Lead with that question. It gives a buyer a reason to call MarketGrid and PositionForge together. Show ThesisLab separately to answer how much a news feed actually moved a forecast.

## Reproduce the results

From the repository root after `uv sync --all-packages`, run these offline examples. They use saved responses, require no keys, and submit no orders.

```bash
uv run python scripts/sponsor_demo.py
(cd finch/market-contract-normalizer && python3 normalize.py compare examples/*.contract.json)
```

| What to show | How it works | What the recording demonstrates |
| --- | --- | --- |
| **Fetch.ai** agent handoff | PositionForge requests a MarketGrid pre-trade check and incorporates the response into the paper review. The script passes the same request and response locally. For the live demo, show the consultation and approval card in ASI:One. | One observed share range feeds the venue comparison and the proposed-size review. PositionForge leaves approval pending. |
| **Glasser** in MarketGrid | One AnyAPI Google Finance quote supplies price, previous close, high, low and quote time. Check listing, currency and freshness. Keep closed-session shares and testnet marks out of live price consensus. | NVDA last traded at a reported $137.77 with a $130.35–$138.46 range. The quote was taken outside the regular session. The timestamp dates the quote, not the extremes. |
| **Riverbit and 1024EX** in MarketGrid | Compare perpetual marks with both ends of that range at the same reference size. Show venue, network and data mode. | At $5,000 illustrative long exposure, the gross loss at the low is $201.90 on Riverbit testnet and $193.94 on 1024EX testnet. These are hypothetical moves, before fees, funding or slippage. |
| **Glasser** in PositionForge | Compare the reference loss against the user's limit, then recompute at the actual proposed quantity and estimated entry. | With $10,000 capital, a 1% loss limit and 50% size cap, the cap breaches the $100 budget. The independent sizing model proposes 10.798 units. At $130.35 the gross loss would be $59.42. This advisory check neither resizes nor approves the order. |
| **Glasser** in ThesisLab | Verify passages from Serper news and rerun the forecast without that evidence family. Attribute the difference to Glasser only when it supplied every directional claim in the family. | In the separate natural-gas example the median falls from 28.66% to 27.30% with news. Both versions say no position. The available Kalshi market settles on different terms. |
| **Finch** skill | Compare two single-contract files, check the cited rule passages and flag unknown fields. | The saved Kalshi and Polymarket BTC contracts differ in source, time and strike. A one-minute candle close alone does not establish an averaging window. |

The [NVDA report](../packages/marketgrid/examples/outputs/07_nvda_equity_perp_reference.md) uses the default $10,000 reference, twice the demo cap. The [demo script](../scripts/sponsor_demo.py) uses one recorded Riverbit book for both products. The assumed return and volatility are illustrative inputs. No historical range bounds future losses.

## Make each agent easy to try

Use the [ASI:One links and Agentverse addresses](../README.md#use-it-on-asione). These are suggested prompts for the updated code. Verify the deployed responses before recording.

- **MarketGrid** — “Compare NVDA on Riverbit testnet and 1024EX against the Glasser share quote. Show funding and flag stale prices.” A missing quote must stay missing.
- **PositionForge** — “Review a paper long on Riverbit testnet NVDA. Use $10,000 capital, a 1% drawdown limit and a 50% position cap. Show me the plan before submission.” Supply the horizon and price assumptions when prompted.
- **ThesisLab** — Use the [natural-gas request](../packages/thesislab/examples/requests/energy_natgas_weather.json) for the recorded news comparison. For a new forecast, supply a future resolution time and confirm the source, strike and date match the market.
- **Finch** — Give another builder the [standalone skill](../finch/market-contract-normalizer/SKILL.md) and ask them to compare their own two markets. Save their install and output if they choose to share it.

## Where to invest next

1. **Glasser earnings calendar.** The catalog lists Nasdaq `/get_earnings_calendar` and Financial Datasets `/earnings` and `/kpi/guidance`. Inspect coverage, price and timestamp semantics before enabling any of them. Have MarketGrid flag earnings inside the holding period. Have ThesisLab separate guidance from reported results. In PositionForge, replay an explicit overnight gap alongside the share-range scenario. Test this with one date on each side of earnings. This is proposed work.
2. **Shelled AI.** The [organizer guide](https://tinyurl.com/4vm7phfc) lists every track. A useful Omni task would be a review screen that switches between a normal session and a winter natural-gas supply shock using saved, public inputs. Check its preview and tests against ThesisLab's computed values. Keep API keys and ledgers out of the preview.
3. **AIsa and Runware.** A second model via AIsa could extract contract terms independently and route disagreements to human review with the original quotes. Runware could create a background for a short explainer, with figures and labels rendered directly from verified Snowbank results. The guide lists other tracks for Runware and no separate AIsa prize. Both are optional.

## Account and submission checks from December 18

- **Prioritize the marketplace.** The [Crewbase submission](https://hackathons.crewbasecollective.com/h/14/submit) showed no linked purchases or listings at inspection. The [marketplace](https://hackathons.crewbasecollective.com/marketplace) showed 100 credits. List all three agents with test prompts. Test other builders' work before requesting access. Approval can commit credits.
- **Aim for three distinct outside creators.** The [event page](https://luma.com/finch-yeg0) gives different counts in the schedule and final-project rules. The guide also mixes counts. Three creations from three creators covers the strictest wording. Save the acquired status, creator, listing, exact input and output, and where each result was used. Credit them in the README and video.
- **Candidates only.** Check Shelf Elf by jyeh2 for discovering an external research agent, then test the result with MarketGrid's Agentverse check. Try SUBLET MCP by tasos for listing and creator attribution. Prefer a third builder with a finance feed, document extractor or receipt tool. Two products by one builder count as one creator. No purchase or successful integration is implied.
- **Finch and venues.** The [Riverbit Finch task](https://www.finchtech.ai/en/market/tasks/b900bb90-c502-4253-b698-2b531bb40a8a) showed 100/100. The [arena](https://pre.riverbit.io/agent-arena) has separate wallet permissions. Live read-only checks returned fresh Riverbit and 1024EX testnet marks. The 1024EX mainnet ticker was unavailable during the check. Keep the demo on paper or testnet. Publishing a skill on [Finch](https://www.finchtech.ai/en/market/explore) and showing an independent install are separate from local packaging.
- **Submit by 6 PM Pacific on December 18.** Check both Crewbase and the [ASI:One event](https://asi1.ai/events/b5af5928-5565-4847-abfc-dcdb721ce99a). Include the repository, agent addresses, a two-to-three-minute video and attribution. Verify each receipt separately.

## Cost and evidence

The [catalog search](https://app.glasser.ai/runs/tasks/tsk_737390097d42033b) used free discovery. The saved [AnyAPI quote](https://app.glasser.ai/runs/f6d1f67c-7e71-4661-9471-332ef0dd6a35) and [Serper news](https://app.glasser.ai/runs/a738c02d-c8f8-4800-9e67-d3861aa258fb) originally cost $0.0009 and $0.001. Replaying them costs $0.

New paid runs require a key and explicit opt-in. The local defaults are $0.05 per run and $0.25 cumulative **per product per Snowbank home**. Each process reserves the inspected maximum under a file lock before dispatch. An unsettled run keeps that reservation. Reconcile it against Glasser before changing the journal. These controls do not impose an account-wide limit across machines.
