# Venue and data-source API reference

Verified on 2026-12-18 (UTC) from this build machine by live requests, plus official
documentation read through the Aside browser. Each entry records what is reachable without
credentials, what needs a key, and what is blocked. Adapters must treat this table as the
contract and degrade to `unavailable` (with the reason) when reality differs.

| Source | Reachable here | Auth | Adapter status |
| --- | --- | --- | --- |
| Riverbit testnet (`pre-api.riverbit.io`) | yes (200) | none for `/info`; EIP-712 API-wallet signing for `/exchange` | live market data; orders not supported (would need a private key) |
| Riverbit mainnet API | `api.riverbit.io/info` → 403 | unknown | unavailable; documented |
| 1024EX testnet (`api-testnet-stable.1024ex.com`) | yes | none for public GETs; `X-API-KEY`/`X-TIMESTAMP`/`X-SIGNATURE` HMAC for orders | live market data; testnet orders only with a configured key |
| 1024EX mainnet (`api-mainnet.1024ex.com`) | yes | none for public GETs | live read-only market data |
| Kalshi (`api.elections.kalshi.com/trade-api/v2`) | yes | none for market data | live read-only |
| Polymarket Gamma (`gamma-api.polymarket.com`) + CLOB (`clob.polymarket.com`) | yes | none for reads | live read-only |
| Binance spot (`api.binance.com`) | **451 geo-blocked** | — | use `data-api.binance.vision` (official public mirror) |
| Binance spot mirror (`data-api.binance.vision`) | yes | none | live candles, book ticker, depth |
| Binance futures (`fapi.binance.com`) | **451 geo-blocked** | — | unavailable here; reason recorded |
| OKX public (`www.okx.com/api/v5/public`) | yes | none | optional funding/mark reference |
| Bybit public | **403 geo-blocked** | — | not used |
| Ethereum JSON-RPC (`ethereum-rpc.publicnode.com`) | yes (POST) | none (or `ETH_RPC_URL`) | Chainlink feed reads via `eth_call` |
| Agentverse search/insights | needs key | `Authorization: Bearer $AGENTVERSE_API_KEY` | live with key, else fixture |
| Glasser (`api.glasser.ai`) | needs key | `Authorization: Bearer $GLASSER_API_KEY` | free endpoints only unless paid runs are explicitly enabled |
| FRED | `api.stlouisfed.org` → 400 without key; `fred.stlouisfed.org/graph/fredgraph.csv` → 200 | `FRED_API_KEY` | keyless CSV fallback, JSON API with key |
| EIA (`api.eia.gov/v2`) | 403 without key | `EIA_API_KEY` | live with key, else fixture |
| NOAA (`api.weather.gov`) | yes | none (User-Agent required) | live forecasts/observations |
| BLS (`api.bls.gov/publicAPI/v2`) | yes | optional `BLS_API_KEY` (registrationkey) | live (keyless limits: 25 queries/day) |
| BEA (`apps.bea.gov/api/data`) | yes, but data needs `UserID` | `BEA_API_KEY` | live with key, else fixture |
| arXiv (`export.arxiv.org/api/query`) | yes (Atom XML) | none (≥3 s between calls) | live |
| Semantic Scholar Graph API | 429 without key under load | optional `SEMANTIC_SCHOLAR_API_KEY` (`x-api-key`) | live with backoff, else fixture |
| NBER (`www.nber.org/api/...`) | 403 to scripted clients | none | fixture fallback; documented |
| Central-bank research RSS (Fed, NY Fed, ECB, BIS) | yes | none | live listings |

## Riverbit (testnet perpetuals)

Docs: <https://github.com/RiverBit-dex/riverbit-mm-sdk/blob/main/docs/api-guide.md>,
<https://github.com/RiverBit-dex/riverbit-agent-task/blob/main/docs/agent-test-guide.md>.
Hyperliquid-style API. All market data is `POST https://pre-api.riverbit.io/info` with a JSON body.
Symbols are bare coins (`BTC`, `ETH`, `SOL`, also `NVDA`, `RBT`). Testnet chain id 12589.

| Request body | Returns |
| --- | --- |
| `{"type":"allMids"}` | `{"BTC":"44889.8", ...}` decimal-string mids |
| `{"type":"metaAndAssetCtxs"}` | `[meta, ctxs]`; `meta.universe[i]` = `{name, szDecimals, maxLeverage, marginMode, status, marketSlippage}`; `ctxs[i]` = `{openInterest, markPx, oraclePx, midPx, funding, nextFundingTime, fundingIntervalHours, dayNtlVlm, dayBaseVlm, prevDayPx, premium, impactPxs}` (index-aligned with `universe`) |
| `{"type":"fundingHistory","coin":"BTC","startTime":ms,"endTime":ms}` | `[{time, coin, fundingRate, premium}]` |
| `{"type":"l2Book","coin":"BTC"}` | `{coin, time, levels:[bids[{px,sz,n}], asks[{px,sz,n}]]}` |
| `{"type":"candleSnapshot","req":{"coin":"BTC","interval":"1h","startTime":ms,"endTime":ms}}` | `[{t,T,s,i,o,c,h,l,v,n}]` |
| `{"type":"meta"}` | contract metadata only |

Observed 2026-12-18: 21 assets; several fields are `null` on testnet (`funding`, `midPx`), and
`dayNtlVlm` can be `"0"`. Treat nulls as missing, never as zero. Rate limits: per-IP weights
(2 for `l2Book`/`allMids`, 20 for other info types), 429 with `Retry-After`; keep ≤2 concurrent requests.
Orders (`/exchange`) require EIP-712 signatures from an API wallet; Snowbank does not hold private keys, so
Riverbit execution is simulated against the observed testnet book.

## 1024EX (event markets and perps)

Docs: <https://docs.1024ex.com/docs/api>, OpenAPI <https://api-mainnet.1024ex.com/api-docs/openapi.json>,
agent manuals under <https://www.1024ex.com/skills/raw/>. Envelope: `{"success":true,"data":...,"meta":{requestId,timestamp}}`;
errors `{"success":false,"error":{code,codeNum,message,details}}`.

Prediction markets (`/api/v1/prediction/...`): `markets`, `markets/active`, `markets/trending`, `markets/ending-soon`,
`search?q=`, `collections`, `collections/{id}/markets`, `markets/{id}` (adds `resolutionSpec`, `resolutionTime`,
`finalizationDeadline`, `oracleType`, `challengeDurationSeconds`, `finalResult`), `markets/{id}/outcomes`
(`outcomeIndex, label, priceE6, volumeE6, supply`), `markets/{id}/stats`, `markets/{id}/orderbook?outcomeIndex=`
(`bids/asks[{price, shares, orderCount}]`), `markets/{id}/depth?outcomeIndex=`, `markets/{id}/trades`,
`markets/{id}/price-history?outcomeIndex=`. `priceE6`: 650000 = 0.65. Market ids are numeric strings; slugs work too.
Market `question` is often just an outcome label ("S&P 500", "December 31, 2026"); the real contract is the
collection/event name plus `resolutionSpec`, so normalization must read both.

Perps (`/api/v1/perp/...`): `markets`, `markets/{m}/ticker` (`lastPrice, markPrice, indexPrice, bid, ask, volume24h,
openInterest, fundingRate, nextFundingTime`), `orderbook` (`bids/asks [[price,size]]`), `klines`, `mark-price`,
`index-price` (with `components[{exchange,price,weight}]`), `funding-rate`, `funding-history`, `open-interest`.
Symbols `BTC-USDC`. Rate limits (`/api/v1/system/info`): read 50/s, order 10/s, 1,000 orders/day.
Orders: HMAC headers `X-API-KEY`, `X-TIMESTAMP` (±30 s), `X-SIGNATURE`; there is no separate paper endpoint.

## Kalshi (read-only)

Base `https://api.elections.kalshi.com/trade-api/v2`. `GET /markets?series_ticker=&event_ticker=&status=open&limit=`,
`GET /markets/{ticker}`, `GET /markets/{ticker}/orderbook`, `GET /events/{event_ticker}`, `GET /series/{series_ticker}`
(`settlement_sources[{name,url}]`, `contract_url`). Prices are fixed-point strings in dollars: `yes_bid_dollars`,
`yes_ask_dollars`, `no_bid_dollars`, `last_price_dollars`; sizes/volume `*_fp`. Contract fields: `strike_type`,
`floor_strike`, `cap_strike`, `close_time`, `expected_expiration_time`, `rules_primary`, `rules_secondary`,
`settlement_timer_seconds`, `can_close_early`. Example rule (KXBTC): "If the simple average of the sixty seconds
of CF Benchmarks' Bitcoin Real-Time Index (BRTI) before 2 AM EST is above 53799.99 at 2 AM EST on Dec 18, 2026,
then the market resolves to Yes."

## Polymarket (read-only)

Gamma `https://gamma-api.polymarket.com/markets?slug=|id=|closed=false&order=volume24hr`: `question`, `description`
(resolution rules), `resolutionSource`, `endDate`, `outcomes` and `outcomePrices` (JSON-encoded strings), `bestBid`,
`bestAsk`, `lastTradePrice`, `spread`, `volume24hr`, `liquidity`, `clobTokenIds` (JSON string), `orderPriceMinTickSize`,
`feeSchedule`, `negRisk`, `umaResolutionStatuses`. CLOB `https://clob.polymarket.com/book?token_id=` (`bids/asks
[{price,size}]` strings, `timestamp`), `/midpoint?token_id=`, `/prices-history?market=<token>&interval=1w&fidelity=60`.

## Binance (reference prices)

`api.binance.com` and `fapi.binance.com` return 451 from this location. The official public mirror
`https://data-api.binance.vision/api/v3/` serves `klines`, `ticker/24hr`, `ticker/bookTicker`, `depth`, `avgPrice`.
Funding from Binance is therefore `unavailable` here; OKX `GET /api/v5/public/funding-rate?instId=BTC-USDT-SWAP`
and `/api/v5/public/mark-price` are reachable references.

## On-chain (public RPC)

`POST https://ethereum-rpc.publicnode.com` JSON-RPC. Chainlink aggregator `latestRoundData()` (selector `0xfeaf968c`)
returns `(roundId, answer, startedAt, updatedAt, answeredInRound)`; BTC/USD `0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c`
and ETH/USD `0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419` use 8 decimals. Observed 2026-12-18 06:47Z: BTC/USD 44,763.47,
`updatedAt` 06:37:47Z, while Binance best bid was 44,867.03: a heartbeat-driven oracle lag worth flagging.

## Agentverse (insights)

`POST https://agentverse.ai/v1/search/agents` (body `search_text`, `filters`, `sort`, `limit`) → `agents[]` with
`total_interactions`, `recent_interactions`, `recent_success_rate`, `rating`. `GET /v1/search/analytics/insights/{address}?contract=mainnet`
→ `asi1_total_interactions`, `asi1_recent_timedout_interactions`, `recent_uptime`, `avg_response_time` (unit undocumented),
`rating`. `GET /v1/search/agents/interactions/{address}` → daily counts. Auth: `Authorization: Bearer <AGENTVERSE_API_KEY>`.
Chat protocol: `AgentChatProtocol` 0.3.0 (`ChatMessage`, `ChatAcknowledgement`, `TextContent`, `StartSessionContent`, `EndSessionContent`).

## Glasser (company, market, research, SEC data)

Base `https://api.glasser.ai`, `Authorization: Bearer $GLASSER_API_KEY`, 600 req/min. Free: `GET /public/catalog`,
`GET /v1/balance`, `POST /v1/endpoints/search`, `POST /v1/endpoints/inspect`. Paid per run: `POST /v1/runs`
(`Idempotency-Key` header) and normalized routes `POST /v1/solutions/gtm/company_intelligence`, `.../web_research`,
`.../market_data` (includes stock quotes), `POST /v1/solutions/finance/sec_filings`. New accounts get a small free credit.
Snowbank never spends money: paid runs stay disabled unless `SNOWBANK_GLASSER_ALLOW_RUNS=1`, and each run carries
`max_charge` ≤ `SNOWBANK_GLASSER_MAX_CHARGE_USD` (default 0.05).

## Official data and research

- FRED: `https://api.stlouisfed.org/fred/series/observations?series_id=&api_key=&file_type=json`; keyless
  `https://fred.stlouisfed.org/graph/fredgraph.csv?id=SERIES` (slow, ~8 s).
- EIA v2: `https://api.eia.gov/v2/<route>/data?api_key=...` (e.g. `natural-gas/stor/wkly`, `electricity/rto/region-data`).
- NOAA: `https://api.weather.gov/points/{lat},{lon}` → forecast URLs; `gridpoints/.../forecast`; requires a User-Agent.
- BLS: `POST https://api.bls.gov/publicAPI/v2/timeseries/data/` `{"seriesid":[...],"startyear":..,"endyear":..,"registrationkey":..}`.
- BEA: `https://apps.bea.gov/api/data?UserID=...&method=GetData&datasetname=NIPA&TableName=T10101&Frequency=Q&Year=...`.
- arXiv: `http://export.arxiv.org/api/query?search_query=all:...&max_results=` (Atom).
- Semantic Scholar: `https://api.semanticscholar.org/graph/v1/paper/search?query=&fields=title,abstract,year,authors,citationCount,externalIds,url,openAccessPdf`.
- Central-bank research feeds: Federal Reserve FEDS/IFDP, NY Fed Staff Reports, ECB working papers, BIS working papers (RSS).
