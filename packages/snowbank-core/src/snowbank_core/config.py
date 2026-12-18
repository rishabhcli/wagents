"""Runtime configuration.

Resolution order for every setting: explicit override > process environment > local env files
(``SNOWBANK_ENV_FILE`` entries, then ``./.env``, then ``~/.snowbank/secrets.env``; all git-ignored
or outside the repository) > ``config/inference.toml`` > default.

Secrets (API keys for FRED, EIA, BEA, Glasser, Agentverse, Bedrock bearer tokens) are never
stored on :class:`Settings`. Adapters ask for them through :meth:`Settings.secret`, which reads
the environment or the local env file on demand and never logs the value.
"""

from __future__ import annotations

import os
import subprocess
import tomllib
from enum import StrEnum
from functools import cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from snowbank_core.errors import ConfigError
from snowbank_core.hashing import short_hash


class DataMode(StrEnum):
    LIVE = "live"  # live only; failures become 'unavailable'
    AUTO = "auto"  # live, then cached snapshot, then fixture; each value labelled accordingly
    CACHED = "cached"  # local snapshot cache only
    FIXTURE = "fixture"  # committed fixtures only (deterministic, offline)


class InferenceMode(StrEnum):
    LIVE = "live"  # call the model; failures become 'unavailable'
    AUTO = "auto"  # cache, then live model, then recorded fixture
    CACHED = "cached"  # inference cache only
    FIXTURE = "fixture"  # recorded fixtures only (deterministic, offline)
    OFF = "off"  # no inference; products return deterministic results only


BedrockAuth = Literal["auto", "profile", "bearer", "default_chain"]
# Per-lane credential restriction recorded by `snowbank models lanes --probe --write`:
# profile = signed AWS credentials (the named profile; the default chain, e.g. an EC2 instance role,
# where no profile is configured), api_key = the Bedrock API key only, default = the default chain only.
LaneAuth = Literal["profile", "api_key", "default"]
_LANE_AUTH_ALIASES = {"bearer": "api_key", "default_chain": "default", "iam": "profile"}


class BedrockLane(BaseModel):
    """One (region, invoke id) route to the same Claude model.

    Bedrock quotas are per region and inference profile, so spreading calls over several lanes
    raises throughput without changing the model.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")

    region: str = Field(min_length=1)
    model_id: str = Field(min_length=1, description="InvokeModel id: us./eu./apac./global. profile or a regional id")
    auth: LaneAuth | None = Field(
        default=None, description="credential restriction; None follows SNOWBANK_BEDROCK_AUTH"
    )

    @field_validator("auth", mode="before")
    @classmethod
    def _normalise_auth(cls, value: Any) -> Any:
        if isinstance(value, str):
            value = value.strip().lower()
            return _LANE_AUTH_ALIASES.get(value, value) or None
        return value

    @property
    def key(self) -> str:
        """Limiter identity: quotas are per region and invoke id, whatever the credentials."""
        return f"{self.region}/{self.model_id}"


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return values
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :]
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def find_repo_root(start: Path | None = None) -> Path | None:
    """Locate the Snowbank repository root (directory holding config/inference.toml)."""
    candidates = [start or Path.cwd(), Path(__file__).resolve()]
    for origin in candidates:
        for parent in [origin, *origin.parents]:
            if (parent / "config" / "inference.toml").is_file():
                return parent
    return None


@cache
def code_version() -> str:
    env = os.environ.get("SNOWBANK_CODE_VERSION")
    if env:
        return env
    root = find_repo_root()
    if root is None:
        return "unknown"
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],  # noqa: S607
            cwd=root,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    sha = out.stdout.strip()
    if not sha:
        return "unknown"
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],  # noqa: S607
        cwd=root,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    ).stdout.strip()
    return f"{sha}{'-dirty' if dirty else ''}"


class InferenceDefaults(BaseModel):
    """Values recorded by `snowbank models discover --write` in config/inference.toml."""

    model_config = ConfigDict(extra="ignore")

    model_id: str | None = None
    base_model_id: str | None = None
    region: str | None = None
    selection_reason: str | None = None
    discovered_at: str | None = None
    fallback_model_ids: list[str] = Field(default_factory=list)
    lanes: list[BedrockLane] = Field(default_factory=list)


def inference_config_path() -> Path | None:
    """The inference config in use: ``SNOWBANK_INFERENCE_CONFIG``, else the repo's config/inference.toml."""
    override = os.environ.get("SNOWBANK_INFERENCE_CONFIG")
    if override:
        return Path(override).expanduser()
    root = find_repo_root()
    return root / "config" / "inference.toml" if root else None


def load_inference_defaults(path: Path | None = None) -> InferenceDefaults:
    if path is None:
        path = inference_config_path()
    if path is None or not path.is_file():
        return InferenceDefaults()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot read inference config {path}: {exc}") from exc
    bedrock = data.get("bedrock", {})
    try:
        return InferenceDefaults.model_validate(bedrock)
    except ValueError as exc:
        raise ConfigError(f"invalid [bedrock] section in {path}: {exc}") from exc


class Settings(BaseModel):
    """Non-secret runtime configuration. Safe to log and fingerprint."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    home: Path
    data_mode: DataMode = DataMode.AUTO
    inference_mode: InferenceMode = InferenceMode.AUTO
    bedrock_model_id: str | None = None
    bedrock_fallback_model_ids: tuple[str, ...] = ()
    aws_region: str | None = None
    aws_profile: str | None = None
    bedrock_auth: BedrockAuth = "auto"
    # Lanes for the primary model (config/inference.toml [[bedrock.lanes]]). Empty = the single
    # (aws_region, bedrock_model_id) lane, exactly as before lanes existed.
    bedrock_lanes: tuple[BedrockLane, ...] = ()
    bedrock_lane_rpm: int = Field(default=5, ge=1, description="requests per 60 s allowed per lane")
    bedrock_lane_wait_s: float = Field(default=120.0, ge=0, description="max wait for a free lane")
    inference_timeout_s: float = 180.0
    inference_max_retries: int = 4
    http_timeout_s: float = 12.0
    http_max_retries: int = 2
    log_level: str = "INFO"
    log_content: Literal["metadata", "redacted", "full"] = "redacted"
    record_fixtures: bool = False
    fixture_overlays: tuple[Path, ...] = ()
    env_files: tuple[Path, ...] = ()
    # local: 127.0.0.1, no registration, local address book (default, used by tests).
    # mailbox: Agentverse mailbox + registration + published manifests (ASI:One discoverable).
    agent_mode: Literal["local", "mailbox"] = "local"
    # Public HTTPS URL of this agent's /submit route ("{product}" is replaced by the product name).
    # When set in mailbox mode, the agent registers this endpoint on the Almanac instead of its
    # Agentverse mailbox, so delivery does not depend on the mailbox transfer quota.
    public_endpoint: str | None = None
    # With a public endpoint, keep the Agentverse mailbox as a low-weight second endpoint (and keep
    # polling it), so ASI:One, which delivers to agents Agentverse lists as mailbox agents, still
    # reaches the agent while direct senders use the public URL. Turn off once Agentverse lists the
    # agent as a custom agent (snowbank agents connect).
    mailbox_fallback: bool = True
    # Per-sender admission limits for public chat and typed requests: (max messages, window seconds).
    sender_limits: tuple[tuple[int, int], ...] = ((20, 300), (60, 3600))
    # Sender addresses whose messages are dropped without a reply.
    blocked_senders: tuple[str, ...] = ()
    # Outside RiskGuard agent asked for an advisory pre-trade check by products that support one
    # (PositionForge). On by default only in mailbox (published) mode; None disables it.
    riskguard_address: str | None = None
    riskguard_timeout_s: float = Field(default=25.0, gt=0, le=120)
    # Outside Hunch Backtest agent asked for a historical replay by ThesisLab (BTC/ETH dossiers).
    # Same defaults: on only in mailbox (published) mode; None disables it.
    hunch_address: str | None = None
    hunch_timeout_s: float = Field(default=25.0, gt=0, le=120)
    # Payment Protocol: off, or testnet FET only (never mainnet).
    payments: Literal["off", "testnet"] = "off"

    @field_validator("public_endpoint")
    @classmethod
    def _check_public_endpoint(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.startswith(("https://", "http://")) or not value.rstrip("/").endswith("/submit"):
            raise ValueError("SNOWBANK_PUBLIC_ENDPOINT must be an http(s) URL ending in /submit")
        return value

    # -- secrets -----------------------------------------------------------------------------
    def secret(self, name: str) -> SecretStr | None:
        """Read a secret from the environment, then the local env files in order. Never logged."""
        value = os.environ.get(name)
        if not value:
            for path in self.env_files:
                value = _parse_env_file(path).get(name)
                if value:
                    break
        return SecretStr(value) if value else None

    def configured_secret_names(self, names: list[str]) -> dict[str, bool]:
        """Which of ``names`` are configured (values are never returned)."""
        return {name: self.has_secret(name) for name in names}

    def has_secret(self, name: str) -> bool:
        return self.secret(name) is not None

    # -- derived paths ------------------------------------------------------------------------
    @property
    def cache_dir(self) -> Path:
        return self.home / "cache"

    @property
    def log_dir(self) -> Path:
        return self.home / "logs"

    @property
    def audit_dir(self) -> Path:
        return self.home / "audit"

    @property
    def agents_dir(self) -> Path:
        return self.home / "agents"

    @property
    def chat_dir(self) -> Path:
        return self.home / "chat"

    @property
    def locks_dir(self) -> Path:
        """Cross-process coordination files (e.g. the Bedrock lane limiter)."""
        return self.home / "locks"

    @property
    def published(self) -> bool:
        """True when agents register on Agentverse and publish their protocol manifests."""
        return self.agent_mode != "local"

    def fingerprint(self) -> str:
        public = self.model_dump(mode="json", exclude={"home", "env_files"})
        return short_hash(public)

    def with_overrides(self, **changes: Any) -> Settings:
        return self.model_copy(update=changes)


def _first(*values: str | None) -> str | None:
    for value in values:
        if value:
            return value
    return None


def _bool(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _riskguard_address(raw: str | None, agent_mode: str) -> str | None:
    """``SNOWBANK_RISKGUARD_ADDRESS``: unset means on in mailbox mode only; empty or ``off`` disables."""
    from snowbank_core.chat.external import RISKGUARD_ADDRESS

    return _outside_address(raw, agent_mode, RISKGUARD_ADDRESS, "SNOWBANK_RISKGUARD_ADDRESS")


def _hunch_address(raw: str | None, agent_mode: str) -> str | None:
    """``SNOWBANK_HUNCH_ADDRESS``: unset means on in mailbox mode only; empty or ``off`` disables."""
    from snowbank_core.chat.external import HUNCH_ADDRESS

    return _outside_address(raw, agent_mode, HUNCH_ADDRESS, "SNOWBANK_HUNCH_ADDRESS")


def _outside_address(raw: str | None, agent_mode: str, default: str, env_name: str) -> str | None:
    if raw is None:
        return default if agent_mode == "mailbox" else None
    value = raw.strip()
    if value.lower() in {"", "off", "0", "false", "no", "none"}:
        return None
    if not value.startswith("agent1"):
        raise ConfigError(f"{env_name} must be an agent1… address or 'off', got {value!r}")
    return value


def _sender_limits(raw: str | None) -> tuple[tuple[int, int], ...]:
    """Parse ``SNOWBANK_SENDER_LIMITS`` such as ``20/300,60/3600`` (max/seconds); ``off`` disables."""
    if raw is None or not raw.strip():
        return ((20, 300), (60, 3600))
    if raw.strip().lower() in {"off", "0", "false", "no", "none"}:
        return ()
    limits: list[tuple[int, int]] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        count, sep, window = part.partition("/")
        try:
            if not sep:
                raise ValueError
            limits.append((int(count), int(window)))
        except ValueError:
            raise ConfigError(f"SNOWBANK_SENDER_LIMITS entries look like 20/300 (max/seconds), got {part!r}") from None
        if limits[-1][0] < 1 or limits[-1][1] < 1:
            raise ConfigError(f"SNOWBANK_SENDER_LIMITS values must be positive, got {part!r}")
    return tuple(limits)


def load_settings(**overrides: Any) -> Settings:
    """Build settings from overrides, environment, local env file and config/inference.toml."""
    env_files: list[Path] = []
    for raw in (os.environ.get("SNOWBANK_ENV_FILE") or "").split(os.pathsep):
        if raw.strip():
            path = Path(raw.strip()).expanduser()
            if not path.is_file():
                raise ConfigError(f"SNOWBANK_ENV_FILE points to a missing file: {path}")
            env_files.append(path)
    for default in (Path.cwd() / ".env", Path.home() / ".snowbank" / "secrets.env"):
        if default.is_file() and default not in env_files:
            env_files.append(default)
            # An env file may point at further env files (e.g. an existing local secret file).
            for raw in (_parse_env_file(default).get("SNOWBANK_ENV_FILE") or "").split(os.pathsep):
                extra = Path(raw.strip()).expanduser() if raw.strip() else None
                if extra is not None and extra.is_file() and extra not in env_files:
                    env_files.append(extra)
    file_values: dict[str, str] = {}
    for path in reversed(env_files):  # earlier files win
        file_values.update(_parse_env_file(path))

    def get(name: str) -> str | None:
        return _first(os.environ.get(name), file_values.get(name))

    defaults = load_inference_defaults()
    home = Path(get("SNOWBANK_HOME") or (Path.cwd() / ".snowbank")).expanduser()

    try:
        data_mode = DataMode(get("SNOWBANK_DATA_MODE") or DataMode.AUTO.value)
    except ValueError as exc:
        raise ConfigError(f"SNOWBANK_DATA_MODE must be one of {[m.value for m in DataMode]}: {exc}") from exc
    try:
        inference_mode = InferenceMode(get("SNOWBANK_INFERENCE_MODE") or InferenceMode.AUTO.value)
    except ValueError as exc:
        raise ConfigError(f"SNOWBANK_INFERENCE_MODE must be one of {[m.value for m in InferenceMode]}: {exc}") from exc

    overlays_raw = get("SNOWBANK_FIXTURE_OVERLAYS")
    overlays = tuple(Path(p).expanduser() for p in overlays_raw.split(os.pathsep) if p) if overlays_raw else ()
    fallback_raw = get("SNOWBANK_BEDROCK_FALLBACK_MODEL_IDS")
    fallbacks = (
        tuple(m.strip() for m in fallback_raw.split(",") if m.strip())
        if fallback_raw
        else tuple(defaults.fallback_model_ids)
    )

    lanes_switch = (get("SNOWBANK_BEDROCK_LANES") or "").strip().lower()
    lanes = () if lanes_switch in {"off", "0", "false", "no", "none"} else tuple(defaults.lanes)

    values: dict[str, Any] = {
        "home": home,
        "data_mode": data_mode,
        "inference_mode": inference_mode,
        "bedrock_model_id": _first(get("SNOWBANK_BEDROCK_MODEL_ID"), defaults.model_id),
        "bedrock_fallback_model_ids": fallbacks,
        "aws_region": _first(get("SNOWBANK_AWS_REGION"), get("AWS_REGION"), get("AWS_DEFAULT_REGION"), defaults.region),
        "aws_profile": _first(get("SNOWBANK_AWS_PROFILE"), get("AWS_PROFILE")),
        "bedrock_auth": get("SNOWBANK_BEDROCK_AUTH") or "auto",
        "bedrock_lanes": lanes,
        "bedrock_lane_rpm": int(get("SNOWBANK_BEDROCK_LANE_RPM") or 5),
        "bedrock_lane_wait_s": float(get("SNOWBANK_BEDROCK_LANE_WAIT_S") or 120.0),
        "inference_timeout_s": float(get("SNOWBANK_INFERENCE_TIMEOUT_S") or 180.0),
        "inference_max_retries": int(get("SNOWBANK_INFERENCE_MAX_RETRIES") or 4),
        "http_timeout_s": float(get("SNOWBANK_HTTP_TIMEOUT_S") or 12.0),
        "http_max_retries": int(get("SNOWBANK_HTTP_MAX_RETRIES") or 2),
        "log_level": (get("SNOWBANK_LOG_LEVEL") or "INFO").upper(),
        "log_content": get("SNOWBANK_LOG_CONTENT") or "redacted",
        "record_fixtures": _bool(get("SNOWBANK_RECORD_FIXTURES")),
        "fixture_overlays": overlays,
        "env_files": tuple(env_files),
        "agent_mode": (get("SNOWBANK_AGENT_MODE") or "local").strip().lower(),
        "public_endpoint": (get("SNOWBANK_PUBLIC_ENDPOINT") or "").strip() or None,
        "mailbox_fallback": (get("SNOWBANK_MAILBOX_FALLBACK") or "on").strip().lower()
        not in {"off", "0", "false", "no"},
        "sender_limits": _sender_limits(get("SNOWBANK_SENDER_LIMITS")),
        "blocked_senders": tuple(
            a.strip() for a in (get("SNOWBANK_BLOCKED_SENDERS") or "").replace(";", ",").split(",") if a.strip()
        ),
        "riskguard_address": _riskguard_address(
            os.environ["SNOWBANK_RISKGUARD_ADDRESS"]
            if "SNOWBANK_RISKGUARD_ADDRESS" in os.environ
            else file_values.get("SNOWBANK_RISKGUARD_ADDRESS"),
            (get("SNOWBANK_AGENT_MODE") or "local").strip().lower(),
        ),
        "riskguard_timeout_s": float(get("SNOWBANK_RISKGUARD_TIMEOUT_S") or 25.0),
        "hunch_address": _hunch_address(
            os.environ["SNOWBANK_HUNCH_ADDRESS"]
            if "SNOWBANK_HUNCH_ADDRESS" in os.environ
            else file_values.get("SNOWBANK_HUNCH_ADDRESS"),
            (get("SNOWBANK_AGENT_MODE") or "local").strip().lower(),
        ),
        "hunch_timeout_s": float(get("SNOWBANK_HUNCH_TIMEOUT_S") or 25.0),
        "payments": (get("SNOWBANK_PAYMENTS") or "off").strip().lower(),
    }
    values.update({k: v for k, v in overrides.items() if v is not None})
    try:
        return Settings(**values)
    except ValueError as exc:
        raise ConfigError(f"invalid configuration: {exc}") from exc
