"""Forecast records that can be scored later.

Every dossier with a probability appends its :class:`ForecastRecord` to
``<home>/thesislab/forecasts.jsonl``. ``thesislab score`` resolves records (explicit outcomes, or
automatically from the observable for Binance/FRED/BLS targets whose resolution time has passed)
and writes Brier and log-loss scorecards to ``<home>/thesislab/scores.jsonl``.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from snowbank_core.config import Settings
from snowbank_core.timeutil import utcnow

from thesislab.model.stats import brier, log_loss
from thesislab.schemas import ForecastRecord, Scorecard


class ForecastStore:
    def __init__(self, settings: Settings) -> None:
        self.root = settings.home / "thesislab"
        self.records_path = self.root / "forecasts.jsonl"
        self.scores_path = self.root / "scores.jsonl"

    def append(self, record: ForecastRecord, target: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        line = {"record": record.model_dump(mode="json"), "target": target}
        with self.records_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(line) + "\n")

    def records(self) -> list[tuple[ForecastRecord, dict[str, Any]]]:
        if not self.records_path.is_file():
            return []
        out: dict[str, tuple[ForecastRecord, dict[str, Any]]] = {}
        for line in self.records_path.read_text(encoding="utf-8").splitlines():
            try:
                data = json.loads(line)
                rec = ForecastRecord.model_validate(data["record"])
            except (json.JSONDecodeError, KeyError, ValueError):
                continue
            out[rec.forecast_id] = (rec, data.get("target") or {})
        return list(out.values())

    def scorecards(self) -> list[Scorecard]:
        if not self.scores_path.is_file():
            return []
        cards: dict[str, Scorecard] = {}
        for line in self.scores_path.read_text(encoding="utf-8").splitlines():
            try:
                card = Scorecard.model_validate_json(line)
            except ValueError:
                continue
            cards[card.forecast_id] = card
        return list(cards.values())

    def score(self, record: ForecastRecord, outcome: int, *, resolved_at: datetime | None = None) -> Scorecard:
        if outcome not in (0, 1):
            raise ValueError("outcome must be 0 or 1")
        card = Scorecard(
            forecast_id=record.forecast_id,
            outcome=outcome,
            brier=round(brier(record.scoring_probability, outcome), 6),
            log_loss=round(log_loss(record.scoring_probability, outcome), 6),
            market_brier=round(brier(record.market_probability_at_issue, outcome), 6)
            if record.market_probability_at_issue is not None
            else None,
            resolved_at=resolved_at or utcnow(),
        )
        self.root.mkdir(parents=True, exist_ok=True)
        with self.scores_path.open("a", encoding="utf-8") as fh:
            fh.write(card.model_dump_json() + "\n")
        return card


def summarize(cards: list[Scorecard]) -> dict[str, float | int | None]:
    if not cards:
        return {"n": 0, "mean_brier": None, "mean_log_loss": None, "mean_market_brier": None}
    market = [c.market_brier for c in cards if c.market_brier is not None]
    return {
        "n": len(cards),
        "mean_brier": round(sum(c.brier for c in cards) / len(cards), 6),
        "mean_log_loss": round(sum(c.log_loss for c in cards) / len(cards), 6),
        "mean_market_brier": round(sum(market) / len(market), 6) if market else None,
    }


def default_path(settings: Settings) -> Path:
    return settings.home / "thesislab" / "forecasts.jsonl"
