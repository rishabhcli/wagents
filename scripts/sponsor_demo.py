"""Replay Snowbank's sponsor examples, using the same saved Riverbit book for both agents.

Run with `uv run python scripts/sponsor_demo.py`. No network, paid calls, orders or persistent ledgers.
"""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from marketgrid.service import MarketGridService
from positionforge.service import PositionForgeService
from snowbank_core.chat.types import ConsultResult
from snowbank_core.config import DataMode, InferenceMode, Settings
from snowbank_core.sources import FixtureRecord, resource_slug
from thesislab.service import ThesisLabService

ROOT = Path(__file__).resolve().parents[1] / "packages"


def riverbit_replay(directory: Path) -> None:
    """The agents have different cache identifiers for the same public /info responses."""
    target = directory / "riverbit_testnet"
    target.mkdir(parents=True)
    for resource in ("metaAndAssetCtxs", "l2Book:NVDA"):
        original = ROOT / "marketgrid/fixtures/sources/riverbit" / (resource_slug(f"testnet:{resource}") + ".json")
        record = FixtureRecord.model_validate_json(original.read_text())
        alias = record.model_copy(update={"source": target.name, "resource": f"info:{resource}"})
        (target / (resource_slug(alias.resource) + ".json")).write_text(alias.model_dump_json())


def main() -> None:
    with TemporaryDirectory() as temp:
        overlay = Path(temp) / "sources"
        riverbit_replay(overlay)
        settings = Settings(
            home=Path(temp),
            data_mode=DataMode.FIXTURE,
            inference_mode=InferenceMode.FIXTURE,
            fixture_overlays=(overlay,),
        )
        grid, forge, lab = MarketGridService(settings), PositionForgeService(settings), ThesisLabService(settings)
        print("RECORDED DATA · paper plan only · illustrative inputs")
        request = forge.parse_request(
            {
                "portfolio_name": "NVDA range stress",
                "as_of": "2026-12-18T10:34:19Z",
                "horizon": {"horizon_end": "2026-12-18T21:00:00Z"},
                "instruments": [
                    {"id": "nvda", "venue": "riverbit_testnet", "symbol": "NVDA", "allowed_sides": ["long"]}
                ],
                "price_views": [
                    {
                        "underlying": "NVDA",
                        "expected_return": 0.025,
                        "volatility_annualized": 0.7,
                        "source": "Illustrative scenario",
                        "as_of": "2026-12-18T10:34:19Z",
                    }
                ],
                "capital": 10000,
                "limits": {"max_drawdown_pct": 0.01, "max_position_pct": 0.5},
                "execution": {"mode": "paper", "submit": False},
            }
        )
        (check,) = forge.plan_consultations(request)
        snapshot = grid.run(check.payload, chat=True)
        print("\n1. MarketGrid compares the Glasser share range with perpetual marks")
        for row in grid.chat_summary(snapshot).rows:
            if "Glasser" in row.label:
                print(f"   {row.label}   {row.value}")
        updated, notes = forge.apply_consultations(
            request,
            [
                ConsultResult(
                    id=check.id,
                    target=check.target,
                    status=snapshot.status.value,
                    ok=True,
                    payload=snapshot.model_dump(mode="json"),
                )
            ],
        )
        print("\n2. PositionForge checks the single-leg loss budget before approval")
        print(*notes, sep="\n")
        plan = forge.run(updated, chat=True)
        review = forge.chat_summary(plan)
        print(review.headline)
        for row in review.rows:
            if "proposed size" in row.label:
                print(f"   {row.label}   {row.value}")
        print("\n3. ThesisLab measures the contribution of Glasser news in a separate natural-gas forecast")
        dossier = lab.run(json.loads((ROOT / "thesislab/examples/requests/energy_natgas_weather.json").read_text()))
        summary = lab.chat_summary(dossier)
        print(summary.headline)
        for row in summary.rows:
            if "Glasser" in row.label:
                print(f"   {row.label}   {row.value}")


if __name__ == "__main__":
    main()
