"""Request parsing with precise, field-level validation errors."""

from __future__ import annotations

import json
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from snowbank_core.errors import RequestValidationError
from snowbank_core.schemas import ValidationIssue

M = TypeVar("M", bound=BaseModel)

_FRIENDLY = {
    "missing": "this field is required",
    "extra_forbidden": "unknown field; check the spelling against the request schema",
    "greater_than_equal": "value is below the allowed minimum",
    "less_than_equal": "value is above the allowed maximum",
    "greater_than": "value must be strictly greater than the minimum",
    "less_than": "value must be strictly less than the maximum",
    "literal_error": "value is not one of the allowed options",
    "enum": "value is not one of the allowed options",
    "datetime_from_date_parsing": "expected an ISO-8601 timestamp such as 2026-12-18T17:00:00Z",
    "datetime_parsing": "expected an ISO-8601 timestamp such as 2026-12-18T17:00:00Z",
    "float_parsing": "expected a number",
    "int_parsing": "expected an integer",
    "string_too_short": "value is too short",
    "too_short": "list has too few items",
    "too_long": "list has too many items",
}


def _loc_to_path(loc: tuple[int | str, ...]) -> str:
    path = ""
    for part in loc:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}" if path else str(part)
    return path or "<root>"


def _truncate(value: Any, limit: int = 120) -> str | None:
    if value is None:
        return None
    try:
        text = json.dumps(value, default=str)
    except (TypeError, ValueError):
        text = repr(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def issues_from_validation_error(exc: ValidationError, prefix: str = "") -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for err in exc.errors(include_url=False):
        loc = tuple(p for p in err.get("loc", ()) if p not in ("function-after", "function-before"))
        path = _loc_to_path(loc)
        if prefix:
            path = f"{prefix}.{path}" if path != "<root>" else prefix
        err_type = str(err.get("type", "invalid"))
        msg = str(err.get("msg", "invalid value"))
        friendly = _FRIENDLY.get(err_type)
        ctx = err.get("ctx") or {}
        if friendly and ctx:
            details = ", ".join(f"{k}={v}" for k, v in ctx.items() if k != "error")
            problem = f"{friendly} ({details})" if details else friendly
        elif friendly and err_type != "value_error":
            problem = f"{friendly}: {msg}" if err_type in ("literal_error", "enum") else friendly
        else:
            problem = msg.removeprefix("Value error, ")
        issues.append(
            ValidationIssue(
                field=path,
                problem=problem,
                code=err_type,
                input_value=_truncate(err.get("input")) if err_type != "missing" else None,
            )
        )
    return issues


def parse_model(model: type[M], payload: Any, *, prefix: str = "") -> M:
    """Validate ``payload`` (dict, JSON string or bytes) into ``model``.

    Raises :class:`RequestValidationError` listing every offending field.
    """
    try:
        if isinstance(payload, bytes | bytearray):
            payload = payload.decode("utf-8")
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError as exc:
                raise RequestValidationError(
                    [
                        ValidationIssue(
                            field="<root>",
                            problem=f"request is not valid JSON: {exc.msg} at line {exc.lineno} col {exc.colno}",
                            code="json_invalid",
                        )
                    ]
                ) from exc
        if not isinstance(payload, dict):
            raise RequestValidationError(
                [
                    ValidationIssue(
                        field="<root>",
                        problem=f"request must be a JSON object, got {type(payload).__name__}",
                        code="type_error",
                    )
                ]
            )
        return model.model_validate(payload)
    except ValidationError as exc:
        raise RequestValidationError(issues_from_validation_error(exc, prefix)) from exc


def issue(field: str, problem: str, code: str = "semantic", value: Any = None) -> ValidationIssue:
    """Build a semantic validation issue (cross-field rules that schemas cannot express)."""
    return ValidationIssue(field=field, problem=problem, code=code, input_value=_truncate(value))
