"""Structured JSON-lines logging with mandatory redaction.

Two sinks:
- ``<home>/logs/snowbank.jsonl``: operational events (source fetches, fallbacks, errors).
- ``<home>/logs/inference.jsonl``: one record per model request/response.

Every record passes through :func:`snowbank_core.redaction.redact` before it is written.
Prompt and completion content is controlled by ``SNOWBANK_LOG_CONTENT``:
``metadata`` (hashes and sizes only), ``redacted`` (default: redacted, truncated previews)
or ``full`` (redacted full text).
"""

from __future__ import annotations

import json
import logging
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from snowbank_core.hashing import sha256_hex
from snowbank_core.redaction import redact, redact_text

_LOCK = threading.Lock()
_CONFIGURED: set[str] = set()


class JsonLinesWriter:
    """Append-only, thread-safe JSONL writer."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def write(self, record: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(redact(record), default=str, ensure_ascii=False)
        with _LOCK, self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


class _RedactingJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": redact_text(record.getMessage()),
        }
        extra = getattr(record, "snowbank", None)
        if isinstance(extra, dict):
            payload.update(redact(extra))
        if record.exc_info:
            payload["exc"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str, ensure_ascii=False)


class _RedactingTextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact_text(super().format(record))


def configure_logging(home: Path, level: str = "INFO", *, stderr: bool = True) -> None:
    """Attach redacting handlers to the ``snowbank`` logger tree (idempotent per home)."""
    key = f"{home}:{level}:{stderr}"
    with _LOCK:
        if key in _CONFIGURED:
            return
        _CONFIGURED.add(key)
        root = logging.getLogger("snowbank")
        root.setLevel(level)
        root.propagate = False
        for handler in list(root.handlers):
            root.removeHandler(handler)
        log_dir = home / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_dir / "snowbank.jsonl", encoding="utf-8")
        file_handler.setFormatter(_RedactingJsonFormatter())
        root.addHandler(file_handler)
        # Third-party HTTP clients log every request at INFO; keep them quiet on the console.
        for noisy in ("httpx", "httpx2", "botocore", "urllib3", "uagents"):
            logging.getLogger(noisy).setLevel(logging.WARNING)
        if stderr:
            stream = logging.StreamHandler(sys.stderr)
            stream.setLevel(logging.WARNING)
            stream.setFormatter(_RedactingTextFormatter("%(levelname)s %(name)s: %(message)s"))
            root.addHandler(stream)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"snowbank.{name}" if not name.startswith("snowbank") else name)


def log_event(logger: logging.Logger, level: int, message: str, **fields: Any) -> None:
    logger.log(level, message, extra={"snowbank": fields})


def content_view(text: str, policy: str, preview_chars: int = 600) -> dict[str, Any]:
    """Represent prompt/completion text according to the content-logging policy."""
    view: dict[str, Any] = {"sha256": sha256_hex(text), "chars": len(text)}
    if policy == "full":
        view["text"] = redact_text(text)
    elif policy == "redacted":
        clean = redact_text(text)
        view["preview"] = clean if len(clean) <= preview_chars else clean[:preview_chars] + "…"
    return view
