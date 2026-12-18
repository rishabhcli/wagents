"""Unit tests: hashing, time parsing, redaction, validation, config, cache, grounding."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel, Field
from snowbank_core.cache import DiskCache
from snowbank_core.config import DataMode, InferenceMode, load_settings
from snowbank_core.errors import ConfigError, RequestValidationError
from snowbank_core.hashing import canonical_json, content_hash
from snowbank_core.inference.grounding import find_numbers, quote_in_source, ungrounded_numbers
from snowbank_core.redaction import REDACTED, redact, redact_text, sanitize_url
from snowbank_core.timeutil import age_seconds, parse_timestamp
from snowbank_core.validation import parse_model

pytestmark = pytest.mark.unit


def test_canonical_json_is_order_independent() -> None:
    a = {"b": 1, "a": [1, 2, {"z": 1.5, "y": datetime(2026, 1, 1, tzinfo=UTC)}]}
    b = {"a": [1, 2, {"y": datetime(2026, 1, 1, tzinfo=UTC), "z": 1.5}], "b": 1}
    assert canonical_json(a) == canonical_json(b)
    assert content_hash(a) == content_hash(b)
    assert content_hash({"x": float("nan")}) == content_hash({"x": float("nan")})


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (1765000000, datetime(2025, 12, 6, 5, 46, 40, tzinfo=UTC)),
        (1765000000000, datetime(2025, 12, 6, 5, 46, 40, tzinfo=UTC)),
        ("1765000000000", datetime(2025, 12, 6, 5, 46, 40, tzinfo=UTC)),
        ("2026-12-18T17:00:00Z", datetime(2026, 12, 18, 17, tzinfo=UTC)),
        ("2026-12-18T12:00:00-05:00", datetime(2026, 12, 18, 17, tzinfo=UTC)),
    ],
)
def test_parse_timestamp_variants(raw: object, expected: datetime) -> None:
    assert parse_timestamp(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "not a date", 0, -5, True])
def test_parse_timestamp_rejects_garbage(raw: object) -> None:
    assert parse_timestamp(raw) is None


def test_age_seconds() -> None:
    t0 = datetime(2026, 12, 18, 12, tzinfo=UTC)
    assert age_seconds(t0, datetime(2026, 12, 18, 12, 1, tzinfo=UTC)) == 60
    assert age_seconds(None, t0) is None


def test_redaction_patterns_and_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MY_SERVICE_API_KEY", "supersecretvalue123")
    text = (
        "key AKIAABCDEFGHIJKLMNOP and Bearer abc.def.ghijklmnop and sk-ant-api03-xyzxyzxyzxyz "
        "api_key=hunter22222 token: 'tok-123456789' env supersecretvalue123"
    )
    out = redact_text(text)
    for leaked in [
        "AKIAABCDEFGHIJKLMNOP",
        "abc.def.ghijklmnop",
        "sk-ant-api03",
        "hunter22222",
        "tok-123456789",
        "supersecretvalue123",
    ]:
        assert leaked not in out
    data = redact(
        {
            "api_key": "x" * 20,
            "input_tokens": 512,
            "max_tokens": 4096,
            "rng_seed": 7,
            "nested": {"password": "p"},
        }
    )
    assert data["api_key"] == REDACTED
    assert data["input_tokens"] == 512
    assert data["max_tokens"] == 4096
    assert data["rng_seed"] == 7
    assert data["nested"]["password"] == REDACTED


def test_redaction_keeps_public_hashes() -> None:
    block_hash = "0x" + "ab" * 32
    assert redact_text(f"block {block_hash}") == f"block {block_hash}"


def test_sanitize_url_strips_credentials() -> None:
    url = "https://api.stlouisfed.org/fred/series/observations?series_id=CPIAUCSL&api_key=abcdef123&file_type=json"
    clean = sanitize_url(url)
    assert "abcdef123" not in clean
    assert "series_id=CPIAUCSL" in clean


class _Leg(BaseModel):
    probability: float = Field(ge=0, le=1)


class _Req(BaseModel):
    model_config = {"extra": "forbid"}
    name: str
    legs: list[_Leg]


def test_parse_model_reports_exact_fields() -> None:
    with pytest.raises(RequestValidationError) as exc:
        parse_model(_Req, {"legs": [{"probability": 0.4}, {"probability": 1.4}], "nmae": "typo"})
    fields = {i.field: i for i in exc.value.issues}
    assert "name" in fields and fields["name"].code == "missing"
    assert "legs[1].probability" in fields
    assert "above the allowed maximum" in fields["legs[1].probability"].problem
    assert "nmae" in fields and fields["nmae"].code == "extra_forbidden"


def test_parse_model_rejects_bad_json_and_non_objects() -> None:
    with pytest.raises(RequestValidationError) as exc:
        parse_model(_Req, "{not json")
    assert exc.value.issues[0].code == "json_invalid"
    with pytest.raises(RequestValidationError):
        parse_model(_Req, "[1,2]")


def test_load_settings_env_and_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / "secrets.env"
    env_file.write_text("FRED_API_KEY=from-file-123456\nexport EIA_API_KEY='quoted-value-1'\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SNOWBANK_ENV_FILE", str(env_file))
    monkeypatch.setenv("SNOWBANK_DATA_MODE", "fixture")
    monkeypatch.setenv("SNOWBANK_INFERENCE_MODE", "off")
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    monkeypatch.delenv("EIA_API_KEY", raising=False)
    s = load_settings()
    assert s.data_mode is DataMode.FIXTURE
    assert s.inference_mode is InferenceMode.OFF
    fred = s.secret("FRED_API_KEY")
    assert fred is not None and fred.get_secret_value() == "from-file-123456"
    eia = s.secret("EIA_API_KEY")
    assert eia is not None and eia.get_secret_value() == "quoted-value-1"
    assert "from-file" not in s.model_dump_json()
    assert "from-file" not in repr(fred)
    monkeypatch.setenv("SNOWBANK_DATA_MODE", "bogus")
    with pytest.raises(ConfigError):
        load_settings()


def test_missing_env_file_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SNOWBANK_ENV_FILE", str(tmp_path / "nope.env"))
    with pytest.raises(ConfigError):
        load_settings()


def test_disk_cache_roundtrip_and_ttl(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)
    cache.put("abc123", {"v": 1})
    assert cache.get("abc123")["v"] == 1
    assert cache.get("abc123", max_age_s=3600) is not None
    assert cache.get("missing") is None
    cache.put("old999", {"v": 2}, stored_at=datetime(2020, 1, 1, tzinfo=UTC))
    assert cache.get("old999", max_age_s=60) is None


def test_quote_verification() -> None:
    source = "We find that a 1 SD cold anomaly raises natural-gas demand by 3.1% (t = 4.2) over the\nfollowing week."
    assert quote_in_source("raises natural-gas demand by 3.1%", source)
    assert quote_in_source("a 1 SD cold anomaly raises ... over the following week", source)
    assert not quote_in_source("raises natural-gas demand by 5%", source)
    assert not quote_in_source("short", source)


def test_number_extraction_ignores_dates_and_identifiers() -> None:
    text = "On 2026-12-18 at 17:00 UTC, KXBTC-26DEC31-T120000 traded at 0.42 vs BTCUSDT $97,250.5 (+1.5%)."
    literals = [lit for lit, _, _ in find_numbers(text)]
    assert "0.42" in literals
    assert any("97,250.5" in lit for lit in literals)
    assert not any("120000" in lit for lit in literals)
    assert not any("2026" in lit for lit in literals)


def test_ungrounded_numbers() -> None:
    facts = [0.4213, 97250.5, 0.015, 3.0]
    ok = "The contract implies 42.1% and BTC is near $97,250; the basis is 1.5%."
    assert ungrounded_numbers(ok, facts) == []
    bad = "The contract implies 55% while BTC is $99,000."
    assert set(ungrounded_numbers(bad, facts)) == {"55%", "$99,000"}
    assert ungrounded_numbers("We used 3 venues and 2 windows in 2026.", facts) == []


def test_scientific_notation_preserves_the_exponent_and_precision() -> None:
    assert find_numbers("Funding 2.5e-05 or -8.9E-05.") == [("2.5e-05", 2.5e-05, ""), ("-8.9E-05", -8.9e-05, "")]
    assert ungrounded_numbers("2.5e-05 and 8.9e-05", [2.546e-05, 8.877e-05]) == []
    assert ungrounded_numbers("2.5e-05", [2.5, 2.6e-05]) == ["2.5e-05"]
    assert ungrounded_numbers("1e9999", [1]) == ["1e9999"]


def test_no_secret_files_tracked() -> None:
    root = Path(__file__).resolve().parents[3]
    assert not (root / ".env").exists() or ".env" in (root / ".gitignore").read_text()
    assert "SNOWBANK" not in os.environ.get("NEVER_SET", "")


def test_grounding_ignores_clock_times() -> None:
    """Regression: '17:00Z' and '5 PM ET' are times, not invented numbers."""
    facts = [0.42]
    assert ungrounded_numbers("Settles at 17:00Z (5 PM ET) on Dec 19; implied 42%.", facts) == []
    assert ungrounded_numbers("Observation 22:00:00Z vs 12:00 ET noon.", facts) == []


def test_env_file_can_chain_to_another_secret_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret_file = tmp_path / "existing-secrets.env"
    secret_file.write_text("EIA_API_KEY=chained-value-123\n", encoding="utf-8")
    (tmp_path / ".env").write_text(f"SNOWBANK_ENV_FILE={secret_file}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SNOWBANK_ENV_FILE", raising=False)
    monkeypatch.delenv("EIA_API_KEY", raising=False)
    s = load_settings()
    value = s.secret("EIA_API_KEY")
    assert value is not None and value.get_secret_value() == "chained-value-123"
