"""Follow-up revision: one generic Claude task that turns "same for ETH" into request edits.

``snowbank.revise_request`` reads the previous request JSON, the new chat message and ``as_of`` and
returns ``{is_follow_up, edits: [{op, path, value_json}], reason}``. The chat layer applies the edits
and re-validates with the product's request model. ``value_json`` is a JSON-encoded string (not a
free-form value) so the output schema stays valid for structured outputs.

The model never sets a number on its own: every numeric value in an edit must appear in the user's
message or already be in the previous request (percent/fraction and k/m equivalents allowed), or the
edit is dropped.
"""

from __future__ import annotations

import copy
import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from snowbank_core.inference import InferenceTask, find_numbers, ungrounded_numbers
from snowbank_core.runtime import collect_numbers

PROMPT_VERSION = "2026-12-18.1"

SYSTEM = (
    "You are the conversation component of a Snowbank finance agent (paper and testnet only). You decide whether "
    "a chat message refines the user's previous request and, when it does, express the change as minimal JSON "
    "edits to that request. You never invent numbers: every number in an edit must be stated in the message or "
    "already be present in the previous request. Use only what is in <input>."
)

INSTRUCTIONS = (
    "Decide whether the message is a follow-up that modifies previous_request (for example 'same for ETH', "
    "'cap drawdown at 5%', 'use Polymarket instead', 'make it $10k', 'what about next Friday') or a new, unrelated "
    "request (a question that restates everything, a different topic, or something previous_request cannot "
    "express). For a follow-up, return the smallest list of edits that makes previous_request express the new "
    "intent: op 'set' with a dotted path (list items as [i]; use [n] with n equal to the current list length to "
    'append) and value_json holding the new value encoded as JSON (0.05, "ETH", {"venue": "kalshi"}), or op '
    "'remove' with value_json null. Follow request_schema exactly and keep every field the message does not "
    "change. Percentages become fractions where the schema uses fractions (5% -> 0.05). Resolve relative dates "
    "against as_of. Copy symbols and tickers exactly. Never fill in a number the message does not state. For a "
    "new request return is_follow_up false and no edits. Give a one-sentence reason."
)


class RequestEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["set", "remove"]
    path: str = Field(description="Dotted path into the request JSON, list items as [i], e.g. limits.max_drawdown")
    value_json: str | None = Field(description="For op=set: the new value encoded as JSON; null for op=remove")


class Revision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_follow_up: bool
    edits: list[RequestEdit]
    reason: str


def revise_task(
    *,
    product: str,
    request_schema: dict[str, Any],
    previous: dict[str, Any],
    message: str,
    as_of_iso: str,
) -> InferenceTask[Revision]:
    return InferenceTask(
        name="snowbank.revise_request",
        prompt_version=PROMPT_VERSION,
        system=SYSTEM,
        instructions=INSTRUCTIONS,
        input={
            "product": product,
            "request_schema": request_schema,
            "previous_request": previous,
            "message": message,
            "as_of": as_of_iso,
        },
        output_model=Revision,
        max_tokens=1500,
    )


# --------------------------------------------------------------------------------------------
# applying edits
# --------------------------------------------------------------------------------------------
_PATH_RE = re.compile(r"^[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*|\[\d+\])*$")
_TOKEN_RE = re.compile(r"[A-Za-z_][\w-]*|\[\d+\]")
_SCALE = {"k": 1e3, "m": 1e6, "bn": 1e9, "b": 1e9}


def parse_path(path: str) -> list[str | int]:
    path = path.strip().removeprefix("$.").removeprefix("request.")
    if not _PATH_RE.match(path):
        raise ValueError(f"invalid path {path!r}")
    return [int(t[1:-1]) if t.startswith("[") else t for t in _TOKEN_RE.findall(path)]


def set_path(obj: dict[str, Any], path: str, value: Any) -> None:
    """Set ``value`` at a dotted path, creating missing containers. ``[len]`` appends to a list."""
    tokens = parse_path(path)
    cur: Any = obj
    for i, tok in enumerate(tokens):
        last = i == len(tokens) - 1
        fresh: Any = None if last else ([] if isinstance(tokens[i + 1], int) else {})
        if isinstance(tok, str):
            if not isinstance(cur, dict):
                raise ValueError(f"{path}: {tok!r} is not inside an object")
            if last:
                cur[tok] = value
            else:
                if not isinstance(cur.get(tok), dict | list):
                    cur[tok] = fresh
                cur = cur[tok]
        else:
            if not isinstance(cur, list):
                raise ValueError(f"{path}: [{tok}] is not inside a list")
            if tok > len(cur):
                raise ValueError(f"{path}: index {tok} is past the end of the list ({len(cur)} items)")
            if tok == len(cur):
                cur.append(value if last else fresh)
            elif last:
                cur[tok] = value
            if not last:
                cur = cur[tok]


def remove_path(obj: dict[str, Any], path: str) -> None:
    tokens = parse_path(path)
    cur: Any = obj
    for tok in tokens[:-1]:
        if isinstance(tok, str):
            cur = cur.get(tok) if isinstance(cur, dict) else None
        else:
            cur = cur[tok] if isinstance(cur, list) and tok < len(cur) else None
        if cur is None:
            return
    tail = tokens[-1]
    if isinstance(tail, str) and isinstance(cur, dict):
        cur.pop(tail, None)
    elif isinstance(tail, int) and isinstance(cur, list) and tail < len(cur):
        del cur[tail]


def _numeric_leaves(value: Any) -> list[float]:
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, int | float):
        return [float(value)]
    if isinstance(value, dict):
        return [n for v in value.values() for n in _numeric_leaves(v)]
    if isinstance(value, list):
        return [n for v in value for n in _numeric_leaves(v)]
    return []


def _literal(value: float) -> str:
    if value.is_integer():
        return str(int(value))
    return f"{value:.10f}".rstrip("0").rstrip(".")


def stated_numbers(message: str, previous: dict[str, Any]) -> list[float]:
    """Numbers the user stated (with k/m/bn applied) plus every number already in the previous request."""
    out = [value * _SCALE.get(suffix, 1.0) for _, value, suffix in find_numbers(message)]
    out.extend(collect_numbers(previous))
    return out


def apply_edits(
    previous: dict[str, Any], edits: list[RequestEdit], *, message: str
) -> tuple[dict[str, Any], list[str], list[str]]:
    """Apply edits to a copy of ``previous``. Returns (payload, applied paths, rejected 'path: reason')."""
    payload = copy.deepcopy(previous)
    facts = stated_numbers(message, previous)
    applied: list[str] = []
    rejected: list[str] = []
    for edit in edits:
        try:
            if edit.op == "remove":
                remove_path(payload, edit.path)
                applied.append(edit.path)
                continue
            raw = edit.value_json
            try:
                value = json.loads(raw) if raw is not None else None
            except json.JSONDecodeError:
                value = raw  # a bare string such as ETH
            leaves = _numeric_leaves(value)
            if leaves and ungrounded_numbers(" ".join(_literal(n) for n in leaves), facts):
                rejected.append(f"{edit.path}: number not stated in the message")
                continue
            set_path(payload, edit.path, value)
            applied.append(edit.path)
        except ValueError as exc:
            rejected.append(f"{edit.path}: {exc}")
    return payload, applied, rejected
