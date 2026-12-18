"""Error hierarchy shared by every Snowbank product.

Errors carry a stable machine-readable ``code`` so callers (CLI, HTTP, uAgents) can map them
to exit codes, HTTP statuses and chat replies without parsing messages.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from snowbank_core.schemas import InferenceLane, ValidationIssue


class SnowbankError(Exception):
    """Base class for all Snowbank errors."""

    code = "snowbank_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ConfigError(SnowbankError):
    """Configuration is missing or contradictory."""

    code = "config_error"


class RequestValidationError(SnowbankError):
    """A request failed schema or semantic validation.

    ``issues`` names every offending field with a precise explanation.
    """

    code = "request_invalid"

    def __init__(self, issues: list[ValidationIssue], message: str | None = None) -> None:
        self.issues = issues
        summary = "; ".join(f"{i.field}: {i.problem}" for i in issues[:8])
        if len(issues) > 8:
            summary += f"; ... {len(issues) - 8} more"
        super().__init__(message or f"request validation failed: {summary}")


class SourceFetchError(SnowbankError):
    """A live source could not be fetched (network, HTTP status, parse failure)."""

    code = "source_fetch_failed"

    def __init__(
        self,
        message: str,
        *,
        source: str,
        endpoint: str | None = None,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.source = source
        self.endpoint = endpoint
        self.status_code = status_code
        self.retryable = retryable


class SourceNotConfigured(SourceFetchError):
    """A source needs credentials or configuration that is not present."""

    code = "source_not_configured"


class InferenceError(SnowbankError):
    """Base class for inference failures."""

    code = "inference_error"


class InferenceUnavailable(InferenceError):
    """No inference path (live, cache, fixture) could serve the task."""

    code = "inference_unavailable"


class InferenceProviderError(InferenceError):
    """The model provider returned an error that retries could not fix."""

    code = "inference_provider_error"

    def __init__(self, message: str, *, kind: str, retryable: bool = False, lane: InferenceLane | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.retryable = retryable
        self.lane = lane  # the lane of the last attempt, when known


class InferenceOutputInvalid(InferenceError):
    """Model output failed schema validation, even after the repair attempt."""

    code = "inference_output_invalid"


class ExecutionForbidden(SnowbankError):
    """An action would leave paper/testnet mode. Snowbank never sends real orders."""

    code = "execution_forbidden"
