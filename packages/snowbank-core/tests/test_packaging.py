"""Packaging contract: snowbank-core ships type information for the product packages."""

from __future__ import annotations

from importlib.resources import files

import pytest

pytestmark = pytest.mark.contract


def test_py_typed_marker_present() -> None:
    assert files("snowbank_core").joinpath("py.typed").is_file()
