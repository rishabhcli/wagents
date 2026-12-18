"""Shared fixtures for ThesisLab tests. Settings default to fixture data and fixture inference, so no test
touches the network or Bedrock unless it is marked ``live``."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from snowbank_core.runtime import RunContext
from snowbank_core.testing import make_settings
from thesislab.service import ThesisLabService

sys.path.insert(0, str(Path(__file__).parent))  # makes tl_helpers importable under --import-mode=importlib


@pytest.fixture
def service(tmp_path: Path) -> ThesisLabService:
    return ThesisLabService(make_settings(tmp_path))


@pytest.fixture
def ctx(service: ThesisLabService) -> Iterator[RunContext]:
    context = service.new_context(None)
    yield context
    context.close()
