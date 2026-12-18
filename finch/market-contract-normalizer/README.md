# Market Contract Normalizer: Finch listing copy

> Package: this folder (`SKILL.md`, `normalize.py`, `schema.json`, `examples/`). Publish this folder only, not
> the repository root. Publishing is an on-chain action signed with the team's Finch wallet. It is a manual step.

**Name:** Market Contract Normalizer
**Slug:** market-contract-normalizer
**Category:** Finance
**Content mode:** Public
**Price:** Free (so other teams can install it and show an independent install)
**License:** to be chosen by the team at listing (MIT suggested)
**Supported agent clients:** Claude Code and any agent that can read `SKILL.md` and run Python 3.10+ (Codex, Cursor
agents, custom agents)
**Tags:** prediction-markets, kalshi, polymarket, settlement, event-contracts, trading, verification

## Public summary

Turns a Kalshi or Polymarket link into the exact settlement terms that decide the payout: source, observation
instant, averaging window, strike and outcome condition. Every field is backed by a verbatim quote that a script
verifies.

## Detailed description

Event contracts that look identical often settle on different data. Today's Kalshi "Bitcoin above $45,000"
contract resolves on the 60-second average of CF Benchmarks' BRTI before 5 PM ET. Polymarket's "Bitcoin above
… on December 18" resolves on Binance BTC/USDT at 12:00 PM ET. A hedge between them is a basis bet, not a hedge.
This skill gives an agent a three-step routine:

1. `fetch` pulls the contract's rule text and structured fields from the venue's public API (no keys).
2. `baseline` gives a deterministic first pass with verbatim quotes and an explicit list of what it cannot
   determine.
3. `verify` checks that every quote in the agent's extraction occurs verbatim in the rules, and that the strike
   and time agree with the venue's own fields. It exits non-zero otherwise.

It comes from the settlement-rule engine inside Snowbank's MarketGrid agent (AgentVerse Winterhack, Finance track).

## Prerequisites

Python 3.10+ (standard library only) and internet access to `api.elections.kalshi.com` and
`gamma-api.polymarket.com`.

## Steps

See `SKILL.md`: fetch → baseline → extract with verbatim quotes → verify → report. Example:

```bash
python normalize.py fetch KXBTCD-26DEC1817-T44999.99 > contract.json
python normalize.py baseline --contract contract.json
python normalize.py verify --contract contract.json --extraction extraction.json
```

## Limitations

Kalshi and Polymarket only. The baseline is pattern-based. Quote verification proves that a passage exists, not
that it means what the extraction claims. Venue APIs can change field names.

## Offline buyer test

Run `python3 normalize.py compare examples/*.contract.json` from the skill directory.
Both sets of quotes should pass verification. The result should flag three differences in the BTC contracts
(source, time and strike) and leave the averaging window unresolved. The command accepts one contract per file.
An exit code of 1 means verification failed. Always inspect the verdict and unknown fields before drawing conclusions.
