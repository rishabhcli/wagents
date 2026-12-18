"""Replayable audit trail.

Each run writes ``<home>/audit/<product>/<YYYY-MM-DD>/<request_id>.json`` (redacted request,
response, metadata, source reports and inference calls) and appends a line to
``<home>/audit/<product>/index.jsonl``. ``snowbank audit show`` reads them back.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from snowbank_core.config import Settings
from snowbank_core.hashing import content_hash
from snowbank_core.logging import JsonLinesWriter
from snowbank_core.redaction import redact
from snowbank_core.timeutil import utcnow


class AuditLog:
    def __init__(self, settings: Settings, product: str) -> None:
        self.root = settings.audit_dir / product
        self.product = product
        self._index = JsonLinesWriter(self.root / "index.jsonl")

    def record(
        self,
        *,
        request_id: str,
        request: Any,
        response: Any,
        status: str,
        extra: dict[str, Any] | None = None,
    ) -> Path:
        now = utcnow()
        body = {
            "product": self.product,
            "request_id": request_id,
            "recorded_at": now.isoformat(),
            "status": status,
            "request": request,
            "response": response,
            "request_sha256": content_hash(request),
            "response_sha256": content_hash(response),
            **(extra or {}),
        }
        path = self.root / now.strftime("%Y-%m-%d") / f"{request_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(redact(body), indent=1, default=str, ensure_ascii=False) + "\n", encoding="utf-8")
        self._index.write(
            {
                "request_id": request_id,
                "recorded_at": now.isoformat(),
                "status": status,
                "path": str(path),
                "request_sha256": body["request_sha256"],
                "response_sha256": body["response_sha256"],
            }
        )
        return path

    def find(self, request_id: str) -> Path | None:
        index = self.root / "index.jsonl"
        if not index.is_file():
            return None
        found: Path | None = None
        for line in index.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("request_id") == request_id:
                found = Path(entry["path"])
        return found

    def load(self, request_id: str) -> dict[str, Any] | None:
        path = self.find(request_id)
        if path is None or not path.is_file():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None

    def recent(self, limit: int = 20) -> list[dict[str, Any]]:
        index = self.root / "index.jsonl"
        if not index.is_file():
            return []
        lines = index.read_text(encoding="utf-8").splitlines()[-limit:]
        out = []
        for line in reversed(lines):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return out
