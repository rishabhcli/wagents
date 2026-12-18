# MarketGrid snapshot ✅ complete
> **Question:** Which Agentverse agents serve Bitcoin price data, and how reliable are they (interactions, success rate, timeouts, response time)?
As of **2026-12-18T10:07:35Z** · valid until **2026-12-19T10:07:05Z** · data `fixture` · inference `fixture` · request `mar-d0c26c5bbfe94b8b859c`
**Evidence:** Sufficient evidence: 1 requirement(s) met, 0 weak, 0 missing

## Answer
All three Bitcoin-price agents on Agentverse are currently unresponsive or inactive

As of 2026-12-18T10:07:35Z, three Agentverse agents were identified for Bitcoin price data: crypto-price-agent, Crypto Pricer 2.0, and Price BTC Data Request Agent. Both crypto-price-agent (last updated 2026-05-22T20:19:02Z) and Crypto Pricer 2.0 (last updated 2026-10-03T18:27:22Z) are listed as active but flagged unresponsive. Price BTC Data Request Agent is inactive, last updated 2025-10-25T11:10:23Z. Ratings are low across the board: 2.7, 2.6, and 0.3 respectively. None of the three agents have any recent successful interactions on the ASI1 network (all showing 0.0). The evidence is marked as sufficient to answer the reliability question, but no actual price data is available from these agents.

All three agents are effectively offline—two marked unresponsive despite active listings, one explicitly inactive—so no live Bitcoin price feed is available from these sources.

Average response time is missing for all three agents; Agentverse returned no usable value and these were treated as missing, not zero.

Recent uptime is also missing for the inactive Price BTC Data Request Agent.

Interaction scores are extremely low (0.0017, 0.0001, and 0.0 respectively), and listing ratings range from only 0.3 to 2.7, indicating poor historical reliability.

_Narrative: model output (fixture), every number verified against computed facts._

## Cross-venue comparison
_No comparable prices or funding rates for this request._

## Agent insights
| agent | address | listed total | listed recent | ASI:One total | ASI:One recent | recent ok | recent timeouts | uptime | rating | success rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| crypto-price-agent | agent1q2qgae6su3gg… | 106,070.00 | 14.00 | 6.00 | 0 | 0 | 0 | 1.00 | 2.70 | — |
| Crypto Pricer 2.0 | agent1qfemn54tc78w… | 448.00 | 8.00 | 13.00 | 0 | 0 | 0 | 1.00 | 2.60 | — |
| Price BTC Data Request Agent | agent1qfvwdag6z597… | 20,158.00 | 0 | 0 | 0 | 0 | 0 | — | 0.3000 | — |
_Listed counts come from the Agentverse search listing; ASI:One counts from agent analytics._

## Derived metrics
_No derived metrics for this request._

## Flags
- **info** `missing_value` agentverse returned no usable value for avg_response_time of agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg (avg_response_time=None); treated as missing, not zero
- **info** `missing_value` agentverse returned no usable value for avg_response_time of agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv (avg_response_time=None); treated as missing, not zero
- **info** `missing_value` agentverse returned no usable value for avg_response_time of agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq (avg_response_time=None); treated as missing, not zero
- **info** `missing_value` agentverse returned no usable value for recent_uptime of agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq (recent_uptime=None); treated as missing, not zero

## Anomalies
- **agent_unresponsive** (warning): Agentverse marks crypto-price-agent as unresponsive (listing status 'active', last updated 2026-05-22T20:19:02Z)
  - possible: the agent process or its mailbox is offline
  - possible: recent requests timed out
  - possible: the listing flag lags a recovered agent
- **agent_unresponsive** (warning): Agentverse marks Crypto Pricer 2.0 as unresponsive (listing status 'active', last updated 2026-10-03T18:27:22Z)
  - possible: the agent process or its mailbox is offline
  - possible: recent requests timed out
  - possible: the listing flag lags a recovered agent
- **agent_inactive** (info): Agentverse lists Price BTC Data Request Agent as inactive (last updated 2025-10-25T11:10:23Z)
  - possible: the agent is not currently running
  - possible: the listing is abandoned

## Invalidation conditions
| condition | operator | threshold | current | deadline |
| --- | --- | --- | --- | --- |
| agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg listing_total_interactions becomes stale at 2026-12-19T10:07:05Z (tolerance 86400s) | age_exceeds | 86,400.00 | 29.53 | 2026-12-19T10:07:05Z |
| agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv listing_total_interactions becomes stale at 2026-12-19T10:07:05Z (tolerance 86400s) | age_exceeds | 86,400.00 | 29.53 | 2026-12-19T10:07:05Z |
| agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq listing_total_interactions becomes stale at 2026-12-19T10:07:05Z (tolerance 86400s) | age_exceeds | 86,400.00 | 29.53 | 2026-12-19T10:07:05Z |

## Evidence verdict
**Sufficient** — Sufficient evidence: 1 requirement(s) met, 0 weak, 0 missing
- ✓ agent insight metrics present

## Instruments
| id | status | resolution | requested by | note |
| --- | --- | --- | --- | --- |
| agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg | resolved | explicit_request | agent search 'BTC price data' | crypto-price-agent |
| agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv | resolved | explicit_request | agent search 'BTC price data' | Crypto Pricer 2.0 |
| agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq | resolved | explicit_request | agent search 'BTC price data' | Price BTC Data Request Agent |

## Sources
| source | resource | status | retrieved | latency | note |
| --- | --- | --- | --- | --- | --- |
| agentverse | insights:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:mainnet | fixture | 2026-12-18T10:07:05.781599Z |  |  |
| agentverse | insights:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:mainnet | fixture | 2026-12-18T10:07:05.940773Z |  |  |
| agentverse | insights:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:mainnet | fixture | 2026-12-18T10:07:05.932680Z |  |  |
| agentverse | search:btc price data:5 | fixture | 2026-12-18T10:07:05.470215Z |  |  |

## Notices
- ℹ️ **fixture_data**: data mode 'fixture': every value was replayed from recorded fixtures captured 2026-12-18T10:07:05.470215Z … 2026-12-18T10:07:05.940773Z; nothing here is live

## Provenance
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:asi1_recent_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg?contract=mainnet · retrieved 2026-12-18T10:07:05.781599Z · fixture agentverse/insights_agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg_mainnet.json · raw `asi1_recent_interactions`=0
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:asi1_recent_success_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg?contract=mainnet · retrieved 2026-12-18T10:07:05.781599Z · fixture agentverse/insights_agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg_mainnet.json · raw `asi1_recent_success_interactions`=0
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:asi1_recent_timedout_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg?contract=mainnet · retrieved 2026-12-18T10:07:05.781599Z · fixture agentverse/insights_agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg_mainnet.json · raw `asi1_recent_timedout_interactions`=0
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:asi1_total_interactions` = 6.0000 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg?contract=mainnet · retrieved 2026-12-18T10:07:05.781599Z · fixture agentverse/insights_agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg_mainnet.json · raw `asi1_total_interactions`=6
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:avg_response_time` = — unspecified units (undocumented) · unknown (29s) · conf 0.00 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg?contract=mainnet · retrieved 2026-12-18T10:07:05.781599Z · fixture agentverse/insights_agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg_mainnet.json · raw `avg_response_time`=None
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:interactions_score` = 0.00169 score · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg?contract=mainnet · retrieved 2026-12-18T10:07:05.781599Z · fixture agentverse/insights_agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg_mainnet.json · raw `interactions_score`=0.0016946163830318555
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:listing_rating` = 2.7000 rating (0-5) · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg].rating`=2.7
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:listing_recent_interactions` = 14.0000 interactions · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg].recent_interactions`=14
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:listing_total_interactions` = 106,070.0000 interactions · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg].total_interactions`=106070
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:rating` = 2.7000 rating (0-5) · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg?contract=mainnet · retrieved 2026-12-18T10:07:05.781599Z · fixture agentverse/insights_agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg_mainnet.json · raw `rating`=2.7
- `obs:agent:agentverse:agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg:recent_uptime` = 1.0000 ratio (non-timeout share) · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg?contract=mainnet · retrieved 2026-12-18T10:07:05.781599Z · fixture agentverse/insights_agent1q2qgae6su3ggjljmz6jkn046wpzqlwaj3t5xlrkx3yey463xh327y30w2fg_mainnet.json · raw `recent_uptime`=1.0
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:asi1_recent_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv?contract=mainnet · retrieved 2026-12-18T10:07:05.940773Z · fixture agentverse/insights_agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv_mainnet.json · raw `asi1_recent_interactions`=0
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:asi1_recent_success_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv?contract=mainnet · retrieved 2026-12-18T10:07:05.940773Z · fixture agentverse/insights_agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv_mainnet.json · raw `asi1_recent_success_interactions`=0
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:asi1_recent_timedout_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv?contract=mainnet · retrieved 2026-12-18T10:07:05.940773Z · fixture agentverse/insights_agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv_mainnet.json · raw `asi1_recent_timedout_interactions`=0
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:asi1_total_interactions` = 13.0000 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv?contract=mainnet · retrieved 2026-12-18T10:07:05.940773Z · fixture agentverse/insights_agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv_mainnet.json · raw `asi1_total_interactions`=13
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:avg_response_time` = — unspecified units (undocumented) · unknown (29s) · conf 0.00 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv?contract=mainnet · retrieved 2026-12-18T10:07:05.940773Z · fixture agentverse/insights_agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv_mainnet.json · raw `avg_response_time`=None
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:interactions_score` = 0.000125 score · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv?contract=mainnet · retrieved 2026-12-18T10:07:05.940773Z · fixture agentverse/insights_agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv_mainnet.json · raw `interactions_score`=0.0001250929576105237
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:listing_rating` = 2.6000 rating (0-5) · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv].rating`=2.6
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:listing_recent_interactions` = 8.0000 interactions · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv].recent_interactions`=8
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:listing_total_interactions` = 448.0000 interactions · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv].total_interactions`=448
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:rating` = 2.6000 rating (0-5) · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv?contract=mainnet · retrieved 2026-12-18T10:07:05.940773Z · fixture agentverse/insights_agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv_mainnet.json · raw `rating`=2.6
- `obs:agent:agentverse:agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv:recent_uptime` = 1.0000 ratio (non-timeout share) · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv?contract=mainnet · retrieved 2026-12-18T10:07:05.940773Z · fixture agentverse/insights_agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv_mainnet.json · raw `recent_uptime`=1.0
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:asi1_recent_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq?contract=mainnet · retrieved 2026-12-18T10:07:05.932680Z · fixture agentverse/insights_agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq_mainnet.json · raw `asi1_recent_interactions`=0
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:asi1_recent_success_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq?contract=mainnet · retrieved 2026-12-18T10:07:05.932680Z · fixture agentverse/insights_agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq_mainnet.json · raw `asi1_recent_success_interactions`=0
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:asi1_recent_timedout_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq?contract=mainnet · retrieved 2026-12-18T10:07:05.932680Z · fixture agentverse/insights_agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq_mainnet.json · raw `asi1_recent_timedout_interactions`=0
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:asi1_total_interactions` = 0 interactions · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq?contract=mainnet · retrieved 2026-12-18T10:07:05.932680Z · fixture agentverse/insights_agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq_mainnet.json · raw `asi1_total_interactions`=0
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:avg_response_time` = — unspecified units (undocumented) · unknown (29s) · conf 0.00 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq?contract=mainnet · retrieved 2026-12-18T10:07:05.932680Z · fixture agentverse/insights_agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq_mainnet.json · raw `avg_response_time`=None
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:interactions_score` = 0 score · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq?contract=mainnet · retrieved 2026-12-18T10:07:05.932680Z · fixture agentverse/insights_agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq_mainnet.json · raw `interactions_score`=0.0
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:listing_rating` = 0.3000 rating (0-5) · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq].rating`=0.3
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:listing_recent_interactions` = 0 interactions · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq].recent_interactions`=0
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:listing_total_interactions` = 20,158.0000 interactions · fresh (30s) · conf 0.68 · agentverse [FIXTURE] · POST https://agentverse.ai/v1/search/agents {"limit":5,"search_text":"BTC price data","sort":"relevancy"} · retrieved 2026-12-18T10:07:05.470215Z · fixture agentverse/search_btc_price_data_5.json · raw `agents[address=agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq].total_interactions`=20158
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:rating` = 0.3000 rating (0-5) · fresh (29s) · conf 0.68 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq?contract=mainnet · retrieved 2026-12-18T10:07:05.932680Z · fixture agentverse/insights_agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq_mainnet.json · raw `rating`=0.3
- `obs:agent:agentverse:agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq:recent_uptime` = — ratio (non-timeout share) · unknown (29s) · conf 0.00 · agentverse [FIXTURE] · https://agentverse.ai/v1/search/analytics/insights/agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq?contract=mainnet · retrieved 2026-12-18T10:07:05.932680Z · fixture agentverse/insights_agent1qfvwdag6z5976uxlgw90uf7j3f09ks2q8zdcdnxumckmvmkan4eey6k5lpq_mainnet.json · raw `recent_uptime`=None

## Run metadata
- Request `mar-d0c26c5bbfe94b8b859c` · marketgrid 0.1.0 · schema marketgrid.v1
- As of 2026-12-18T10:07:35Z · started 2026-12-18T10:26:16.464480Z · 4 ms
- Data mode `fixture` · inference mode `fixture` (model `us.anthropic.claude-opus-4-6-v1`; calls: fixture=2)
- Code `b87d2ffc0079-dirty` · config `502be25d844af9e2` · input sha256 `0f985b754e20f1b9…`
  - inference `marketgrid.parse_request` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:06:04.349576Z
  - inference `marketgrid.narrative` → fixture (us.anthropic.claude-opus-4-6-v1); recorded 2026-12-18T10:23:36.524611Z
