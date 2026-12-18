"""Inference layer: Claude on Bedrock with caching, recorded fixtures and strict validation."""

from snowbank_core.inference.base import (
    InferenceResult,
    InferenceTask,
    LLMProvider,
    ProviderResponse,
)
from snowbank_core.inference.engine import InferenceEngine, InferenceFixtureStore
from snowbank_core.inference.grounding import (
    find_numbers,
    normalize_text,
    quote_in_source,
    ungrounded_numbers,
)

__all__ = [
    "InferenceEngine",
    "InferenceFixtureStore",
    "InferenceResult",
    "InferenceTask",
    "LLMProvider",
    "ProviderResponse",
    "find_numbers",
    "normalize_text",
    "quote_in_source",
    "ungrounded_numbers",
]
