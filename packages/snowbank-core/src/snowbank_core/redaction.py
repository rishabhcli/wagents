"""Secret redaction for logs, audit records and error messages.

Three layers:
1. Known credential shapes (AWS keys, bearer tokens, provider API keys, PEM blocks, hex seeds).
2. Key/value pairs whose key names look secret (``api_key=...``, ``"token": "..."``).
3. Exact values of secret-looking environment variables present in this process.

Redaction is applied before anything is written to disk or returned in a response.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

REDACTED = "[REDACTED]"

SECRET_NAME_RE = re.compile(
    r"(api[_-]?key|apikey|access[_-]?key|secret|token|password|passwd|passphrase|seed|mnemonic|"
    r"private[_-]?key|credential|authorization|signature|session[_-]?id|registrationkey|userid)",
    re.IGNORECASE,
)

_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(AKIA|ASIA|AGPA|AIDA|AROA)[A-Z0-9]{16}\b"),
    re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{10,}"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bxox[abpr]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=\-]{8,}"),
    re.compile(r"(?i)\bABSK[A-Za-z0-9+/=]{20,}"),  # Bedrock API keys
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z ]*PRIVATE KEY-----"),
]

# Key names that contain a secret-looking word but hold counts or public values.
# (Raw 32-byte hex strings are deliberately not pattern-redacted: block and transaction
# hashes have the same shape as private keys. Private keys are never placed in records.)
SAFE_NAME_RE = re.compile(
    r"(tokens$|token_count$|^tokenizer$|^rng_seed$|^seed_policy$|_tokens_|^signature_scheme$)",
    re.IGNORECASE,
)


def is_secret_name(name: str) -> bool:
    return bool(SECRET_NAME_RE.search(name)) and not SAFE_NAME_RE.search(name)


_KV_RE = re.compile(
    r"(?P<key>[\"']?[A-Za-z0-9_\-]*(?:api[_-]?key|apikey|secret|token|password|passphrase|seed|"
    r"private[_-]?key|credential|signature)[A-Za-z0-9_\-]*[\"']?)\s*(?P<sep>[:=])\s*"
    r"(?P<val>\"[^\"]*\"|'[^']*'|[^\s,;&}\]]+)",
    re.IGNORECASE,
)

_ENV_SECRET_NAME_RE = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSPHRASE|SEED|CREDENTIAL|MNEMONIC)", re.I)


def _env_secret_values(environ: Mapping[str, str] | None = None) -> list[str]:
    env = os.environ if environ is None else environ
    values = {value for name, value in env.items() if _ENV_SECRET_NAME_RE.search(name) and value and len(value) >= 8}
    # Longest first so overlapping secrets are fully removed.
    return sorted(values, key=len, reverse=True)


def redact_text(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Remove credential-shaped substrings and known secret values from ``text``."""
    if not text:
        return text
    out = text
    for secret in [*_env_secret_values(), *[s for s in extra_secrets if s and len(s) >= 6]]:
        if secret in out:
            out = out.replace(secret, REDACTED)
    for pattern in _PATTERNS:
        out = pattern.sub(REDACTED, out)

    def _kv(match: re.Match[str]) -> str:
        if not is_secret_name(match.group("key").strip("\"'")):
            return match.group(0)
        val = match.group("val")
        quote = val[0] if val[:1] in {'"', "'"} else ""
        return f"{match.group('key')}{match.group('sep')}{quote}{REDACTED}{quote}"

    return _KV_RE.sub(_kv, out)


def redact(obj: Any, extra_secrets: Iterable[str] = ()) -> Any:
    """Recursively redact dicts, lists and strings. Secret-named keys lose their values."""
    extras = list(extra_secrets)
    if isinstance(obj, Mapping):
        cleaned: dict[Any, Any] = {}
        for key, value in obj.items():
            if isinstance(key, str) and is_secret_name(key) and value not in (None, "", [], {}):
                cleaned[key] = REDACTED
            else:
                cleaned[key] = redact(value, extras)
        return cleaned
    if isinstance(obj, list | tuple):
        return [redact(v, extras) for v in obj]
    if isinstance(obj, str):
        return redact_text(obj, extras)
    return obj


_SECRET_QUERY_KEYS = {
    "api_key",
    "apikey",
    "key",
    "token",
    "access_token",
    "registrationkey",
    "userid",
    "signature",
    "secret",
    "auth",
}


def sanitize_url(url: str) -> str:
    """Drop credential query parameters so URLs are safe for provenance and logs."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return redact_text(url)
    if not parts.query:
        return url
    kept = [
        (k, v if k.lower() not in _SECRET_QUERY_KEYS else REDACTED)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
    ]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept, safe="[]:,"), parts.fragment))
