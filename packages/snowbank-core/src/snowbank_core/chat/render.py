"""ChatSummary → short, scannable Markdown for chat. Never raw JSON.

Every number shown comes from the product's ``ChatSummary`` (built from its response) or from a
``WatchCondition`` the product produced; this module only formats.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from snowbank_core.chat.types import ChatSummary, NextStep, SummaryRow
from snowbank_core.schemas import ValidationIssue

PRODUCT_TITLES = {"marketgrid": "MarketGrid", "thesislab": "ThesisLab", "positionforge": "PositionForge"}
CHUNK_CHARS = 20_000


def product_title(product: str | None) -> str:
    if not product:
        return "Snowbank"
    return PRODUCT_TITLES.get(product, product[:1].upper() + product[1:])


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def rows_table(rows: Sequence[SummaryRow]) -> str:
    if not rows:
        return ""
    body = "\n".join(f"| {_cell(r.label)} | {_cell(r.value)} |" for r in rows)
    return f"| Item | Value |\n|---|---|\n{body}"


def next_steps_text(steps: Sequence[NextStep]) -> str:
    if not steps:
        return ""
    items = "\n".join(f"{i}. {s.label}" for i, s in enumerate(steps, 1))
    return f"**Next steps** (tap a button or reply with the number)\n{items}"


def render_summary(
    summary: ChatSummary,
    *,
    notes: Sequence[str] = (),
    include_next_steps: bool = True,
) -> str:
    lines = [ln.strip().removeprefix(">").strip() for ln in summary.headline.strip().splitlines() if ln.strip()]
    lines = [ln for ln in lines if ln]
    parts: list[str] = []
    if lines:
        first = lines[0] if "**" in lines[0] else f"**{lines[0]}**"  # never nest bold markers
        parts.append("\n".join([first, *lines[1:]]))
    table = rows_table(summary.rows)
    if table:
        parts.append(table)
    if summary.references:
        parts.append("**Sources**\n" + "\n".join(f"- {ref}" for ref in summary.references))
    if notes:
        parts.append("**Asked the other agents**\n" + "\n".join(f"- {n}" for n in notes))
    if summary.caveats:
        parts.append("**Caveats**\n" + "\n".join(f"- {c}" for c in summary.caveats))
    if summary.verification:
        parts.append(f"Verified: {summary.verification}")
    if summary.credits:
        parts.append("Credits: " + "; ".join(summary.credits))
    if summary.status and summary.status not in {"complete", "ok"}:
        parts.append(f"Status: {summary.status}")
    if include_next_steps:
        steps = next_steps_text(summary.next_steps)
        if steps:
            parts.append(steps)
    return "\n\n".join(parts)


def render_capabilities(title: str, description: str, prompts: Sequence[str]) -> str:
    parts = [f"**{title}**", description.strip() or f"{title} is a Snowbank finance agent."]
    if prompts:
        parts.append("**Try**\n" + "\n".join(f'{i}. "{p}"' for i, p in enumerate(prompts, 1)))
    parts.append(
        'After a result you can ask follow-ups ("same for ETH", "cap drawdown at 5%"), or say '
        '"full report", "watch this" or "alerts". Paper and testnet only: nothing here places real orders.'
    )
    return "\n\n".join(parts)


def render_issues(title: str, issues: Sequence[ValidationIssue], example: str | None = None) -> str:
    shown = list(issues)[:8]
    lines = [f"I can't run {title} on that yet:"]
    for issue in shown:
        field = "" if issue.field in {"<root>", ""} else f"**{issue.field}**: "
        lines.append(f"- {field}{issue.problem}")
    if len(issues) > len(shown):
        lines.append(f"- …and {len(issues) - len(shown)} more")
    if example:
        lines.append(f'\nFor example: "{example}"')
    return "\n".join(lines)


def fmt_number(value: float) -> str:
    if not math.isfinite(value):
        return str(value)
    if value.is_integer() and abs(value) < 1e15:
        return f"{int(value):,}"
    if abs(value) >= 1:
        return f"{value:,.4f}".rstrip("0").rstrip(".")
    return f"{value:.4g}"


def split_markdown(text: str, limit: int = CHUNK_CHARS) -> list[str]:
    """Split on line boundaries into chunks of at most ``limit`` characters (hard-wrapping long lines)."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current = ""
    for line in text.splitlines(keepends=True):
        while len(line) > limit:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(line[:limit])
            line = line[limit:]
        if len(current) + len(line) > limit:
            chunks.append(current)
            current = ""
        current += line
    if current:
        chunks.append(current)
    return chunks
