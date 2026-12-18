"""Per-sender conversation state for the chat layer.

State lives behind a tiny :class:`SessionStore` protocol (``get``/``set`` of JSON-able values), so
the same code runs on the uAgents ``KeyValueStore`` (:class:`KVSessionStore`) and in tests
(:class:`MemorySessionStore`). Full responses can be tens of kilobytes, so they are written to
``<chat_dir>/<product>/<sha256(sender)[:16]>/last_response.json`` and only the *path* is kept in the
store. Conversational state expires after 24 hours; unexpired watches and alerts survive the reset.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from snowbank_core.chat.types import NextStep, WatchCondition
from snowbank_core.config import Settings
from snowbank_core.hashing import sha256_hex
from snowbank_core.sources import atomic_write_text
from snowbank_core.timeutil import Clock, SystemClock, ensure_utc

SESSION_TTL = timedelta(hours=24)
MAX_TURNS = 6
MAX_ALERTS = 20
_TURN_CHARS = 400


class SessionStore(Protocol):
    """Minimal key-value storage: JSON-able values in, the same values out (None when absent)."""

    def get(self, key: str) -> Any | None: ...

    def set(self, key: str, value: Any) -> None: ...


class MemorySessionStore:
    """In-memory store for tests. Values round-trip through JSON, exactly like the persistent store."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def get(self, key: str) -> Any | None:
        raw = self._data.get(key)
        return None if raw is None else json.loads(raw)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = json.dumps(value)

    def keys(self) -> list[str]:
        return list(self._data)


class KVSessionStore:
    """Adapter for a uAgents ``KeyValueStore`` (``ctx.storage`` / ``agent.storage`` or one built with a cwd)."""

    def __init__(self, storage: Any) -> None:
        self._storage = storage

    def get(self, key: str) -> Any | None:
        return self._storage.get(key)

    def set(self, key: str, value: Any) -> None:
        self._storage.set(key, value)


# --------------------------------------------------------------------------------------------
# state models
# --------------------------------------------------------------------------------------------
class _State(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Turn(_State):
    role: Literal["user", "agent"]
    text: str
    at: datetime


class CardRef(_State):
    """The latest interactive card shown to this sender (what a card response refers to)."""

    card_id: str
    kind: Literal["form", "review", "detail", "carousel"]
    created_at: datetime
    step: int | None = None  # review: index into ``SessionState.next_steps`` of the execute step
    fields: list[str] = Field(default_factory=list)  # form: names of the fields asked for
    draft: dict[str, Any] | None = None  # form: the incomplete request draft
    missing: list[str] = Field(default_factory=list)  # form: missing_information phrases still open
    prompts: list[str] = Field(default_factory=list)  # carousel: starter prompts offered


class WatchRecord(_State):
    id: str
    label: str
    created_at: datetime
    expires_at: datetime
    period_seconds: int
    next_check_at: datetime
    recheck_request: dict[str, Any]
    conditions: list[WatchCondition]
    last_values: dict[str, float | None] = Field(default_factory=dict)
    last_true: dict[str, bool] = Field(default_factory=dict)
    fired: list[str] = Field(default_factory=list)
    checks: int = 0
    last_error: str | None = None

    def done(self, now: datetime) -> bool:
        return self.expires_at <= now or all(c.id in self.fired for c in self.conditions)


class AlertRecord(_State):
    id: str
    watch_id: str
    condition_id: str
    at: datetime
    text: str


class SessionState(_State):
    version: int = 1
    updated_at: datetime | None = None
    last_request: dict[str, Any] | None = None
    last_response_path: str | None = None
    last_summary: dict[str, Any] | None = None
    next_steps: list[NextStep] = Field(default_factory=list)
    steps_card_id: str | None = None  # card whose buttons map onto ``next_steps``
    card: CardRef | None = None
    turns: list[Turn] = Field(default_factory=list)
    watches: list[WatchRecord] = Field(default_factory=list)
    alerts: list[AlertRecord] = Field(default_factory=list)

    def add_turn(self, role: Literal["user", "agent"], text: str, at: datetime) -> None:
        clipped = text.strip()
        if len(clipped) > _TURN_CHARS:
            clipped = clipped[: _TURN_CHARS - 1] + "…"
        self.turns = [*self.turns, Turn(role=role, text=clipped, at=at)][-MAX_TURNS:]

    def active_watches(self, now: datetime) -> list[WatchRecord]:
        return [w for w in self.watches if not w.done(now)]


def sender_hash(sender: str) -> str:
    return sha256_hex(sender)[:16]


class SessionManager:
    """Loads, updates and expires per-sender :class:`SessionState` for one product."""

    def __init__(
        self,
        store: SessionStore,
        settings: Settings,
        product: str,
        *,
        clock: Clock | None = None,
        ttl: timedelta = SESSION_TTL,
    ) -> None:
        self.store = store
        self.settings = settings
        self.product = product
        self.clock = clock or SystemClock()
        self.ttl = ttl

    # -- keys and paths -------------------------------------------------------------------------
    def key(self, sender: str) -> str:
        return f"snowbank.chat.{self.product}.{sender_hash(sender)}"

    @property
    def _index_key(self) -> str:
        return f"snowbank.chat.{self.product}.watch_index"

    def sender_dir(self, sender: str) -> Path:
        return self.settings.chat_dir / self.product / sender_hash(sender)

    # -- state ------------------------------------------------------------------------------------
    def now(self) -> datetime:
        return ensure_utc(self.clock.now())

    def load(self, sender: str) -> SessionState:
        raw = self.store.get(self.key(sender))
        try:
            state = SessionState.model_validate(raw) if isinstance(raw, dict) else SessionState()
        except ValueError:
            state = SessionState()
        now = self.now()
        if state.updated_at is not None and now - ensure_utc(state.updated_at) > self.ttl:
            # Conversation expired: keep only watches still running and alerts from the last day.
            state = SessionState(
                watches=[w for w in state.watches if not w.done(now)],
                alerts=[a for a in state.alerts if now - ensure_utc(a.at) <= self.ttl],
            )
        return state

    def save(self, sender: str, state: SessionState) -> None:
        state.updated_at = self.now()
        state.alerts = state.alerts[-MAX_ALERTS:]
        self.store.set(self.key(sender), state.model_dump(mode="json"))

    def update(self, sender: str, mutate: Callable[[SessionState], None]) -> SessionState:
        """Load, mutate and save in one synchronous step (atomic with respect to the event loop)."""
        state = self.load(sender)
        mutate(state)
        self.save(sender, state)
        return state

    # -- responses ----------------------------------------------------------------------------------
    def write_response(self, sender: str, dumped: dict[str, Any], name: str = "last_response.json") -> str:
        path = self.sender_dir(sender) / name
        atomic_write_text(path, json.dumps(dumped, ensure_ascii=False))
        return str(path)

    @staticmethod
    def read_response(path: str | None) -> dict[str, Any] | None:
        if not path:
            return None
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None

    # -- watch index (senders with running watches) ----------------------------------------------
    def watch_senders(self) -> list[str]:
        raw = self.store.get(self._index_key)
        return [s for s in raw if isinstance(s, str)] if isinstance(raw, list) else []

    def set_watching(self, sender: str, active: bool) -> None:
        senders = self.watch_senders()
        if active and sender not in senders:
            senders.append(sender)
        elif not active and sender in senders:
            senders.remove(sender)
        else:
            return
        self.store.set(self._index_key, senders)
