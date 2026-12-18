"""ThesisLab CLI: the shared Snowbank verbs plus ``score``.

thesislab run --request examples/requests/btc_threshold_kalshi.json
thesislab demo
thesislab score                          # list open forecasts and existing scorecards
thesislab score --forecast-id ID --outcome 1
thesislab score --auto                   # resolve due Binance/FRED/BLS targets from live data
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from snowbank_core.cli import build_cli
from snowbank_core.config import DataMode, load_settings
from snowbank_core.errors import SnowbankError
from snowbank_core.timeutil import utcnow

from thesislab.forecasts import ForecastStore, summarize
from thesislab.service import ThesisLabService

_core_main = build_cli(ThesisLabService, default_http_port=8102, default_agent_port=8002)


def _auto_outcome(service: ThesisLabService, target: dict[str, object]) -> int | None:
    """Resolve a due target from its configured observable. Returns None if unresolvable."""
    from datetime import datetime

    from thesislab import adapters as ad
    from thesislab.model import families as fam
    from thesislab.model.stats import compare

    obs = target.get("observable") or {}
    if not isinstance(obs, dict):
        return None
    comparator, threshold = target.get("comparator"), target.get("effective_threshold") or target.get("threshold")
    when = datetime.fromisoformat(str(target["resolution_time"]).replace("Z", "+00:00"))
    if comparator is None or threshold is None or when > utcnow():
        return None
    ctx = service.new_context()
    try:
        if obs.get("source") in ("yahoo", "hyperliquid"):
            from datetime import timedelta

            from thesislab.adapters import public

            symbol = str(obs["series"]).upper()
            if obs["source"] == "yahoo":
                prices = public.yahoo_closes(ctx, symbol, when)
                pts = [(t, v) for t, v in prices.points if t == when]
            else:
                prices = public.perp_closes(ctx, symbol, when, str(obs.get("frequency", "daily")))
                pts = [(t, v) for t, v in prices.points if when - timedelta(seconds=1) <= t <= when]
        elif obs.get("source") == "binance":
            series = ad.binance_klines(ctx, str(obs["series"]), "1h", 1000)
            pts = [(t, v) for t, v in series.points if t <= when]
        elif obs.get("source") == "fred":
            pts = ad.fred_series(ctx, str(obs["series"])).upto(when)
        elif obs.get("source") == "bls":
            series = ad.bls_series(ctx, str(obs["series"]), when.year - 2, when.year)
            values = [v for _, v in series.points]
            times = [t for t, _ in series.points]
            if obs.get("transform") == "pct_change_mom":
                values, times = fam.pct_changes(values, 1), times[1:]
            ref = obs.get("reference_period")
            pts = [(t, v) for t, v in zip(times, values, strict=True) if ref and t.strftime("%Y-%m") == ref]
        else:
            return None
    finally:
        ctx.close()
    if not pts:
        return None
    return 1 if compare(pts[-1][1], str(comparator), float(str(threshold))) else 0


def score_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="thesislab score", description="score stored forecast records")
    parser.add_argument("--home", type=Path)
    parser.add_argument("--forecast-id")
    parser.add_argument("--outcome", type=int, choices=[0, 1])
    parser.add_argument("--outcomes", type=Path, help='JSON list of {"forecast_id": ..., "outcome": 0|1}')
    parser.add_argument("--auto", action="store_true", help="resolve due observable targets from live data")
    args = parser.parse_args(argv)
    try:
        settings = load_settings(home=args.home)
    except SnowbankError as exc:
        print(f"configuration error: {exc.message}", file=sys.stderr)
        return 1
    store = ForecastStore(settings)
    records = {r.forecast_id: (r, t) for r, t in store.records()}
    scored = {c.forecast_id for c in store.scorecards()}
    to_score: list[tuple[str, int]] = []
    if args.forecast_id is not None:
        if args.outcome is None:
            print("--outcome is required with --forecast-id", file=sys.stderr)
            return 2
        to_score.append((args.forecast_id, args.outcome))
    if args.outcomes is not None:
        for row in json.loads(args.outcomes.read_text(encoding="utf-8")):
            to_score.append((str(row["forecast_id"]), int(row["outcome"])))
    if args.auto:
        service = ThesisLabService(settings.with_overrides(data_mode=DataMode.LIVE), audit=False)
        for fid, (_rec, target) in records.items():
            if fid in scored:
                continue
            outcome = _auto_outcome(service, target)
            if outcome is not None:
                to_score.append((fid, outcome))
    for fid, outcome in to_score:
        if fid not in records:
            print(f"unknown forecast id {fid}", file=sys.stderr)
            return 2
        card = store.score(records[fid][0], outcome)
        print(
            f"scored {fid}: outcome={outcome} brier={card.brier:.4f} log_loss={card.log_loss:.4f}"
            + (f" market_brier={card.market_brier:.4f}" if card.market_brier is not None else "")
        )
    cards = store.scorecards()
    open_ids = [fid for fid in records if fid not in {c.forecast_id for c in cards}]
    print(json.dumps({"records": len(records), "open": open_ids, "summary": summarize(cards)}, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "score":
        return score_main(args[1:])
    return _core_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
