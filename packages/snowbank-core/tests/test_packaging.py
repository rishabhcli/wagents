"""Packaging contract: snowbank-core ships type information for the product packages."""

from __future__ import annotations

from importlib.resources import files

import pytest

pytestmark = pytest.mark.contract


def test_py_typed_marker_present() -> None:
    assert files("snowbank_core").joinpath("py.typed").is_file()


def test_fixture_writes_are_atomic(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from snowbank_core.sources import atomic_write_text

    target = tmp_path / "src" / "a.json"
    atomic_write_text(target, '{"ok": true}\n')
    atomic_write_text(target, '{"ok": false}\n')
    assert target.read_text() == '{"ok": false}\n'
    assert [p.name for p in target.parent.iterdir()] == ["a.json"]
