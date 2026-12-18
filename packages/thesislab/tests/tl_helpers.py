"""Constants and loaders shared by ThesisLab tests (importable because conftest puts this folder on sys.path)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PKG = Path(__file__).resolve().parents[1]
REQUESTS = PKG / "examples" / "requests"
OUTPUTS = PKG / "examples" / "outputs"
SOURCES = PKG / "fixtures" / "sources"
VALID_EXAMPLES = sorted(p.stem for p in REQUESTS.glob("*.json") if not p.stem.startswith("invalid"))
INVALID_EXAMPLES = sorted(p.stem for p in REQUESTS.glob("invalid_*.json"))


def load_request(stem: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((REQUESTS / f"{stem}.json").read_text(encoding="utf-8"))
    return data


def load_output(stem: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((OUTPUTS / f"{stem}.json").read_text(encoding="utf-8"))
    return data


def load_source_fixture(relative: str) -> Any:
    """The recorded payload (``data``) of a source fixture, e.g. ``kalshi/market_KXCPI-26DEC-T-0.1.json``."""
    return json.loads((SOURCES / relative).read_text(encoding="utf-8"))["data"]
