"""Watches: the agent re-checks a result on its own and messages the user when a condition flips.

A watch is built from ``service.watch_spec(last_response)``: machine-checkable conditions taken from
the response (never invented here) and a cheap ``recheck_request``. ``check_due`` re-runs that request
with inference off for that one run, asks ``watch_spec`` of the new response for the current values of
the same condition ids, and fires when ``current <comparator> threshold`` *becomes* true (false at the
previous observation, true now). A fired condition never fires again. At most three watches per
sender, each expiring after 24 hours.
"""

from __future__ import annotations

import asyncio
import math
import operator
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from uagents_core.contrib.protocols.chat import ChatMessage, EndSessionContent, TextContent

from snowbank_core.chat.render import fmt_number, product_title
from snowbank_core.chat.session import AlertRecord, SessionManager, SessionState, WatchRecord
from snowbank_core.chat.types import Comparator, WatchCondition, WatchSpec
from snowbank_core.config import InferenceMode
from snowbank_core.logging import get_logger, log_event
from snowbank_core.service import ProductService

_LOG = get_logger("chat.watches")

MAX_WATCHES = 3
WATCH_TTL = timedelta(hours=24)

_OPS: dict[str, Callable[[float, float], bool]] = {
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
    "==": lambda a, b: math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12),
    "!=": lambda a, b: not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12),
}


def condition_met(current: float | None, comparator: Comparator, threshold: float) -> bool:
    if current is None or not math.isfinite(current):
        return False
    return _OPS[comparator](current, threshold)


def _value(value: float | None, unit: str | None) -> str:
    if value is None:
        return "n/a"
    return f"{fmt_number(value)}{(' ' + unit) if unit else ''}"


def describe_condition(cond: WatchCondition) -> str:
    return (
        f"{cond.description}: now {_value(cond.current, cond.unit)}; "
        f"alert when {cond.comparator} {_value(cond.threshold, cond.unit)}"
    )


class WatchManager:
    """Starts watches from responses and runs the periodic re-checks for one product agent."""

    def __init__(self, service: ProductService[Any, Any], sessions: SessionManager) -> None:
        self.service = service
        self.sessions = sessions
        self.title = product_title(service.product)

    # -- starting ---------------------------------------------------------------------------------
    def spec_for(self, state: SessionState) -> WatchSpec | None:
        dumped = self.sessions.read_response(state.last_response_path)
        if dumped is None:
            return None
        response = self.service.response_model.model_validate(dumped)
        return self.service.watch_spec(response)

    def start(self, sender: str) -> str:
        """Start a watch on the sender's last response. Returns the text to send."""
        state = self.sessions.load(sender)
        if state.last_response_path is None:
            return 'There is nothing to watch yet: ask me for an analysis first, then say "watch this".'
        try:
            spec = self.spec_for(state)
        except ValueError:
            spec = None
        if spec is None:
            return 'This result has nothing machine-checkable to watch. Try another analysis, then "watch this".'
        now = self.sessions.now()
        active = state.active_watches(now)
        if len(active) >= MAX_WATCHES:
            return (
                f'You already have {MAX_WATCHES} watches running (the limit). Say "stop watching" to clear them, '
                "then try again."
            )
        record = WatchRecord(
            id=uuid.uuid4().hex[:10],
            label=spec.label,
            created_at=now,
            expires_at=now + WATCH_TTL,
            period_seconds=spec.period_seconds,
            next_check_at=now + timedelta(seconds=spec.period_seconds),
            recheck_request=spec.recheck_request,
            conditions=spec.conditions,
            last_values={c.id: c.current for c in spec.conditions},
            last_true={c.id: condition_met(c.current, c.comparator, c.threshold) for c in spec.conditions},
        )

        def add(s: SessionState) -> None:
            s.watches = [*s.active_watches(now), record]

        self.sessions.update(sender, add)
        self.sessions.set_watching(sender, True)
        minutes = max(1, round(spec.period_seconds / 60))
        lines = [
            f"**Watching: {spec.label}**",
            f"I'll re-check every {minutes} min for the next 24 h and message you when any of these becomes true:",
        ]
        for cond in spec.conditions:
            flag = (
                " (already true now; I'll alert if it turns false and then true again)"
                if record.last_true[cond.id]
                else ""
            )
            lines.append(f"- {describe_condition(cond)}{flag}")
        lines.append('Say "alerts" any time to see what fired, or "stop watching" to cancel.')
        return "\n".join(lines)

    def stop(self, sender: str) -> str:
        state = self.sessions.load(sender)
        count = len(state.active_watches(self.sessions.now()))

        def clear(s: SessionState) -> None:
            s.watches = []

        self.sessions.update(sender, clear)
        self.sessions.set_watching(sender, False)
        return f"Stopped {count} watch{'es' if count != 1 else ''}." if count else "You have no watches running."

    def alerts_text(self, sender: str) -> str:
        state = self.sessions.load(sender)
        now = self.sessions.now()
        active = state.active_watches(now)
        lines: list[str] = []
        if state.alerts:
            lines.append("**Alerts**")
            for alert in reversed(state.alerts[-10:]):
                lines.append(f"- {alert.at.strftime('%H:%M UTC')}: {alert.text}")
        else:
            lines.append("No alerts have fired yet.")
        if active:
            lines.append("\n**Watching**")
            for w in active:
                left = max(0, round((w.expires_at - now).total_seconds() / 3600))
                lines.append(f"- {w.label} ({len(w.conditions) - len(w.fired)} open condition(s), {left} h left)")
        elif not state.alerts:
            lines.append('Nothing is being watched. After a result, say "watch this".')
        return "\n".join(lines)

    # -- periodic re-check ----------------------------------------------------------------------
    async def check_due(self, now: datetime | None = None) -> list[tuple[str, ChatMessage]]:
        """Re-check every due watch. Returns (sender, alert message) pairs to send."""
        now = now or self.sessions.now()
        out: list[tuple[str, ChatMessage]] = []
        for sender in self.sessions.watch_senders():
            state = self.sessions.load(sender)
            due = [w for w in state.active_watches(now) if w.next_check_at <= now]
            for watch in due:
                out.extend((sender, msg) for msg in await self._check_one(sender, watch, now))
            if not self.sessions.load(sender).active_watches(now):
                self.sessions.set_watching(sender, False)
        return out

    async def _check_one(self, sender: str, watch: WatchRecord, now: datetime) -> list[ChatMessage]:
        error: str | None = None
        current: dict[str, float | None] = {}
        try:
            response = await asyncio.to_thread(
                self.service.run, watch.recheck_request, inference_mode=InferenceMode.OFF
            )
            spec = self.service.watch_spec(response)
            current = {c.id: c.current for c in spec.conditions} if spec else {}
        except Exception as exc:  # a failed re-check is retried next period, never surfaced as a crash
            error = f"{type(exc).__name__}: {exc}"[:300]
            log_event(_LOG, 30, "watch re-check failed", product=self.service.product, watch=watch.id, error=error)

        fired: list[tuple[WatchCondition, float]] = []

        def apply(s: SessionState) -> None:
            for w in s.watches:
                if w.id != watch.id:
                    continue
                w.checks += 1
                w.last_error = error
                w.next_check_at = now + timedelta(seconds=w.period_seconds)
                for cond in w.conditions:
                    if cond.id in w.fired or cond.id not in current:
                        continue
                    value = current[cond.id]
                    met = condition_met(value, cond.comparator, cond.threshold)
                    was = w.last_true.get(cond.id, False)
                    w.last_values[cond.id] = value
                    w.last_true[cond.id] = met
                    if met and not was and value is not None:
                        w.fired.append(cond.id)
                        fired.append((cond, value))
                for cond, value in fired:
                    s.alerts.append(
                        AlertRecord(
                            id=uuid.uuid4().hex[:10],
                            watch_id=w.id,
                            condition_id=cond.id,
                            at=now,
                            text=f"{w.label}: {cond.description} is now {_value(value, cond.unit)} "
                            f"({cond.comparator} {_value(cond.threshold, cond.unit)})",
                        )
                    )

        self.sessions.update(sender, apply)
        messages = []
        for cond, value in fired:
            text = (
                f"**{self.title} alert: {watch.label}**\n"
                f"{cond.description} is now {_value(value, cond.unit)} "
                f"(your alert: {cond.comparator} {_value(cond.threshold, cond.unit)}).\n\n"
                'Ask me to re-run the analysis for the full picture, or say "alerts" to see everything that fired.'
            )
            messages.append(ChatMessage(content=[TextContent(text=text), EndSessionContent()]))
        return messages
