"""Interactive cards for the Agent Chat Protocol, built only with the uagents_core card helpers.

Every CTA ``selection`` is a flat dict of primitives (the card-response wire format accepts only
str/int/float/bool values) carrying ``snowbank_action`` so a returning selection is recognisable,
whether it comes back as card-response ``MetadataContent`` or, from older clients, as JSON text.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from uagents_core.contrib.protocols.chat import ChatMessage, MetadataContent, TextContent
from uagents_core.contrib.protocols.chat.cards import (
    CarouselCardPayload,
    CarouselItem,
    CtaAction,
    DetailCardPayload,
    DetailSummaryRow,
    FormCardPayload,
    FormField,
    FormFieldOption,
    ReviewCardPayload,
    ReviewSummaryRow,
    create_card_content,
    extract_card,
    extract_card_response,
)

from snowbank_core.chat.types import FormFieldSpec, NextStep, SummaryRow

ACTION_KEY = "snowbank_action"
MAX_DETAIL_CTAS = 4
_TITLE_CHARS = 80


def _title(text: str) -> str:
    first = text.strip().splitlines()[0] if text.strip() else ""
    first = re.sub(r"[*_`#]", "", first).strip().lstrip(">").strip()
    return first if len(first) <= _TITLE_CHARS else first[: _TITLE_CHARS - 1] + "…"


# --------------------------------------------------------------------------------------------
# builders
# --------------------------------------------------------------------------------------------
def form_card(
    *, title: str, fields: Sequence[FormFieldSpec], card_id: UUID, submit_label: str = "Run"
) -> MetadataContent:
    """Ask for missing request fields. Field ``name`` is echoed back in the submitted selection."""
    built: list[FormField] = []
    for spec in fields:
        kind = spec.kind
        options = [FormFieldOption(value=v, label=lbl) for v, lbl in spec.options] or None
        if kind == "select" and not options:
            kind = "text"  # a select without options would not validate
        built.append(
            FormField(
                name=spec.name,
                kind=kind,
                label=spec.label,
                required=spec.required,
                options=options if kind == "select" else None,
                placeholder=spec.placeholder,
            )
        )
    payload = FormCardPayload(
        title=_title(title),
        fields=built,
        submit_cta=CtaAction(
            label=submit_label,
            selection={ACTION_KEY: "form_submit", "card_id": str(card_id)},
            primary=True,
        ),
    )
    return create_card_content(payload, card_id=card_id)


def review_card(
    *,
    title: str,
    rows: Sequence[SummaryRow],
    step: NextStep,
    step_index: int,
    card_id: UUID,
    reject_label: str = "Cancel",
) -> MetadataContent:
    """Confirmation before an ``execute`` step (approve runs it, reject cancels)."""
    summary = [ReviewSummaryRow(label=r.label, value=r.value) for r in rows] or [
        ReviewSummaryRow(label="Action", value=step.label)
    ]
    payload = ReviewCardPayload(
        title=_title(title),
        summary_rows=summary,
        approve_cta=CtaAction(
            label=step.label,
            selection={ACTION_KEY: "review", "decision": "approve", "step": step_index, "card_id": str(card_id)},
            primary=True,
        ),
        reject_cta=CtaAction(
            label=reject_label,
            selection={ACTION_KEY: "review", "decision": "reject", "card_id": str(card_id)},
        ),
    )
    return create_card_content(payload, card_id=card_id)


def detail_card(
    *, title: str, rows: Sequence[SummaryRow], next_steps: Sequence[NextStep], card_id: UUID
) -> MetadataContent:
    """Summary rows plus up to four next-step buttons (a 'Full report' button when there are none)."""
    ctas = [
        CtaAction(
            label=step.label,
            selection={ACTION_KEY: "next_step", "step": i, "card_id": str(card_id)},
            primary=step.primary,
        )
        for i, step in enumerate(next_steps[:MAX_DETAIL_CTAS])
    ]
    if not ctas:
        ctas = [CtaAction(label="Full report", selection={ACTION_KEY: "full_report", "card_id": str(card_id)})]
    payload = DetailCardPayload(
        title=_title(title),
        summary_rows=[DetailSummaryRow(label=r.label, value=r.value) for r in rows] or None,
        ctas=ctas,
    )
    return create_card_content(payload, card_id=card_id)


@dataclass(frozen=True)
class CarouselChoice:
    id: str
    title: str
    cta_label: str
    selection: dict[str, str | int | float | bool]
    subtitle: str | None = None
    secondary_text: str | None = None


def carousel_card(
    *, title: str | None, choices: Sequence[CarouselChoice], card_id: UUID, subtitle: str | None = None
) -> MetadataContent:
    """A row of options (starter prompts, matching contracts), each with its own button."""
    payload = CarouselCardPayload(
        title=_title(title) if title else None,
        subtitle=subtitle,
        items=[
            CarouselItem(
                id=c.id,
                title=c.title,
                subtitle=c.subtitle,
                secondary_text=c.secondary_text,
                primary_cta=CtaAction(label=c.cta_label, selection={**c.selection, "card_id": str(card_id)}),
            )
            for c in choices
        ],
    )
    return create_card_content(payload, card_id=card_id)


def prompt_carousel(prompts: Sequence[str], card_id: UUID, *, title: str = "Try one of these") -> MetadataContent:
    return carousel_card(
        title=title,
        choices=[
            CarouselChoice(
                id=f"prompt-{i}",
                title=p,
                cta_label="Ask this",
                selection={ACTION_KEY: "prompt", "index": i},
            )
            for i, p in enumerate(prompts)
        ],
        card_id=card_id,
    )


# --------------------------------------------------------------------------------------------
# reading responses
# --------------------------------------------------------------------------------------------
@dataclass
class CardReply:
    """A card interaction coming back from the user (standard metadata or legacy JSON text)."""

    selection: dict[str, Any] = field(default_factory=dict)
    card_id: str | None = None
    text: str | None = None
    cancelled: bool = False
    legacy: bool = False

    @property
    def action(self) -> str | None:
        value = self.selection.get(ACTION_KEY)
        return str(value) if value is not None else None

    def values(self) -> dict[str, Any]:
        """Submitted form values: the selection minus our routing keys, plus a JSON object in ``text``."""
        out = {k: v for k, v in self.selection.items() if k not in {ACTION_KEY, "card_id"}}
        if self.text:
            try:
                extra = json.loads(self.text)
            except json.JSONDecodeError:
                extra = None
            if isinstance(extra, dict):
                out.update({k: v for k, v in extra.items() if k not in {ACTION_KEY, "card_id"}})
        return out

    @property
    def referenced_card(self) -> str | None:
        raw = self.selection.get("card_id")
        return str(raw) if raw is not None else self.card_id


def parse_card_reply(msg: ChatMessage) -> CardReply | None:
    """Return the card response in ``msg``, or None when it is an ordinary chat message."""
    for block in msg.content:
        if isinstance(block, MetadataContent):
            resp = extract_card_response(block)
            if resp is None:
                continue
            return CardReply(
                selection=dict(resp.selection or {}),
                card_id=str(resp.card_id) if resp.card_id else None,
                text=resp.text,
                cancelled=resp.cancelled,
            )
    for block in msg.content:
        if isinstance(block, TextContent):
            obj = _json_object(block.text)
            if obj is not None and ACTION_KEY in obj:
                return CardReply(selection=obj, legacy=True)
    return None


def _json_object(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    if not (stripped.startswith("{") and stripped.endswith("}")):
        return None
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


# --------------------------------------------------------------------------------------------
# text rendering (CLI client, logs)
# --------------------------------------------------------------------------------------------
def card_ctas(content: MetadataContent) -> list[tuple[str, dict[str, Any]]]:
    """(label, selection) for each button of a card request, in display order."""
    card = extract_card(content)
    if card is None:
        return []
    p = card.payload
    if isinstance(p, DetailCardPayload):
        return [(c.label, dict(c.selection)) for c in p.ctas]
    if isinstance(p, ReviewCardPayload):
        out = [(p.approve_cta.label, dict(p.approve_cta.selection))]
        if p.reject_cta is not None:
            out.append((p.reject_cta.label, dict(p.reject_cta.selection)))
        return out
    if isinstance(p, CarouselCardPayload):
        return [(f"{i.primary_cta.label}: {i.title}", dict(i.primary_cta.selection)) for i in p.items]
    if isinstance(p, FormCardPayload):
        return [(p.submit_cta.label, dict(p.submit_cta.selection))]
    return []


def describe_card(content: MetadataContent) -> str | None:
    """Readable text for a card request (title, rows, numbered buttons), or None if not a card."""
    card = extract_card(content)
    if card is None:
        return None
    p = card.payload
    lines: list[str] = []
    if isinstance(p, DetailCardPayload):
        lines.append(f"[card] {p.title}")
        lines.extend(f"    {r.label}: {r.value}" for r in p.summary_rows or [])
    elif isinstance(p, ReviewCardPayload):
        lines.append(f"[review] {p.title}")
        lines.extend(f"    {r.label}: {r.value}" for r in p.summary_rows)
    elif isinstance(p, FormCardPayload):
        lines.append(f"[form] {p.title or 'Details needed'}")
        for f in p.fields:
            extra = f" ({', '.join(o.value for o in f.options)})" if f.options else ""
            lines.append(f"    {f.name}: {f.label} [{f.kind}{', required' if f.required else ''}]{extra}")
    elif isinstance(p, CarouselCardPayload):
        lines.append(f"[choices] {p.title or ''}".rstrip())
    else:
        lines.append("[card]")
    ctas = card_ctas(content)
    if ctas and not isinstance(p, FormCardPayload):
        lines.append("    buttons: " + "  ".join(f"{i}) {label}" for i, (label, _) in enumerate(ctas, 1)))
    return "\n".join(lines)
