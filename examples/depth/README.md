# Crypto and US stock examples

Run these commands from the repository root after `uv sync --all-packages --group dev`. They replay public responses offline with inference disabled. The run status can be `partial` because no model wrote a narrative. Prices, forecasts, and simulated fills still come from the recorded inputs and the Python models.

```bash
work=$(mktemp -d)
for product in marketgrid thesislab positionforge
do
  for request in examples/depth/"$product"-*.request.json
  do
    uv run "$product" --home "$work" --data-mode fixture --inference-mode off \
      --fixture-overlay examples/depth/sources run --request "$request" --format markdown
  done
done
```

The temporary home keeps the forecasts and paper ledgers separate from your regular runs. To run one example, use the same flags with one of the request paths below.

| Example | What to check |
| --- | --- |
| [MarketGrid ETH](marketgrid-ETH.request.json) | Coinbase and Kraken USD books, Hyperliquid mark and funding, and the Deribit index. Predicted funding stays out of observed funding consensus. |
| [MarketGrid NVDA](marketgrid-NVDA.request.json) | The share quote, the last completed close, and the perpetual mark are separate observations. Look for the S&P 500 beta, session returns and SEC filings. |
| [ThesisLab ETH](thesislab-ETH.request.json) | The target is a Hyperliquid hourly close on December 24. The nearest listed Deribit option expires on December 25 at 08:00 UTC. Its implied probability is a cross-check at that expiry. |
| [ThesisLab NVDA](thesislab-NVDA.request.json) | The last completed close is December 17. Five session closes remain through the December 24 early close. SEC facts and filing links appear in the context table. |
| [PositionForge ETH](positionforge-ETH.request.json) | The simulated order uses Hyperliquid depth. Coinbase supplies the reference price. Risk uses 168 completed hourly closes. |
| [PositionForge NVDA](positionforge-NVDA.request.json) | The instrument is the Hyperliquid `xyz:NVDA` perpetual. The Yahoo share quote is a reference. Risk uses 61 completed regular session closes. |
| [PositionForge mixed](positionforge-mixed.request.json) | The two simulated perpetuals share a correlation estimate from 121 overlapping dates. The US and UTC daily closes occur at different times. |

All three PositionForge requests supply an illustrative 2.5% expected return and a $10,000 paper portfolio. These views are examples, independent of ThesisLab's forecasts. No order leaves the simulator.

## Data and timing

The recordings are public API responses collected on December 18, 2026. The requests pin the analysis clock to 18:17:30 UTC. The mixed replay adds a later Yahoo ETH history capture, using only completed UTC days before the analysis clock. Each file identifies the endpoint, collection time and SHA-256 of its data. Large responses are filtered to the relevant instruments, concepts or dates. The fixture notes and projection metadata describe the subsets.

- MarketGrid compares eligible fresh quotes. A closed US session excludes the share price from consensus. A stale or missing cash quote can leave only a perpetual as a current price source.
- ThesisLab uses the regular close for Yahoo equity forecasts and the exact completed candle for Hyperliquid. Its backtest and sensitivity analysis use the same horizon as the forecast. Option prices, independent spot checks and SEC observations are context. Requested settled funding enters the existing funding adjustment.
- PositionForge uses a fresh share quote during the regular session. When that quote cannot serve as an anchor, it labels the perpetual oracle or mark as a fallback. Missing history prevents sizing these perpetuals unless the request supplies annualized volatility.
- The US session calendar covers 2026 and 2027, including holidays and early closes. Other years have no assumed session. The equity series uses the Yahoo quote close field, excluding the current unfinished session. These snapshots do not reconstruct historical data vintages.

For a current run use `--data-mode live`, omit the fixture overlay, remove the pinned `as_of`, and set new future deadlines, resolution times and horizons. Update the price views and their timestamps before running PositionForge. Public sources can be delayed, rate-limited or unavailable.

See [MarketGrid](../../docs/marketgrid.md), [ThesisLab](../../docs/thesislab.md) and [PositionForge](../../docs/positionforge.md) for the request fields and model conventions.
