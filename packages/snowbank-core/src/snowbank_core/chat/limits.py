"""Per-sender admission control for the public chat and typed protocols.

Every message a public agent accepts can start live data fetches and a Claude call, and every
reply costs transfer on the agent's transport. One automated sender looping on our replies must
not be able to exhaust a quota that every other user shares. :class:`SenderLimiter` applies
sliding-window limits per sender address (for example 20 messages per 5 minutes and 60 per hour)
and a static blocklist.

A rejected sender gets at most one short notice per rejection streak. Later rejected messages are
dropped without any reply (not even an acknowledgement), so two agents can never ping-pong on
limit notices. Sibling Snowbank agents are exempt: they are trusted and already bounded by the
user request that triggered them.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass

DEFAULT_SENDER_LIMITS: tuple[tuple[int, int], ...] = ((20, 300), (60, 3600))


@dataclass(frozen=True)
class Admission:
    allowed: bool
    notify: bool = False  # True only for the first rejection of a streak
    retry_after_s: int = 0
    reason: str = ""  # "", "blocked" or "rate_limited"


class SenderLimiter:
    """Thread-safe sliding-window limiter keyed by sender address."""

    def __init__(
        self,
        limits: Iterable[tuple[int, int]] = DEFAULT_SENDER_LIMITS,
        *,
        blocked: Iterable[str] = (),
        exempt: Callable[[str], bool] | None = None,
        clock: Callable[[], float] = time.monotonic,
        max_tracked: int = 10_000,
    ) -> None:
        self.limits = tuple(sorted((int(n), int(w)) for n, w in limits if n > 0 and w > 0))
        self.blocked = frozenset(s.strip() for s in blocked if s and s.strip())
        self._exempt = exempt or (lambda _sender: False)
        self._clock = clock
        self._max_tracked = max_tracked
        self._longest = max((w for _, w in self.limits), default=0)
        self._lock = threading.Lock()
        self._seen: dict[str, deque[float]] = {}
        self._notified: set[str] = set()

    def admit(self, sender: str) -> Admission:
        """Record one message from ``sender`` if it is within every limit."""
        if sender in self.blocked:
            return Admission(False, reason="blocked")
        if not self.limits or self._exempt(sender):
            return Admission(True)
        now = self._clock()
        with self._lock:
            times = self._seen.get(sender)
            if times is None:
                if len(self._seen) >= self._max_tracked:
                    self._prune(now)
                times = self._seen.setdefault(sender, deque())
            while times and now - times[0] >= self._longest:
                times.popleft()
            retry = 0.0
            for limit, window in self.limits:
                in_window = [t for t in times if now - t < window]
                if len(in_window) >= limit:
                    retry = max(retry, window - (now - in_window[-limit]))
            if retry > 0:
                first = sender not in self._notified
                self._notified.add(sender)
                return Admission(False, notify=first, retry_after_s=max(1, int(retry + 0.999)), reason="rate_limited")
            times.append(now)
            self._notified.discard(sender)
            return Admission(True)

    def _prune(self, now: float) -> None:
        for key in [k for k, v in self._seen.items() if not v or now - v[-1] >= self._longest]:
            self._seen.pop(key, None)
            self._notified.discard(key)


def limit_notice(title: str, retry_after_s: int) -> str:
    minutes = max(1, round(retry_after_s / 60))
    wait = f"{minutes} minute{'s' if minutes != 1 else ''}"
    return (
        f"{title} is pausing requests from this conversation for about {wait} because it sent many "
        "messages in a short time. Nothing else is needed; send your request again after that."
    )
