"""Bedrock lanes: the same Claude model reached through several region/inference-profile routes.

Bedrock on this account allows only a few Claude Opus requests per minute per region and profile
(5/min at the time of writing). Each ``(region, invoke id)`` pair is a *lane* with its own quota, so
spreading calls over lanes multiplies throughput. Every lane serves the same model, so rotating
lanes never changes the answer and does not break the "never switch models to dodge throttling"
rule.

:class:`LaneLimiter` coordinates every process on the machine (the three agents, CLIs, tests)
through one SQLite file in WAL mode. Each lane has a token bucket of ``rpm`` tokens; a token comes
back 60 s after it was spent, so no lane ever sees more than ``rpm`` requests in any 60 s window.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from snowbank_core.config import BedrockLane, Settings
from snowbank_core.logging import get_logger, log_event

_LOG = get_logger("inference.lanes")

THROTTLE_COOLDOWN_S = 60.0  # a 429/ThrottlingException rests the lane this long
BROKEN_LANE_COOLDOWN_S = 300.0  # credentials/access/model errors that every method hit on a lane
WINDOW_S = 60.0

# Geography prefixes of Bedrock system-defined inference profiles.
_GEO_PREFIXES = frozenset({"global", "us", "us-gov", "eu", "apac", "jp", "au", "ca", "sa", "in"})


def base_model_of(invoke_id: str) -> str:
    """``us.anthropic.claude-opus-4-6-v1`` -> ``anthropic.claude-opus-4-6-v1`` (regional ids unchanged)."""
    head, sep, rest = invoke_id.partition(".")
    if sep and head in _GEO_PREFIXES and "." in rest:
        return rest
    return invoke_id


def lanes_for_model(settings: Settings, model_id: str | None) -> tuple[BedrockLane, ...]:
    """Configured lanes that serve ``model_id``'s base model (empty: use the single default lane).

    Lanes are recorded for one model. A different model (an explicit override or an access-error
    fallback) gets no lanes and runs on the single (aws_region, model_id) route.
    """
    if not settings.bedrock_lanes or not model_id:
        return ()
    base = base_model_of(model_id)
    matching = tuple(lane for lane in settings.bedrock_lanes if base_model_of(lane.model_id) == base)
    if not matching:
        log_event(
            _LOG,
            30,
            "bedrock lanes ignored: they serve a different model",
            model=model_id,
            lane_models=sorted({lane.model_id for lane in settings.bedrock_lanes}),
        )
    return matching


def limiter_path(settings: Settings) -> Path:
    return settings.locks_dir / "bedrock_lanes.sqlite"


class LaneWaitTimeout(Exception):
    """Every lane stayed at capacity for longer than the allowed wait."""


@dataclass(frozen=True)
class LaneStatus:
    lane: str
    used: int
    remaining: int
    cooldown_s: float
    cooldown_reason: str | None


_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS lane_events (lane TEXT NOT NULL, ts REAL NOT NULL)",
    "CREATE INDEX IF NOT EXISTS lane_events_lane_ts ON lane_events (lane, ts)",
    "CREATE TABLE IF NOT EXISTS lane_state (lane TEXT PRIMARY KEY, cooldown_until REAL NOT NULL DEFAULT 0, "
    "cooldown_reason TEXT, last_used REAL NOT NULL DEFAULT 0)",
)


class LaneLimiter:
    """Cross-process per-lane rate limiter backed by SQLite (WAL, short IMMEDIATE transactions).

    ``acquire`` picks the lane with the most remaining capacity (least recently used on ties, so
    equal lanes rotate round-robin across processes), records the spend and returns the lane key.
    Lanes resting after a throttle are skipped; when *every* candidate is resting it returns
    ``None`` so the caller can back off. When every lane is merely full it waits (blocking; the
    providers run in worker threads) until a token returns, up to ``timeout``.
    """

    def __init__(
        self,
        path: Path,
        *,
        rpm: int = 5,
        window_s: float = WINDOW_S,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if rpm < 1:
            raise ValueError("rpm must be at least 1")
        self.path = path
        self.rpm = rpm
        self.window_s = window_s
        self._clock = clock
        self._sleep = sleep
        path.parent.mkdir(parents=True, exist_ok=True)
        self._initialise()

    def _initialise(self) -> None:
        """Switch the file to WAL and create the tables; safe when several processes start at once.

        Changing the journal mode does not wait on SQLite's busy handler, so a process that loses the
        race retries briefly (real time: this runs once per process, before any token is spent).
        """
        delay, deadline = 0.01, time.monotonic() + 30.0
        while True:
            db = self._connect()
            try:
                if str(db.execute("PRAGMA journal_mode").fetchone()[0]).lower() != "wal":
                    db.execute("PRAGMA journal_mode=WAL")
                for statement in _SCHEMA:
                    db.execute(statement)
                return
            except sqlite3.OperationalError as exc:
                if "locked" not in str(exc) and "busy" not in str(exc):
                    raise
                if time.monotonic() > deadline:
                    raise
            finally:
                db.close()
            time.sleep(delay)
            delay = min(delay * 2, 0.5)

    @classmethod
    def for_settings(cls, settings: Settings) -> LaneLimiter:
        return cls(limiter_path(settings), rpm=settings.bedrock_lane_rpm)

    # -- sqlite plumbing -----------------------------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(str(self.path), timeout=30.0, isolation_level=None)
        db.execute("PRAGMA synchronous=NORMAL")
        return db

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")
        finally:
            db.close()

    def _read(
        self, db: sqlite3.Connection, lanes: Sequence[str], now: float
    ) -> tuple[dict[str, tuple[int, float]], dict[str, tuple[float, str | None, float]]]:
        db.execute("DELETE FROM lane_events WHERE ts <= ?", (now - self.window_s,))
        marks = ",".join("?" for _ in lanes)
        usage = {
            lane: (int(count), float(oldest))
            for lane, count, oldest in db.execute(
                f"SELECT lane, COUNT(*), MIN(ts) FROM lane_events WHERE lane IN ({marks}) GROUP BY lane",  # noqa: S608
                tuple(lanes),
            )
        }
        state = {
            lane: (float(until), reason, float(last))
            for lane, until, reason, last in db.execute(
                f"SELECT lane, cooldown_until, cooldown_reason, last_used FROM lane_state WHERE lane IN ({marks})",  # noqa: S608
                tuple(lanes),
            )
        }
        return usage, state

    # -- public API ------------------------------------------------------------------------------
    def acquire(self, lanes: Sequence[str], *, include_cooling: bool = False, timeout: float = 0.0) -> str | None:
        """Spend one token on the best lane and return its key.

        Returns ``None`` (without spending) when every lane is resting after a throttle and
        ``include_cooling`` is false. With ``include_cooling`` (the attempt after a backoff) the
        resting lane whose rest ends first is used. Raises :class:`LaneWaitTimeout` when no lane
        frees up within ``timeout`` seconds.
        """
        order = list(dict.fromkeys(lanes))
        if not order:
            raise ValueError("acquire() needs at least one lane")
        deadline = self._clock() + max(0.0, timeout)
        while True:
            now = self._clock()
            with self._transaction() as db:
                usage, state = self._read(db, order, now)
                pick, wait = self._choose(order, usage, state, now, include_cooling=include_cooling)
                if pick is not None:
                    db.execute("INSERT INTO lane_events (lane, ts) VALUES (?, ?)", (pick, now))
                    db.execute(
                        "INSERT INTO lane_state (lane, last_used) VALUES (?, ?) "
                        "ON CONFLICT(lane) DO UPDATE SET last_used = excluded.last_used",
                        (pick, now),
                    )
                    return pick
            if wait is None:
                return None  # every lane is resting after a throttle: the caller backs off
            if now + wait > deadline:
                raise LaneWaitTimeout(
                    f"all {len(order)} Bedrock lane(s) are at {self.rpm} requests/{self.window_s:.0f}s; "
                    f"next free in {wait:.1f}s, allowed wait {max(0.0, timeout):.0f}s"
                )
            self._sleep(wait)

    def _choose(
        self,
        order: list[str],
        usage: dict[str, tuple[int, float]],
        state: dict[str, tuple[float, str | None, float]],
        now: float,
        *,
        include_cooling: bool,
    ) -> tuple[str | None, float | None]:
        """Return (lane to spend on, None) or (None, seconds to wait); (None, None) = all resting."""
        remaining = {lane: self.rpm - usage.get(lane, (0, now))[0] for lane in order}
        rest_until = {lane: state.get(lane, (0.0, None, 0.0))[0] for lane in order}
        last_used = {lane: state.get(lane, (0.0, None, 0.0))[2] for lane in order}
        rank = {lane: i for i, lane in enumerate(order)}
        ready = [lane for lane in order if rest_until[lane] <= now]
        if ready:
            open_lanes = [lane for lane in ready if remaining[lane] > 0]
            if open_lanes:
                # Most capacity first; least recently used on ties (round-robin across processes).
                return min(open_lanes, key=lambda ln: (-remaining[ln], last_used[ln], rank[ln])), None
        elif not include_cooling:
            return None, None
        else:
            open_lanes = [lane for lane in order if remaining[lane] > 0]
            if open_lanes:
                # After a backoff: the lane whose rest ends first.
                return min(open_lanes, key=lambda ln: (rest_until[ln], last_used[ln], rank[ln])), None
        # Every eligible lane is full: wait for the first token to come back (or a rest to end).
        pool = ready or order
        waits = [usage[lane][1] + self.window_s - now for lane in pool if lane in usage]
        if ready:
            waits += [rest_until[lane] - now for lane in order if rest_until[lane] > now and remaining[lane] > 0]
        return None, max(0.01, min(waits) if waits else 0.01)

    def cooldown(self, lane: str, seconds: float, reason: str) -> None:
        """Rest a lane (e.g. after a 429). Never shortens an existing rest."""
        until = self._clock() + seconds
        with self._transaction() as db:
            db.execute(
                "INSERT INTO lane_state (lane, cooldown_until, cooldown_reason) VALUES (?, ?, ?) "
                "ON CONFLICT(lane) DO UPDATE SET "
                "cooldown_reason = CASE WHEN excluded.cooldown_until > cooldown_until "
                "THEN excluded.cooldown_reason ELSE cooldown_reason END, "
                "cooldown_until = MAX(cooldown_until, excluded.cooldown_until)",
                (lane, until, reason),
            )

    def clear_cooldown(self, lane: str) -> None:
        with self._transaction() as db:
            db.execute("UPDATE lane_state SET cooldown_until = 0, cooldown_reason = NULL WHERE lane = ?", (lane,))

    def status(self, lanes: Sequence[str]) -> list[LaneStatus]:
        order = list(dict.fromkeys(lanes))
        if not order:
            return []
        now = self._clock()
        with self._transaction() as db:
            usage, state = self._read(db, order, now)
        out = []
        for lane in order:
            used = usage.get(lane, (0, now))[0]
            until, reason, _ = state.get(lane, (0.0, None, 0.0))
            resting = until > now
            out.append(
                LaneStatus(
                    lane=lane,
                    used=used,
                    remaining=max(0, self.rpm - used),
                    cooldown_s=round(until - now, 1) if resting else 0.0,
                    cooldown_reason=reason if resting else None,
                )
            )
        return out
