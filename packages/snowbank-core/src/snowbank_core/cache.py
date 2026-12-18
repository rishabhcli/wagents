"""Content-addressed JSON disk cache (inference outputs, source snapshots)."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from snowbank_core.timeutil import parse_timestamp, utcnow


class DiskCache:
    """Stores one JSON document per key under ``root/<key[:2]>/<key>.json``.

    Writes are atomic (temp file + rename) so concurrent runs never read partial files.
    """

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        safe = "".join(ch for ch in key if ch.isalnum() or ch in "-_.")
        if not safe:
            raise ValueError("cache key must contain alphanumeric characters")
        return self.root / safe[:2] / f"{safe}.json"

    def get(self, key: str, *, max_age_s: float | None = None) -> dict[str, Any] | None:
        path = self._path(key)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict):
            return None
        if max_age_s is not None:
            stored = parse_timestamp(data.get("_stored_at"))
            if stored is None or (utcnow() - stored).total_seconds() > max_age_s:
                return None
        return data

    def put(self, key: str, value: dict[str, Any], *, stored_at: datetime | None = None) -> Path:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        record = {**value, "_stored_at": (stored_at or utcnow()).isoformat()}
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(record, fh, ensure_ascii=False, indent=1, default=str)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return path

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)
