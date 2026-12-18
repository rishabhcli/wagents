---
name: market-contract-normalizer
description: Turn a Kalshi or Polymarket contract (link, ticker or rule text) into normalized, verified settlement terms (source, observation time, averaging window, strike, outcome condition, ambiguities) with verbatim quotes. Use before comparing, pricing or hedging event contracts, or when two contracts look like the same bet.
---

# Market Contract Normalizer

Two prediction-market contracts can look identical and still settle differently. Kalshi's daily "Bitcoin above
$X" reads CF Benchmarks BRTI averaged over the 60 seconds before 5 PM ET, while Polymarket's "Bitcoin above X on
<date>" reads one Binance BTC/USDT 1-minute candle closing at noon ET. This
skill produces the settlement terms that decide the payout, and every field is backed by a verbatim quote
that a script checks.

## When to use

- A user or agent pastes a Kalshi or Polymarket link or ticker and asks what it actually pays on.
- Before treating two event contracts as hedges or arbitrage legs.
- Before pricing a contract against a reference price (you need the exact source, instant and window).

## Compare two contracts

Run `python3 normalize.py compare examples/*.contract.json` offline to try the bundled BTC pair.
For new markets, pass two filenames, each containing one contract from `fetch`. If an event has
several markets, select the intended strike in each event first.

Read `differences`, `unknown_fields`, the two sets of `terms` and their supporting quotes.
`verification_failed` exits with code 1. Stop and inspect the evidence. For `differences_found`,
report the mismatches and unresolved fields. For `needs_review`, check the full payout conditions,
tie rules, deadlines and data-outage provisions. Matching baseline fields cannot certify a hedge.

## Steps

1. **Fetch the rules** (public endpoints, no keys):
   `python normalize.py fetch <kalshi-url | KXBTCD-26DEC1817-T44999.99 | polymarket-url | polymarket:<slug>> > contract.json`
   An event or series returns one contract per market; pick the market the user means.
2. **Get the deterministic baseline**: `python normalize.py baseline --contract contract.json > baseline.json`.
   It fills what the venue's structured fields and simple rule patterns determine, and lists the rest as
   ambiguities.
3. **Extract with judgement** (you, the agent): read `rules_text` in `contract.json` and write `extraction.json`
   following `schema.json`. Rules for this step:
   - Copy every supporting passage **verbatim** into `quotes` (exact characters; use `...` only to skip text).
   - Use `structured` only to resolve dates and time zones. ET/EST means America/New_York.
   - If the rules do not state a source, time, window or strike, use `null` and add an ambiguity. Never guess.
   - Add early-close, data-outage, revision and tie rules as ambiguities when the rules leave them open.
4. **Verify**: `python normalize.py verify --contract contract.json --extraction extraction.json`. The command exits
   non-zero if any quote is not verbatim, or if the strike or time disagrees with the venue's structured fields.
   Fix the extraction and verify again. Never report an unverified extraction as verified.
5. **Report** the fields, the quotes and the ambiguities. When comparing two contracts, say explicitly whether
   source, observation instant, averaging window and strike all match. If any differs, they are not the same bet.

## Output fields

`comparison` (above | below | between | up_or_down | event | other), `strike`, `strike_upper`,
`outcome_condition`, `settlement_source`, `settlement_time_text`, `settlement_time_iso` (UTC),
`averaging_window_seconds`, `quotes[] {field, text}`, `ambiguities[]`.

## Limitations

- Kalshi and Polymarket only (public read-only APIs). Other venues need rule text pasted into a contract JSON
  with the same shape.
- The baseline is pattern-based. Step 3 is where judgement happens, and step 4 is what makes it trustworthy.
- Quote verification proves a passage exists. It cannot prove the passage means what the extraction claims,
  so keep claims and quotes side by side for a reader.
