# PositionForge

PositionForge turns a trader's own thesis into a constrained, sized and paper-executed portfolio
across perpetuals (Hyperliquid, Riverbit testnet, 1024EX) and binary event contracts (Kalshi, Polymarket,
1024EX). You bring the views; PositionForge builds joint scenarios across every instrument, checks
whether each hedge really offsets the risk it is meant to offset (same index, strike, instant and
window, or a quantified proxy), sizes positions with capped fractional Kelly under CVaR, drawdown,
concentration, leverage and liquidity limits, writes the exact orders, simulates fills against the
observed order books, and keeps an append-only, hash-chained ledger of orders, fills, funding,
marks and settlements that replays to the same P&L.

It needs nothing from MarketGrid or ThesisLab: a request with instruments, views and limits is
enough. Execution is **paper or 1024EX testnet only**; there is no mainnet order route.

## Quick start

```bash
# Offline demo: replays real recorded venue payloads and real recorded Claude outputs (no network, no keys)
uv run positionforge --data-mode fixture --inference-mode fixture demo --out /tmp/pf-demo

# One example as a Markdown report
uv run positionforge --data-mode fixture --inference-mode fixture run \
  --request packages/positionforge/examples/requests/btc_perp_hedged_kalshi.json --format markdown

# Live: real venue data now, real Bedrock inference (edit as_of / horizon in the request first)
uv run positionforge --data-mode live --inference-mode live run --request my_request.json --format both

# Ledger: list, show, verify + replay, mark to market (accrues funding, records settlements, fires stops)
uv run positionforge ledger list
uv run positionforge ledger replay <portfolio_id>
uv run positionforge ledger mark <portfolio_id> [--execute-exits]

# 1024EX testnet account behind EX1024_TESTNET_API_KEY (auth check, balance, faucet allowance)
uv run positionforge testnet status
uv run positionforge testnet faucet --amount 1000      # free testnet USDC, testnet-only route

# Local HTTP API (OpenAPI at http://127.0.0.1:8103/docs) and local uAgent
uv run positionforge serve --port 8103
uv run positionforge agent --port 8003
uv run positionforge call --target <agent address> --request packages/positionforge/examples/requests/low_liquidity_cap.json
uv run positionforge chat --target <agent address> --port 8093 "Long 0.05 BTC on Riverbit testnet ..."

uv run positionforge schema request          # JSON Schema of positionforge.v1
```

Exit codes: `0` complete/partial/insufficient evidence, `2` invalid request, `3` rejected, `1` error.

## Modes

| Setting | Values | Meaning |
| --- | --- | --- |
| `--data-mode` | `live`, `auto`, `cached`, `fixture` | Venue data from the network, network then cache then fixture, cache only, or committed recordings only. Every value carries its status. |
| `--inference-mode` | `live`, `auto`, `cached`, `fixture`, `off` | Claude on Bedrock, with the same fallbacks. `off` returns the deterministic result only (`status = partial`). |
| `execution.mode` | `paper`, `testnet` | Anything else raises `ExecutionForbidden` (HTTP 403, exit 1) before any work is done. |

In `fixture` data mode nothing is sent anywhere: a recorded 1024EX testnet reply is replayed and
labelled `replayed`, and whether credentials were configured is taken from the recording (a
boolean, never the key), so a replay reproduces the original refusal or submission on any machine.

## Safety model

* **Two execution modes only.** `paper` simulates every order against the order book observed at
  decision time. `testnet` signs and sends orders for 1024EX *testnet* instruments to
  `https://api-testnet-stable.1024ex.com` and simulates every other venue on paper (each order and
  fill is labelled `paper` or `testnet`). Any other mode raises `ExecutionForbidden`.
* **One order host.** Every authenticated request (orders, account reads, faucet) goes through
  `Ex1024TestnetClient`, which refuses any URL whose scheme is not `https` or whose host is not
  `api-testnet-stable.1024ex.com`. Tests prove that mainnet, plain HTTP, look-alike hosts, Kalshi,
  Polymarket and Riverbit order URLs are refused, that the client cannot be re-pointed at mainnet,
  that a full testnet-mode run sends exactly one POST and only to the testnet host, and a static
  scan finds no other network write in the package (the only other POST is Riverbit's read-only
  `/info`).
* **Testnet needs credentials and a live book.** Without `EX1024_TESTNET_API_KEY` /
  `EX1024_TESTNET_API_SECRET` (environment or `~/.snowbank/secrets.env`, read only via
  `Settings.secret`, never logged) testnet mode refuses with the reason, unless the request sets
  `allow_paper_fallback: true`, in which case it runs on paper and says so. Testnet orders are sent
  only in `live`/`auto` data mode against a live book, never against cached or replayed data.
* **No wallets.** No private keys, seed phrases or wallet signatures anywhere. Riverbit's
  `/exchange` needs EIP-712 wallet signatures, so Riverbit execution is simulated against its live
  testnet book. Kalshi, Polymarket and 1024EX mainnet are read-only.
* **Signing.** HMAC-SHA256 over `X-TIMESTAMP || METHOD || PATH || BODY` with the secret as raw ASCII,
  headers `X-API-KEY`, `X-TIMESTAMP` (ms, unique per request), `X-SIGNATURE`; verified against the
  venue's published known-answer vectors.
* **The model never sets numbers.** Claude parses messy views and constraints, extracts settlement
  terms with verbatim quotes and writes the explanation. Sizes, prices, fills, fees, P&L and risk
  come from deterministic code; prose numbers are checked against computed facts and withheld if
  they do not match.
* **Review before execution in chat.** Chat requests run plan-only first (`execution.submit=false`):
  full orders, sizes, risk and hedge checks, but no fills, no order sent and no ledger written. The
  review card's approve action re-runs the request with `execution.approved_plan` = the plan's
  `metadata.input_sha256`; such a request executes only if it is exactly the reviewed plan (same
  seed, so the same numbers on the same data) and only once (a second run is refused because its
  ledger exists). The allowed modes are unchanged.

## Request contract (`positionforge.v1`)

Full JSON Schema: `uv run positionforge schema request` or `GET /v1/schema/request`. Unknown fields
are rejected; every timestamp is ISO-8601 and normalised to UTC.

| Field | Type / default | Meaning |
| --- | --- | --- |
| `portfolio_name` | string, required | Label for the portfolio and its ledger |
| `capital`, `currency` | number > 0, required; `USD` \| `USDC` \| `USDT` | Capital the limits refer to |
| `instruments[]` | required | `id` (your label), `venue`, `symbol`, optional `kind`, `allowed_sides`, `terms`, `tradable` |
| `probability_views[]` | `[]` | `instrument_id`, `probability` in (0, 1) (0 and 1 are refused), `source`, `as_of`, `note` |
| `price_views[]` | `[]` | `underlying`, `expected_return` (to the time stop), `volatility_annualized`, `anchors[]` (`price`, `probability_above`), `source`, `as_of` |
| `limits` | required | see below |
| `allowed_venues` | venues of the instruments | Orders are placed only on these venues |
| `execution` | paper | see below |
| `horizon` | required | `horizon_end` (positions are evaluated and, by default, closed here; at most one year), `decision_deadline` (no orders after it) |
| `rules` | | `stop_loss_pct`, `take_profit_pct`, `time_stop`, `min_edge_bps`, `rebalance_drift_pct`, `rebalance_price_move_pct` (0.02), `hedges[]`, `constraints_text` |
| `costs` | | `fees` and `funding_rate_per_interval` overrides by instrument id, `slippage_model` (`observed_book` \| `fixed_bps`), `fixed_slippage_bps` (10), `max_slippage_bps` (75), `max_book_participation` (0.25), `source_basis_vol_bps` (6) |
| `fixed_positions[]` | null | Evaluate these exact positions (`instrument_id`, `side`, `size`) instead of optimising; breaches are rejected with the largest compliant scale |
| `scenario_count` | 4000 | Monte Carlo scenarios (500 to 20000) |
| `as_of`, `rng_seed` | now; derived from the request hash | Analysis clock and simulation seed (both reported) |
| `pretrade_checks[]` | `[]` | Checks run before the request (`source`, `severity` info/warning/critical, `message`, `instrument_ids`, `reference`), e.g. MarketGrid's feed and settlement check; reported as `pretrade_check` notices and recorded in the ledger; they never change sizes |

[Replay crypto, equity and mixed portfolios](../examples/depth/README.md) using public recordings.
`hyperliquid` accepts coins such as `ETH` and active equity perpetuals such as `xyz:NVDA`.
Hyperliquid orders are paper only. Coinbase and Kraken USD spot, the Deribit USD index and
Yahoo share prices are read-only references. No stock order is created. The simulator assumes
a 4.5 bps taker fee unless supplied in `costs.fees`, and a $10 minimum notional. Check these
assumptions for the contract. Funding uses the [hourly rate](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding).

Other venues include `riverbit_testnet` (`BTC`), `1024ex_testnet` / `1024ex_mainnet` (perps `BTC-USDC`,
or a numeric event-market id), `kalshi` (market ticker, e.g. `KXBTCD-26DEC1817-T44499.99`),
`polymarket` (market slug or id), `binance` (`BTCUSDT`, reference only). `terms` lets the buyer pin
settlement terms (`underlying`, `reference_index`, `comparator`, `strike`, `strike_upper`,
`settlement_time`, `averaging_window_seconds`, `payout_per_contract`); overrides are reported.

| `limits` field | Default | Meaning |
| --- | --- | --- |
| `max_drawdown_pct` | required | Peak-to-trough loss budget (fraction of capital): caps the 95th-percentile path drawdown and the CVaR tail loss |
| `max_position_pct` | 0.25 | Per position: perp notional or binary premium, fraction of capital |
| `max_loss_per_position_pct` | null | Worst-case loss budget per position |
| `max_concentration_pct` | 0.6 | Gross exposure per underlying/event cluster |
| `max_gross_leverage` | 2.0 | Gross notional / capital |
| `kelly_fraction` | 0.25 | Fraction of full Kelly allowed per position |
| `cvar_confidence` | 0.95 | CVaR tail |
| `risk_aversion` | 3.0 | CARA coefficient per unit of capital (the utility the optimiser maximises) |

Conflicting limits are invalid (`max_loss_per_position_pct > max_drawdown_pct`,
`max_position_pct > max_concentration_pct`).

| `execution` field | Default | Meaning |
| --- | --- | --- |
| `mode` | `paper` | `paper` or `testnet`; anything else is refused |
| `submit` | true | false = build and validate orders only (`plan_only`): no fills, nothing sent, no ledger |
| `approved_plan` | null | Chat review: `input_sha256` of the approved plan-only run; the request executes only if it is that plan, once |
| `allow_paper_fallback` | false | testnet without credentials: simulate on paper instead of refusing |
| `order_style`, `limit_offset_bps`, `time_in_force` | `limit`, 10, `IOC` | Limit = touch ± offset; sizing never exceeds what that limit can fill |
| `max_quote_age_seconds` | 900 | Older books are not traded |
| `leverage` | 2 | Sent with 1024EX testnet perp orders |

`hedges[]`: `primary`, `hedge`, `relation` (`protective`: the hedge must pay when the primary loses;
`offset_same_event`: opposite sides of one event), `ratio` (hedge units per primary unit; default
chosen as below), `required` (true: reject the portfolio if the hedge is not valid).

## Response contract

Envelope fields follow `docs/architecture.md` (`schema_version`, `status`, `notices`, `sources`,
`metadata` with request id, data and inference modes, every model call, input hash and seed).

| Field | Meaning |
| --- | --- |
| `decision` | `positions`, `no_position` or `rejected` (with `rejection_reasons`) |
| `execution_mode`, `execution_notice` | `paper`, `testnet` or `plan_only`, and a plain statement of what was and was not sent |
| `instruments[]` | Normalised snapshot per instrument: kind, books (with derivation, e.g. Kalshi YES asks = 1 − NO bids), mark, funding, tick/lot/min size, fee model, settlement terms with verified quotes, provenance |
| `views[]` | Buyer probability, model probability after pooling, market bid/ask/mid, edge after costs for YES and NO, view age |
| `scenario_model` | Method, scenario count, steps, seed, per-underlying anchor/vol/drift, view targets vs achieved, effective sample size, equations |
| `allocation[]` | Side, size, entry estimate, notional, weight, margin, expected and worst-case P&L, max-loss bound, full and capped Kelly, every cap and which binds, fees, funding, slippage |
| `metrics` | Distribution (expected, median, P5/P95, worst, best, CVaR, probability of loss), max-loss bound, P95 and expected path drawdown vs the limit, certainty equivalent, gross/net exposure, concentration by cluster and venue, capital used, costs, scale factor, binding limits |
| `hedges[]` | Verdict (`valid`, `proxy`, `partial_window`, `invalid`, `ambiguous`), reasons, term-by-term comparison, ratio and how it was chosen, unhedged vs hedged P5, basis note |
| `orders[]` | Exact orders: client id, venue symbol, action, side, type, limit, size, TIF, execution mode, `submission` (`simulated`, `sent`, `replayed`, `not_sent`), status, reject reason, venue reply, wire payload |
| `fills[]`, `settlements[]` | Fill ledger (price, size, fee, slippage vs mid, book status) and settlement ledger (pending until `ledger mark` records the venue result) |
| `positions[]`, `results` | Replayed from the ledger: entry, mark, realised/unrealised, fees, funding, cash, equity |
| `attribution[]` | Expected at the horizon (price, funding, fees, slippage, settlement) and realised to date |
| `triggers[]` | Entry, stop, take-profit, rebalance, settlement, hedge expiry, time stop, terms change, deadline |
| `assumptions[]` | Every modelling input with its source (`observed`, `request`, `derived`, `default_assumption`) |
| `not_traded[]` | Instruments or groups left out, with the reason |
| `ledger` | Portfolio id, ledger path relative to `SNOWBANK_HOME`, events written, head hash |
| `narrative` | Model-written explanation; numbers verified against computed facts |

## How a portfolio is built

1. **Load and normalise.** Each venue adapter fetches through the core source gateway (live,
   cached or recorded, always labelled) and returns one common instrument shape that keeps payoff
   and settlement differences: perps carry mark, index, funding rate and interval, tick/lot/min
   notional, max leverage and a two-sided book; binaries carry YES and NO books (Kalshi's YES asks
   are derived from NO bids as 1 − p, and labelled so), payout per contract, the venue rule text and
   structured settlement fields. Books older than `max_quote_age_seconds`, expired contracts and
   payloads that do not match the venue's documented shape make an instrument non-tradable, with
   the reason.
2. **Settlement terms.** Claude reads the venue rule text and proposes underlying, reference index,
   comparator, strike, settlement instant and averaging window, each with a verbatim quote. A value
   is used only if its quote occurs in the rule text (and a strike only if the number itself does);
   Kalshi's structured fields win over the text, elsewhere the verified text wins; disagreements
   become listed ambiguities, and buyer overrides win and are reported.
3. **Scenarios.** Joint paths for every underlying on a grid that includes each settlement instant:

   `ln S(t+dt) = ln S(t) + (mu − sigma²/2) dt + sigma √dt Z`, `Z ~ N(0, Corr)`

   For crypto, `sigma` uses up to 168 hourly closes on Hyperliquid or Binance. For equity perpetuals
   it uses up to 61 completed regular closes on Yahoo, annualized at 252 sessions. A buyer can
   supply volatility directly. Without an override the Hyperliquid and equity paths require usable
   history, with at least 24 hourly crypto closes or 25 daily stock closes. A fresh regular-session
   share price anchors a stock scenario when available. Otherwise a notice identifies the fallback
   oracle or mark. The perpetual path continues through nights and weekends.
   `Corr` uses shared hourly bars for crypto portfolios and overlapping Yahoo daily dates for
   portfolios containing stocks. UTC and US closing times differ. The prior drift `mu = ln(1 + r) / T` for an expected
   return `r`, or the mean of `mu_i = (sigma √t_i Phi⁻¹(p_i) − ln(S0 / K_i)) / t_i + sigma²/2` over
   probability anchors. A contract settling on index `I` sees `S(t) · exp(e_I,t)` with
   `e ~ N(0, b²)` (`b = source_basis_vol_bps`, zero for the chosen scenario reference), so two contracts on
   different indices can disagree at the same instant. Events that are not price conditions are
   independent Bernoulli draws at the buyer's (or the market's) probability.
4. **Views.** Probability and return views become expectation constraints and the scenario weights
   are the minimum-relative-entropy posterior (entropy pooling, damped Newton on the dual):

   `q = argmin KL(q ‖ p)` subject to `E_q[g_j] = v_j`

   Targets outside what reweighting can reach are clamped and reported; the effective sample size
   `1 / Σ q²` is reported.
5. **Leg payoffs** per unit, scenario by scenario, after every cost:
   * perps: entry at the average price of walking the book for the capped size (limit-aware),
     `d · (S_exit − entry) − fees_in − fees_out − funding`, where the exit is the first grid point
     that crosses the stop or take-profit (gaps beyond the stop are kept) or the time stop, the exit
     pays the observed half-spread and taker fee, and funding = `d · rate · entry · hours / interval`
     (longs pay a positive rate);
   * binaries held to settlement: `payout · 1[condition] − entry − fee` (Kalshi fee
     `ceil_to_cent(0.07 · C · P · (1 − P))`; Polymarket `C · rate · (P(1 − P))^exponent` from the
     market's fee schedule); settling after the time stop: exit at the model value
     `Phi(d2)` of a driftless log-normal digital, minus half-spread and fee; an independent event
     that settles after the time stop exits at today's mid, so its edge is not counted.
6. **Hedges.** `offset_same_event` is `valid` only if underlying, index/source, comparator, strike,
   settlement instant (±60 s) and averaging window all match (or venue metadata links the markets);
   any mismatch is `invalid` (the legs can both lose and are never netted), a missing term
   `ambiguous`. `protective` needs the same underlying and negative scenario correlation; a hedge
   that settles before the primary exits is `partial_window`; different settlement indices make it
   a `proxy` with the basis quantified. The ratio is the buyer's, else the minimum-variance
   `h* = −Cov(P_p, P_h) / Var(P_h)`; for protective hedges the coverage among 100 %, 75 % and 50 %
   of `h*` with the highest certainty equivalent is used. A required hedge that is not accepted
   rejects the portfolio.
7. **Caps** per position or hedge group (in group units): position size, loss budget,
   `kelly_fraction · f*` with binary Kelly `f* = (p − c) / (1 − c)` or linear Kelly
   `f* = E[r] / Var[r]`, liquidity = `max_book_participation` × visible depth inside the tighter of
   the slippage band and the order's own limit price, and cluster concentration.
8. **Optimisation.** Cyclic coordinate ascent (golden-section line search inside each cap) on the
   CARA certainty equivalent

   `CE = −(C / gamma) · ln E_q[exp(−gamma · X / C)]`

   then the largest uniform scale that satisfies CVaR, P95 path drawdown, gross leverage, capital
   and concentration; sizes are rounded down to venue lots and minimums, every leg is re-walked at
   its final size, and a portfolio whose CE is not positive becomes `no_position`.
   `CVaR_c = E_q[X | X in the worst (1 − c) tail]`; path drawdown is `max_t (max_{s≤t} V_s − V_t)`
   on the mark-to-market path.
9. **Orders and fills.** Exact venue orders (1024EX bodies are the real wire format; other venues
   get a simulated descriptor) are validated (venue allowed, deadline, lot/min size, min notional,
   price inside (0, payout) for binaries) and then simulated on paper against the observed book or,
   in testnet mode, sent to the 1024EX testnet.
10. **Ledger.** Every event (portfolio created with instruments, terms and rule-text hashes,
    orders, fills with the mid at fill, pending settlements, marks, funding accruals, triggers) is
    appended to `SNOWBANK_HOME/positionforge/ledgers/<portfolio_id>.jsonl` with
    `hash = sha256(canonical(seq, ts, type, payload, prev_hash))`. State is never stored; it is
    rebuilt by replay. `ledger mark` re-fetches books, accrues funding, records venue settlement
    results, flags a changed rule-text hash, fires stop/take-profit/time-stop/rebalance triggers and,
    with `--execute-exits`, closes on paper.

## Independent RiskGuard check

After a chat run builds a plan with a perpetual leg, PositionForge asks
**RiskGuard (by clai74, acquired on Crewbase)** for a second opinion. RiskGuard is an outside
Fetch.ai agent (`agent1qd5rqhvj5858xff7w8j39fmafjkupr9mfz4p9gkqkf64mezv98weqc3749r`) that enforces
a 5x leverage ceiling, a kill switch above 10x, a mandatory stop-loss, reward-to-risk and Kelly
sizing.

- PositionForge sends one plain-text Agent Chat Protocol message built only from the plan: side,
  size, venue, estimated entry, leverage setting, notional against capital, stop loss and take
  profit. Event-contract legs are named but not audited.
- RiskGuard's answer is quoted under **Asked the other agents** as
  “Independent check by RiskGuard (by clai74, acquired on Crewbase): …”.
- The check is advisory. It never changes sizes, approves a plan or submits an order. When RiskGuard
  does not answer within the timeout, the reply says so in one line and the plan is delivered
  unchanged.
- RiskGuard's replies are routed to the waiting check, not into a user conversation. They are not
  counted by the per-sender limit. Unsolicited messages from RiskGuard get no reply.

| Variable | Default | Meaning |
| --- | --- | --- |
| `SNOWBANK_RISKGUARD_ADDRESS` | RiskGuard's address in mailbox mode; off in local mode | Empty or `off` disables the check |
| `SNOWBANK_RISKGUARD_TIMEOUT_S` | `25` | Seconds to wait for RiskGuard's answer |

## Venues and live status (verified 2026-12-18)

| Venue | Endpoints used | Data | Execution |
| --- | --- | --- | --- |
| Hyperliquid | public `/info` metadata, depth and hourly candles | recorded ETH and `xyz:NVDA` | paper only |
| Yahoo Finance | daily chart | regular share price and historical risk | reference only |
| Coinbase, Kraken and Deribit | public USD ticker or index | independent crypto references | reference only |
| Riverbit testnet | `POST https://pre-api.riverbit.io/info` (`metaAndAssetCtxs`, `l2Book`) | live: mark, oracle, funding (hourly), L2 book, size decimals, max leverage | paper only: `/exchange` needs EIP-712 wallet signatures |
| 1024EX testnet | `https://api-testnet-stable.1024ex.com/api/v1/perp/markets/{m}`, `/ticker`, `/orderbook`; `/prediction/markets/{id}`, `/orderbook?outcomeIndex=` | live: perps (tick 0.001, step 0.0001, 8 h funding, thin book) and binary event markets | **testnet**: HMAC auth verified with a real key (read + trade, no withdraw); one 0.0003 BTC-USDC IOC order was sent and rejected by the venue with `TRADE_INSUFFICIENT_MARGIN` (6.717407 required, 0 available) because the account holds no test funds; the documented faucet `POST /api/v1/testnet/faucet/claim` answered `503 SYS_UNAVAILABLE` ("chain backend not configured on this deployment") |
| 1024EX mainnet | same paths on `api-mainnet.1024ex.com` | The public NVDA endpoints timed out during the depth check. The replay examples run without this host. | paper only, never an order route |
| Kalshi | `https://api.elections.kalshi.com/trade-api/v2/markets/{ticker}`, `/orderbook`, `/series/{s}` | live: `orderbook_fp` dollar bids (YES asks = 1 − NO bids), `close_time` as the observation instant, rules text, CF Benchmarks BRTI 60 s average | paper only |
| Polymarket | `https://gamma-api.polymarket.com/markets?slug=`, `https://clob.polymarket.com/book?token_id=` | live: market, rules, end date, per-token books, fee schedule (`rate`, `exponent`) | paper only |
| Binance | `https://data-api.binance.vision/api/v3/ticker/bookTicker`, `/klines` (1 h × 168) | live: reference spot and realised volatility/correlation | reference only |

## Inference (Claude on Amazon Bedrock)

Model `us.anthropic.claude-opus-4-6-v1` (region and credentials from `SNOWBANK_*` settings; see
`docs/architecture.md`). Tasks, each with a JSON output schema, validation and one repair attempt:
`positionforge.extract_terms` (settlement terms with verbatim quotes), `positionforge.parse_constraints`
(free-text limits such as "don't risk more than 5% on any idea, flat by 5pm New York"; the stricter
of parsed and explicit limits wins and each parsed limit needs a supporting quote),
`positionforge.parse_request` (chat messages to a draft request; missing essentials stay missing and
validation names them) and `positionforge.narrative` (summary, hedge reasoning, key risks, what would
change the plan; every number must appear in the computed facts or the narrative is withheld).
Inputs never contain data-status labels, cache ages, request ids or wall-clock times, so recorded
outputs replay exactly in fixture mode.

## Examples

All under `packages/positionforge/examples/requests/`; outputs regenerated in fixture mode under
`examples/outputs/` (JSON + Markdown).

| Example | What it shows | Recorded outcome |
| --- | --- | --- |
| `btc_perp_hedged_kalshi` | $10k, 8 % max drawdown: Riverbit BTC long hedged with a Kalshi 5 pm BTC NO, constraints in plain English | `positions`, paper: 0.11144 BTC long + 93 NO; hedge `proxy` accepted (BRTI vs Riverbit oracle), 50 % of h* by CE; E[P&L] $11.11, CVaR95 −$115.79 |
| `mismatched_hedge_rejected` | Same idea held to Saturday noon ET, hedged with Friday's 5 pm contract | `rejected`: hedge `partial_window` (settles 19 h before the primary exits) and settlement indices differ |
| `event_contracts_only` | Kalshi + Polymarket BTC strikes and a 1024EX testnet event, no perps | `positions`, paper: three contracts; Polymarket 44k left out (no edge after costs) |
| `excessive_drawdown_rejected` | Fixed 0.2 BTC long against a 1 % drawdown limit | `rejected`: CVaR and P95 drawdown breach; largest compliant scale reported |
| `low_liquidity_cap` | Strong view on the thin 1024EX testnet BTC-USDC book | `positions`, paper: liquidity cap binds at 0.0243 BTC |
| `testnet_order` | One small BTC-USDC order on the 1024EX testnet | sent once; venue rejection recorded and replayed (`submission: replayed`) |
| `testnet_without_key` | Testnet mode, no credentials, no paper fallback | `rejected`: `REFUSED: testnet execution needs EX1024_TESTNET_API_KEY …`; nothing sent |
| `invalid_probability`, `invalid_conflicting_limits`, `invalid_unknown_venue` | Validation | exit 2 with the offending fields named |

### Recording fixtures

`uv run python scripts/record_fixtures.py positionforge --only <stem>` stamps `as_of`, runs live with
`--record-fixtures` and regenerates outputs. Because several examples share venue resources, a
second pass replays the final source fixtures with `--data-mode fixture --inference-mode auto
--record-fixtures` so every model input seen in fixture mode has a recording; unused recordings are
pruned. Never re-record `testnet_order` (it would send another testnet order), and record
`testnet_without_key` with no credentials visible. Testnet replies and the credential boolean are
stored under `fixtures/sources/1024ex_testnet_orders/`.

## Limitations

* Prices follow correlated log-normal paths with realised volatility and no jumps; index basis is
  i.i.d. normal at each instant; non-price events are independent of prices.
* Paper fills assume the decision-time book is still there: no queue position, latency or impact
  beyond walking the visible levels. Funding is assumed to stay at the current rate.
* Fee rates that venues do not publish are documented defaults labelled `default_assumption`
  (Riverbit 4.5 bps, 1024EX perps 5 bps, 1024EX event markets 0).
* Linear Kelly is the small-edge approximation; Kelly fractions of tightly hedged groups can be
  large, so the other caps usually bind.
* Settlement is recorded by `ledger mark` from venue results; disputes and resolution delays are
  not modelled. GTC testnet orders are not tracked after submission.
* The 1024EX testnet account has no test funds and the faucet is unavailable on that deployment, so
  the testnet path has produced only venue rejections; a fill would be recorded from the documented
  `filledSize` / `avgFillPrice` fields.
* Chat parsing depends on the current date, so `ask`/`chat` need live inference.

## Marketplace description and pricing (documentation only — not published)

> **PositionForge — your thesis, sized and hedged.** Tell it what you believe ("BTC holds 44.5k into
> the US close, I want protection if I'm wrong, max 8% drawdown") and it returns the exact orders:
> perps and event contracts across Riverbit, 1024EX, Kalshi and Polymarket, sized by capped Kelly
> under CVaR, drawdown, concentration and liquidity limits, with every hedge checked for a real
> offset (same index, strike, instant and window) instead of a look-alike. Paper or testnet
> execution, a replayable hash-chained ledger, and a plain-English explanation whose numbers are
> verified against the maths.

Suggested pricing: plan-only run $0.25; paper-executed run with ledger $0.50; testnet execution
$1.00 per run; mark-to-market `ledger mark` $0.05; monthly desk plan $49 (500 runs). Nothing has been
listed or submitted anywhere.
