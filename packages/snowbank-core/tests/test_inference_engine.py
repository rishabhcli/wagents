"""Inference engine routing, validation repair, fixtures, fallbacks and grounding.

These tests use the TEST-ONLY ScriptedProvider/FailingProvider. Product end-to-end tests use
recorded real model outputs instead.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import BaseModel, Field
from snowbank_core.config import InferenceMode
from snowbank_core.errors import InferenceProviderError
from snowbank_core.inference import InferenceEngine, InferenceTask
from snowbank_core.inference.bedrock import BedrockProvider
from snowbank_core.runtime import collect_numbers, run_grounded
from snowbank_core.schemas import InferenceSource
from snowbank_core.testing import FailingProvider, ScriptedProvider, make_settings

pytestmark = pytest.mark.unit


class Extraction(BaseModel):
    strike: float
    source: str
    confidence: float = Field(ge=0, le=1)


class Story(BaseModel):
    summary: str


def _task(**kw: object) -> InferenceTask[Extraction]:
    base: dict[str, object] = {
        "name": "test.extract",
        "prompt_version": "v1",
        "system": "Extract.",
        "instructions": "Extract strike and source.",
        "input": {"text": "Resolves YES above $120,000 per CF Benchmarks."},
        "output_model": Extraction,
    }
    base.update(kw)
    return InferenceTask(**base)  # type: ignore[arg-type]


def _engine(tmp_path: Path, mode: InferenceMode, provider: object | None, **kw: object) -> InferenceEngine:
    settings = make_settings(tmp_path, inference_mode=mode, **kw)
    factory = (lambda model_id: provider) if provider is not None else None
    return InferenceEngine(settings, fixture_dir=tmp_path / "inf-fixtures", provider_factory=factory)  # type: ignore[arg-type]


GOOD = {"strike": 120000, "source": "CF Benchmarks", "confidence": 0.9}


def test_live_call_validates_caches_and_logs(tmp_path: Path) -> None:
    provider = ScriptedProvider({"Extraction": GOOD})
    engine = _engine(tmp_path, InferenceMode.AUTO, provider)
    first = engine.run(_task())
    assert first.ok and first.source is InferenceSource.LIVE and first.output.strike == 120000
    second = engine.run(_task())
    assert second.source is InferenceSource.CACHED
    assert len(provider.calls) == 1
    log = (tmp_path / ".snowbank" / "logs" / "inference.jsonl").read_text().splitlines()
    assert json.loads(log[0])["task"] == "test.extract"


def test_repair_round_fixes_invalid_output(tmp_path: Path) -> None:
    provider = ScriptedProvider({"Extraction": [{"strike": 1, "source": "x", "confidence": 7}, GOOD]})
    result = _engine(tmp_path, InferenceMode.LIVE, provider).run(_task())
    assert result.ok and result.record.repaired
    assert "failed validation" in provider.calls[1]["messages"][-1]["content"]


def test_persistently_invalid_output_is_unavailable_not_invented(tmp_path: Path) -> None:
    provider = ScriptedProvider({"Extraction": "not json at all"})
    result = _engine(tmp_path, InferenceMode.LIVE, provider).run(_task())
    assert not result.ok and result.source is InferenceSource.UNAVAILABLE
    assert "schema validation" in (result.record.error or "")


def test_record_then_replay_fixture(tmp_path: Path) -> None:
    provider = ScriptedProvider({"Extraction": GOOD}, model_id="us.anthropic.claude-opus-4-6-v1")
    _engine(tmp_path, InferenceMode.LIVE, provider, record_fixtures=True).run(_task())
    replay = _engine(tmp_path / "other", InferenceMode.FIXTURE, None)
    replay.fixtures = _engine(tmp_path, InferenceMode.FIXTURE, None).fixtures
    result = replay.run(_task())
    assert result.source is InferenceSource.FIXTURE
    assert result.record.model_id == "us.anthropic.claude-opus-4-6-v1"
    assert result.record.recorded_at is not None
    changed = replay.run(_task(instructions="Different prompt text."))
    assert changed.source is InferenceSource.UNAVAILABLE, "editing a prompt must not replay a stale fixture"


def test_auto_falls_back_to_fixture_when_provider_fails(tmp_path: Path) -> None:
    _engine(tmp_path, InferenceMode.LIVE, ScriptedProvider({"Extraction": GOOD}), record_fixtures=True).run(_task())
    engine = _engine(tmp_path / "b", InferenceMode.AUTO, FailingProvider("rate_limited"))
    engine.fixtures = _engine(tmp_path, InferenceMode.FIXTURE, None).fixtures
    result = engine.run(_task())
    assert result.source is InferenceSource.FIXTURE
    assert "replayed recorded output" in (result.record.error or "")


def test_off_and_unconfigured_modes(tmp_path: Path) -> None:
    assert _engine(tmp_path, InferenceMode.OFF, None).run(_task()).source is InferenceSource.UNAVAILABLE
    settings = make_settings(tmp_path, inference_mode=InferenceMode.LIVE, bedrock_model_id=None)
    result = InferenceEngine(settings, fixture_dir=None).run(_task())
    assert result.source is InferenceSource.UNAVAILABLE and "not configured" in (result.record.error or "")


def test_model_access_error_tries_fallback_model(tmp_path: Path) -> None:
    providers = {
        "primary": FailingProvider("permission_denied", model_id="primary"),
        "backup": ScriptedProvider({"Extraction": GOOD}, model_id="backup"),
    }
    settings = make_settings(
        tmp_path,
        inference_mode=InferenceMode.LIVE,
        bedrock_model_id="primary",
        bedrock_fallback_model_ids=("backup",),
    )
    engine = InferenceEngine(settings, fixture_dir=None, provider_factory=lambda m: providers[m or "primary"])  # type: ignore[arg-type,return-value]
    result = engine.run(_task())
    assert result.ok and result.record.model_id == "backup"


def test_rate_limit_does_not_switch_models(tmp_path: Path) -> None:
    failing = FailingProvider("rate_limited", model_id="primary")
    backup = ScriptedProvider({"Extraction": GOOD}, model_id="backup")
    settings = make_settings(
        tmp_path,
        inference_mode=InferenceMode.LIVE,
        bedrock_model_id="primary",
        bedrock_fallback_model_ids=("backup",),
    )
    engine = InferenceEngine(
        settings, fixture_dir=None, provider_factory=lambda m: failing if m in (None, "primary") else backup
    )  # type: ignore[arg-type,return-value]
    assert not engine.run(_task()).ok and backup.calls == []


class _FakeMessages:
    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = outcomes
        self.calls = 0

    def create(self, **kwargs: object) -> object:
        outcome = self.outcomes[min(self.calls, len(self.outcomes) - 1)]
        self.calls += 1
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class _Block:
    type = "text"

    def __init__(self, text: str) -> None:
        self.text = text


class _Msg:
    def __init__(self, text: str, stop: str = "end_turn") -> None:
        self.content = [_Block(text)]
        self.stop_reason = stop
        self.model = "claude-opus-4-6"
        self.usage = None


def _bedrock(tmp_path: Path, outcomes: list[object]) -> tuple[BedrockProvider, _FakeMessages]:
    import anthropic  # noqa: F401  (exceptions used by the classifier)

    msgs = _FakeMessages(outcomes)
    client = type("C", (), {"messages": msgs})()
    settings = make_settings(tmp_path, inference_max_retries=3)
    return BedrockProvider(settings, client=client, sleep=lambda s: None), msgs


def _status_error(cls: type, status: int, headers: dict[str, str] | None = None) -> Exception:
    import httpx

    req = httpx.Request("POST", "https://bedrock.test")
    resp = httpx.Response(status, headers=headers or {}, request=req)
    return cls("boom", response=resp, body=None)  # type: ignore[call-arg]


def test_bedrock_retries_rate_limit_and_reports_attempts(tmp_path: Path) -> None:
    import anthropic

    provider, msgs = _bedrock(
        tmp_path,
        [_status_error(anthropic.RateLimitError, 429, {"retry-after": "0"}), _Msg('{"summary":"ok"}')],
    )
    resp = provider.complete(system="s", messages=[], json_schema=None, max_tokens=10, thinking=False)
    assert resp.attempts == 2 and msgs.calls == 2


def test_bedrock_non_retryable_and_refusal(tmp_path: Path) -> None:
    import anthropic

    provider, _ = _bedrock(tmp_path, [_status_error(anthropic.PermissionDeniedError, 403)])
    with pytest.raises(InferenceProviderError) as exc:
        provider.complete(system="s", messages=[], json_schema=None, max_tokens=10, thinking=False)
    assert exc.value.kind == "permission_denied"
    provider2, _ = _bedrock(tmp_path, [_Msg("", stop="refusal")])
    with pytest.raises(InferenceProviderError) as exc2:
        provider2.complete(system="s", messages=[], json_schema=None, max_tokens=10, thinking=False)
    assert exc2.value.kind == "refusal"
    provider3, _ = _bedrock(tmp_path, [_Msg('{"a"', stop="max_tokens")])
    with pytest.raises(InferenceProviderError) as exc3:
        provider3.complete(system="s", messages=[], json_schema=None, max_tokens=10, thinking=False)
    assert exc3.value.kind == "truncated"


def _story_task(feedback: list[str]) -> InferenceTask[Story]:
    return InferenceTask(
        name="test.story",
        prompt_version="v1",
        system="Explain.",
        instructions="Explain the facts." + (f" Do not use: {feedback}" if feedback else ""),
        input={"facts": {"prob": 0.42, "price": 97250.5}},
        output_model=Story,
    )


def test_run_grounded_verifies_or_withholds(tmp_path: Path) -> None:
    facts = collect_numbers({"prob": 0.42, "price": 97250.5})
    good = _engine(
        tmp_path / "g",
        InferenceMode.LIVE,
        ScriptedProvider({"Story": {"summary": "Implied 42% with BTC near $97,250."}}),
    )
    res = run_grounded(good, _story_task, lambda s: [s.summary], facts)
    assert res.narrative.grounding == "verified" and res.narrative.text

    fixed = _engine(
        tmp_path / "f",
        InferenceMode.LIVE,
        ScriptedProvider({"Story": [{"summary": "Implied 60%."}, {"summary": "Implied 42%."}]}),
    )
    res2 = run_grounded(fixed, _story_task, lambda s: [s.summary], facts)
    assert res2.narrative.grounding == "verified" and "corrected" in (res2.narrative.note or "")

    liar = _engine(
        tmp_path / "l",
        InferenceMode.LIVE,
        ScriptedProvider({"Story": {"summary": "Implied 60% at $99,000."}}),
    )
    res3 = run_grounded(liar, _story_task, lambda s: [s.summary], facts)
    assert res3.narrative.grounding == "withheld" and res3.narrative.text is None
    assert "60%" in res3.narrative.ungrounded_numbers

    off = _engine(tmp_path / "o", InferenceMode.OFF, None)
    res4 = run_grounded(off, _story_task, lambda s: [s.summary], facts)
    assert res4.narrative.source is InferenceSource.UNAVAILABLE and res4.narrative.text is None


def test_recording_run_saves_fixture_from_cache_hit(tmp_path: Path) -> None:
    """Regression: a --record-fixtures run served from the cache must still write the fixture."""
    provider = ScriptedProvider({"Extraction": GOOD})
    _engine(tmp_path, InferenceMode.AUTO, provider).run(_task())  # populates the cache only
    recorder = _engine(tmp_path, InferenceMode.AUTO, provider, record_fixtures=True)
    result = recorder.run(_task())
    assert result.source is InferenceSource.CACHED
    assert recorder.fixtures is not None
    assert recorder.fixtures.load("test.extract", _task().input_sha256()) is not None


def test_auth_chain_falls_back_on_credential_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression: an expired AWS login session falls back to the Bedrock API key in auto mode."""
    from snowbank_core.inference import bedrock as bedrock_mod

    built: list[str] = []

    class ExpiredLogin(Exception):
        pass

    def fake_build(settings: object, auth: str | None = None) -> object:
        built.append(auth or "?")
        outcomes: list[object] = [ExpiredLogin("session expired")] if auth == "profile" else [_Msg('{"summary":"ok"}')]
        return type("C", (), {"messages": _FakeMessages(outcomes)})()

    monkeypatch.setattr(bedrock_mod, "build_bedrock_client", fake_build)
    monkeypatch.setattr(BedrockProvider, "_classify", lambda self, exc: ("credentials", False, None))
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "test-bearer-token-value")
    settings = make_settings(tmp_path, aws_profile="expired-profile", bedrock_auth="auto")
    provider = BedrockProvider(settings, sleep=lambda s: None)
    assert provider.auth_method == "profile"
    resp = provider.complete(system="s", messages=[], json_schema=None, max_tokens=10, thinking=False)
    assert resp.text == '{"summary":"ok"}'
    assert provider.auth_method == "bearer"
    assert built == ["profile", "bearer"]


def test_run_grounded_prunes_invented_sentences_when_correction_fails(tmp_path: Path) -> None:
    """Regression: keep verified sentences instead of withholding everything for one invented number."""
    facts = collect_numbers({"prob": 0.42, "price": 97250.5})
    draft = {"summary": "Implied probability is 42%. BTC trades near $97,250. The distance to strike is 269.60 USD."}
    engine = _engine(tmp_path, InferenceMode.LIVE, ScriptedProvider({"Story": [draft, draft]}))
    res = run_grounded(engine, _story_task, lambda s: [s.summary], facts)
    assert res.narrative.grounding == "verified"
    assert res.narrative.text == "Implied probability is 42%. BTC trades near $97,250."
    assert res.output is not None and "269.60" not in res.output.summary
    assert res.narrative.ungrounded_numbers == ["269.60"]
    assert "1 sentence(s) removed" in (res.narrative.note or "")


def test_run_grounded_withholds_when_most_sentences_are_invented(tmp_path: Path) -> None:
    facts = collect_numbers({"prob": 0.42})
    draft = {"summary": "It is 61%. Spot is $99,000. Strike gap is 1,234. Odds are 42%."}
    engine = _engine(tmp_path, InferenceMode.LIVE, ScriptedProvider({"Story": [draft, draft]}))
    res = run_grounded(engine, _story_task, lambda s: [s.summary], facts)
    assert res.narrative.grounding == "withheld"
    assert res.narrative.text is None and res.output is None
