"""Offline cross-product examples. Fault injections live only in the test's private overlay."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from snowbank_core.config import Settings
from snowbank_core.hashing import content_hash
from snowbank_core.testing import make_settings

DEPTH = Path(__file__).resolve().parent / "examples" / "depth"


@pytest.fixture
def depth_settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path, inference_mode="off", fixture_overlays=(tmp_path / "sources", DEPTH / "sources"))


@pytest.fixture
def example() -> Callable[[str], dict[str, Any]]:
    def load(name: str) -> dict[str, Any]:
        return json.loads((DEPTH / f"{name}.request.json").read_text())

    return load


@pytest.fixture
def override_source(tmp_path: Path) -> Callable[..., None]:
    def change(name: str, mutate: Callable[[Any], None]) -> None:
        record = json.loads((DEPTH / "sources" / f"{name}.json").read_text())
        mutate(record["data"])
        record.update(
            capture_method="synthetic", synthetic_reason="Fault injection", content_sha256=content_hash(record["data"])
        )
        path = tmp_path / "sources" / f"{name}.json"
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(json.dumps(record))

    return change
