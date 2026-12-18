"""Contract between products and the shared chat layer.

Products describe *what* to say (``ChatSummary``), *what to ask for* when a request is incomplete
(``FormFieldSpec``), *what to watch* after a run (``WatchSpec``) and *which sibling agents to consult*
(``ConsultRequest``). The chat layer (``snowbank_core.chat``) decides *how* to say it on the Agent
Chat Protocol: Markdown text, interactive cards, progress messages and handoffs.

Everything here is plain Pydantic so products can be tested without uAgents.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from snowbank_core.schemas import StrictModel

ProductName = Literal["marketgrid", "thesislab", "positionforge"]
Comparator = Literal[">", ">=", "<", "<=", "==", "!="]


class SummaryRow(StrictModel):
    label: str = Field(max_length=60)
    value: str = Field(max_length=200)


class NextStep(StrictModel):
    """A button / suggestion shown under a reply.

    ``action`` semantics:
      * ``handoff``: run ``target`` (a sibling product) with ``payload`` (a request JSON object for that
        product, or ``{"text": "..."}`` for its natural-language entry). The reply comes back in this chat.
      * ``watch``: start a watch on the last response (see ``WatchSpec``).
      * ``full_report``: send the full Markdown report of the last response.
      * ``revise``: apply ``payload["text"]`` as a follow-up edit to the last request.
      * ``execute``: re-run the last request with ``payload`` merged in (e.g. paper execution after review).
    """

    label: str = Field(max_length=40)
    action: Literal["handoff", "watch", "full_report", "revise", "execute"]
    target: ProductName | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    primary: bool = False


class ChatSummary(StrictModel):
    """What a product wants said in chat about one response. Every number must come from the response."""

    headline: str = Field(description="At most 3 short lines: the answer first", max_length=600)
    rows: list[SummaryRow] = Field(default_factory=list, max_length=12)
    references: list[str] = Field(default_factory=list, max_length=30)
    verification: str | None = Field(
        default=None,
        description="One line on what was machine-checked, e.g. '14 numbers checked against computed results'",
        max_length=240,
    )
    caveats: list[str] = Field(default_factory=list, max_length=4)
    credits: list[str] = Field(
        default_factory=list, description="Sponsor / outside-creator credits that contributed", max_length=8
    )
    next_steps: list[NextStep] = Field(default_factory=list, max_length=4)
    status: str = "complete"


class FormFieldSpec(StrictModel):
    """How to ask for a missing request field with an interactive form card.

    ``path`` is a dotted path into the request JSON (``limits.max_drawdown`` or ``capital``).
    ``issue_fields`` lists the validation-issue field names (or prefixes) that this form field answers;
    ``missing_keys`` lists free-text ``missing_information`` phrases (lower-case substrings) it answers.
    ``scale`` multiplies a numeric answer before it is written (e.g. 0.01 for "percent" inputs).
    """

    name: str
    path: str
    label: str
    kind: Literal["text", "number", "select", "checkbox"] = "text"
    required: bool = True
    placeholder: str | None = None
    options: list[tuple[str, str]] = Field(default_factory=list, description="(value, label) pairs for select")
    issue_fields: list[str] = Field(default_factory=list)
    missing_keys: list[str] = Field(default_factory=list)
    scale: float | None = None


class WatchCondition(StrictModel):
    """One machine-checkable condition taken from a response (never invented by the chat layer).

    Semantics: the alert fires when ``current <comparator> threshold`` becomes true on a re-check.
    ``id`` must be stable across runs of the same request so the chat layer can match a re-check's
    conditions (from ``watch_spec`` on the new response) to the stored ones.
    """

    id: str
    description: str = Field(max_length=240)
    metric: str
    comparator: Comparator
    threshold: float
    current: float | None = None
    unit: str | None = None


class WatchSpec(StrictModel):
    """What to re-check after a run and how often. ``recheck_request`` is a cheap request JSON (inference off)."""

    conditions: list[WatchCondition] = Field(min_length=1, max_length=10)
    recheck_request: dict[str, Any]
    period_seconds: int = Field(default=300, ge=60, le=86_400)
    label: str = Field(max_length=120)


class ConsultRequest(StrictModel):
    """A product asks a sibling agent for help before it runs."""

    id: str
    target: ProductName
    purpose: str = Field(max_length=200, description="Shown to the user, e.g. 'probability for KXBTCD-…'")
    payload: dict[str, Any] = Field(description="Request JSON for the sibling product")
    timeout_seconds: int = Field(default=150, ge=5, le=600)


class ConsultResult(StrictModel):
    id: str
    target: ProductName
    ok: bool
    status: str
    payload: dict[str, Any] | None = None
    error: str | None = None
    elapsed_seconds: float | None = None
