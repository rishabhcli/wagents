"""Bedrock lanes: config, the shared limiter, rotation on throttles, lane records and `models lanes`.

Everything here is offline: Bedrock clients and boto3 control-plane clients are TEST-ONLY fakes.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
import tomllib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel
from snowbank_core import admin_cli
from snowbank_core.config import BedrockLane, InferenceMode, load_inference_defaults, load_settings
from snowbank_core.errors import InferenceProviderError
from snowbank_core.inference import InferenceEngine, InferenceTask
from snowbank_core.inference import discovery as discovery_mod
from snowbank_core.inference.bedrock import BedrockProvider, reset_lane_state
from snowbank_core.inference.discovery import (
    LANES_BEGIN,
    DiscoveryReport,
    ModelCandidate,
    replace_lanes_block,
    write_inference_config,
)
from snowbank_core.inference.lanes import LaneLimiter, LaneWaitTimeout, base_model_of, lanes_for_model
from snowbank_core.schemas import InferenceSource
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.unit

OPUS = "anthropic.claude-opus-4-6-v1"
US_OPUS = f"us.{OPUS}"
REPO_CONFIG = Path(__file__).resolve().parents[3] / "config" / "inference.toml"


@pytest.fixture(autouse=True)
def _clean(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv("AWS_BEARER_TOKEN_BEDROCK", raising=False)
    reset_lane_state()
    yield
    reset_lane_state()


# -- fakes ---------------------------------------------------------------------------------------
class _Block:
    type = "text"

    def __init__(self, text: str) -> None:
        self.text = text


class _Msg:
    def __init__(self, text: str = '{"summary":"ok"}') -> None:
        self.content = [_Block(text)]
        self.stop_reason = "end_turn"
        self.model = "claude-opus-4-6"
        self.usage = None


def _status_error(cls: type, status: int, headers: dict[str, str] | None = None) -> Exception:
    import httpx

    req = httpx.Request("POST", "https://bedrock.test")
    resp = httpx.Response(status, headers=headers or {}, request=req)
    return cls("boom", response=resp, body=None)  # type: ignore[call-arg]


def _throttle() -> Exception:
    import anthropic

    return _status_error(anthropic.RateLimitError, 429)


class FakeLaneClients:
    """client_factory(region, method): scripted outcomes per region (the last one repeats)."""

    def __init__(self, outcomes: dict[str, list[object]]) -> None:
        self.outcomes = outcomes
        self.calls: list[tuple[str, str, str]] = []

    def __call__(self, region: str, method: str) -> object:
        fake = self

        class Messages:
            def create(self, **kwargs: Any) -> object:
                fake.calls.append((region, method, kwargs["model"]))
                seq = fake.outcomes[region]
                outcome = seq.pop(0) if len(seq) > 1 else seq[0]
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome

        return type("Client", (), {"messages": Messages()})()


def _lanes(*regions: str, auth: str | None = None) -> tuple[BedrockLane, ...]:
    return tuple(BedrockLane(region=r, model_id=US_OPUS, auth=auth) for r in regions)  # type: ignore[arg-type]


def _pool(
    tmp_path: Path, outcomes: dict[str, list[object]], **settings_kw: Any
) -> tuple[BedrockProvider, FakeLaneClients, list[float], LaneLimiter]:
    settings_kw.setdefault("bedrock_lanes", _lanes(*outcomes))
    settings_kw.setdefault("inference_max_retries", 3)
    settings = make_settings(tmp_path, **settings_kw)
    clients = FakeLaneClients(outcomes)
    sleeps: list[float] = []
    limiter = LaneLimiter.for_settings(settings)
    provider = BedrockProvider(settings, client_factory=clients, sleep=sleeps.append, limiter=limiter)
    return provider, clients, sleeps, limiter


def _complete(provider: BedrockProvider) -> Any:
    return provider.complete(system="s", messages=[], json_schema=None, max_tokens=16, thinking=False)


# -- config ----------------------------------------------------------------------------------------
def test_lanes_load_from_toml_and_env_switches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "inference.toml"
    path.write_text(
        textwrap.dedent(
            f"""
            [bedrock]
            model_id = "{US_OPUS}"
            region = "us-east-2"

            [[bedrock.lanes]]
            region = "us-east-2"
            model_id = "{US_OPUS}"
            auth = "bearer"

            [[bedrock.lanes]]
            region = "eu-west-1"
            model_id = "eu.{OPUS}"
            auth = "profile"
            """
        ),
        encoding="utf-8",
    )
    defaults = load_inference_defaults(path)
    assert [(lane.region, lane.auth) for lane in defaults.lanes] == [("us-east-2", "api_key"), ("eu-west-1", "profile")]

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SNOWBANK_INFERENCE_CONFIG", str(path))
    for name in ("SNOWBANK_BEDROCK_LANES", "SNOWBANK_BEDROCK_LANE_RPM", "SNOWBANK_ENV_FILE"):
        monkeypatch.delenv(name, raising=False)
    settings = load_settings()
    assert settings.bedrock_lanes == tuple(defaults.lanes) and settings.bedrock_lane_rpm == 5
    assert settings.bedrock_lanes[1].key == f"eu-west-1/eu.{OPUS}"
    monkeypatch.setenv("SNOWBANK_BEDROCK_LANE_RPM", "7")
    assert load_settings().bedrock_lane_rpm == 7
    monkeypatch.setenv("SNOWBANK_BEDROCK_LANES", "off")
    assert load_settings().bedrock_lanes == ()


def test_lanes_apply_only_to_their_model(tmp_path: Path) -> None:
    assert base_model_of(US_OPUS) == OPUS and base_model_of(f"global.{OPUS}") == OPUS and base_model_of(OPUS) == OPUS
    settings = make_settings(
        tmp_path, bedrock_lanes=(*_lanes("us-east-2"), BedrockLane(region="eu-west-1", model_id=f"eu.{OPUS}"))
    )
    assert len(lanes_for_model(settings, US_OPUS)) == 2
    assert lanes_for_model(settings, "us.anthropic.claude-opus-5") == ()  # a fallback model gets the single route
    assert lanes_for_model(make_settings(tmp_path), US_OPUS) == ()


def test_no_lanes_keeps_the_single_route(tmp_path: Path) -> None:
    msgs = FakeLaneClients({"us-east-2": [_throttle(), _Msg()]})
    client = msgs("us-east-2", "injected")
    sleeps: list[float] = []
    provider = BedrockProvider(make_settings(tmp_path, inference_max_retries=3), client=client, sleep=sleeps.append)
    assert provider.lanes == ()
    resp = _complete(provider)
    assert resp.attempts == 2 and len(sleeps) == 1, "single route: a throttle is retried after a backoff"
    assert resp.lane is not None and (resp.lane.region, resp.lane.model_id) == ("us-east-2", US_OPUS)
    assert not (tmp_path / ".snowbank" / "locks").exists(), "no limiter without lanes"


# -- rotation ----------------------------------------------------------------------------------------
def test_throttle_on_one_lane_moves_to_the_next_without_backoff(tmp_path: Path) -> None:
    provider, clients, sleeps, limiter = _pool(tmp_path, {"us-east-2": [_throttle()], "us-west-2": [_Msg()]})
    resp = _complete(provider)
    assert sleeps == [], "a throttled lane must not trigger a backoff while another lane is free"
    assert [c[0] for c in clients.calls] == ["us-east-2", "us-west-2"]
    assert resp.attempts == 2 and resp.lane is not None and resp.lane.region == "us-west-2"
    assert resp.model_id == US_OPUS, "the record keeps the configured model id; the lane says where it ran"
    status = {s.lane: s for s in limiter.status([lane.key for lane in provider.lanes])}
    assert status[f"us-east-2/{US_OPUS}"].cooldown_reason == "throttled"
    assert 55 < status[f"us-east-2/{US_OPUS}"].cooldown_s <= 60


def test_every_lane_throttled_backs_off_then_succeeds(tmp_path: Path) -> None:
    provider, clients, sleeps, limiter = _pool(
        tmp_path, {"us-east-2": [_throttle(), _Msg()], "us-west-2": [_throttle(), _Msg()]}
    )
    resp = _complete(provider)
    assert len(sleeps) == 1, "backoff only once every lane is resting"
    assert [c[0] for c in clients.calls] == ["us-east-2", "us-west-2", "us-east-2"]
    assert resp.lane is not None and resp.lane.region == "us-east-2"
    status = {s.lane: s for s in limiter.status([lane.key for lane in provider.lanes])}
    assert status[f"us-east-2/{US_OPUS}"].cooldown_reason is None, "a lane that answered is usable again"


def test_throttled_everywhere_gives_up_after_the_retry_budget(tmp_path: Path) -> None:
    provider, _, sleeps, _ = _pool(
        tmp_path, {"us-east-2": [_throttle()], "us-west-2": [_throttle()]}, inference_max_retries=2
    )
    with pytest.raises(InferenceProviderError) as exc:
        _complete(provider)
    assert exc.value.kind == "rate_limited" and len(sleeps) == 2
    assert exc.value.lane is not None


def test_credential_failure_tries_the_next_method_then_rests_the_lane(tmp_path: Path) -> None:
    import anthropic

    denied = _status_error(anthropic.AuthenticationError, 401)
    provider, clients, sleeps, limiter = _pool(
        tmp_path,
        {"us-east-2": [denied], "us-west-2": [_Msg()]},
        bedrock_lanes=(*_lanes("us-east-2", auth="profile"), *_lanes("us-west-2")),
        aws_profile="test-profile",
    )
    first = _complete(provider)  # the profile is refused on us-east-2: the call moves on to a free lane
    assert clients.calls == [("us-east-2", "profile", US_OPUS), ("us-west-2", "profile", US_OPUS)]
    assert first.lane is not None and first.lane.region == "us-west-2" and first.lane.auth == "profile"
    keys = [lane.key for lane in provider.lanes]
    assert all(s.cooldown_reason is None for s in limiter.status(keys)), "one refused method does not rest a lane"
    second = _complete(provider)  # us-east-2 is next in rotation and remembers to try its next method
    assert clients.calls[2:] == [("us-east-2", "default_chain", US_OPUS), ("us-west-2", "profile", US_OPUS)]
    assert second.lane is not None and second.lane.region == "us-west-2" and sleeps == []
    status = {s.lane: s for s in limiter.status(keys)}
    assert status[f"us-east-2/{US_OPUS}"].cooldown_reason == "authentication", "every method refused: lane rests"


def test_every_lane_broken_reports_the_error_without_backoff(tmp_path: Path) -> None:
    import anthropic

    provider, _, sleeps, _ = _pool(
        tmp_path,
        {
            "us-east-2": [_status_error(anthropic.PermissionDeniedError, 403)],
            "us-west-2": [_status_error(anthropic.PermissionDeniedError, 403)],
        },
    )
    with pytest.raises(InferenceProviderError) as exc:
        _complete(provider)
    assert exc.value.kind == "permission_denied" and sleeps == []
    with pytest.raises(InferenceProviderError) as again:  # both lanes now rest: fail fast, no backoff
        _complete(provider)
    assert again.value.kind == "permission_denied" and sleeps == []


# -- limiter -----------------------------------------------------------------------------------------
class _FakeTime:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def test_limiter_enforces_rpm_per_lane_and_rotates(tmp_path: Path) -> None:
    t = _FakeTime()
    limiter = LaneLimiter(tmp_path / "l.sqlite", rpm=5, clock=t.clock, sleep=t.sleep)
    picks = []
    for _ in range(10):
        picks.append(limiter.acquire(["a", "b"]))
        t.now += 1
    assert picks == ["a", "b"] * 5, "most capacity first, round-robin on ties"
    with pytest.raises(LaneWaitTimeout):
        limiter.acquire(["a", "b"], timeout=0)
    started = t.now
    assert limiter.acquire(["a", "b"], timeout=120) == "a"  # blocks until a's first token returns
    assert t.now == pytest.approx(started + 50, abs=0.05)
    t.now += 60
    assert [s.remaining for s in limiter.status(["a", "b"])] == [5, 5]


def test_limiter_cooldown_skips_lane_and_signals_backoff(tmp_path: Path) -> None:
    t = _FakeTime()
    limiter = LaneLimiter(tmp_path / "l.sqlite", rpm=5, clock=t.clock, sleep=t.sleep)
    limiter.cooldown("a", 60, "throttled")
    assert limiter.acquire(["a", "b"]) == "b"
    limiter.cooldown("b", 30, "throttled")
    assert limiter.acquire(["a", "b"]) is None, "every lane resting: caller backs off"
    assert limiter.acquire(["a", "b"], include_cooling=True) == "b", "after a backoff: the rest that ends first"
    t.now += 61
    assert limiter.acquire(["a"]) == "a"


def test_limiter_is_shared_by_two_connections(tmp_path: Path) -> None:
    path = tmp_path / "locks" / "bedrock_lanes.sqlite"
    first, second = LaneLimiter(path, rpm=5), LaneLimiter(path, rpm=5)
    for _ in range(5):
        assert first.acquire(["x"]) == "x"
    with pytest.raises(LaneWaitTimeout):
        second.acquire(["x"], timeout=0)
    second.cooldown("y", 60, "throttled")
    assert first.acquire(["y"]) is None


def test_limiter_is_shared_across_processes(tmp_path: Path) -> None:
    path = tmp_path / "locks" / "bedrock_lanes.sqlite"
    script = textwrap.dedent(
        """
        import sys
        from pathlib import Path
        from snowbank_core.inference.lanes import LaneLimiter, LaneWaitTimeout
        limiter = LaneLimiter(Path(sys.argv[1]), rpm=5)
        got = 0
        for _ in range(5):
            try:
                limiter.acquire(["a", "b"], timeout=0)
                got += 1
            except LaneWaitTimeout:
                pass
        print(got)
        """
    )
    procs = [
        subprocess.Popen([sys.executable, "-c", script, str(path)], stdout=subprocess.PIPE, text=True, cwd=tmp_path)  # noqa: S603
        for _ in range(4)
    ]
    counts = [int(p.communicate(timeout=60)[0].strip()) for p in procs]
    assert all(p.returncode == 0 for p in procs)
    assert sum(counts) == 10, f"2 lanes x 5/min must be shared by every process, got {counts}"
    assert [s.remaining for s in LaneLimiter(path, rpm=5).status(["a", "b"])] == [0, 0]


# -- engine records --------------------------------------------------------------------------------
class Story(BaseModel):
    summary: str


def test_engine_records_the_lane_on_live_calls(tmp_path: Path) -> None:
    settings = make_settings(
        tmp_path, inference_mode=InferenceMode.AUTO, bedrock_lanes=_lanes("us-east-2", "us-west-2")
    )
    clients = FakeLaneClients({"us-east-2": [_throttle()], "us-west-2": [_Msg()]})
    engine = InferenceEngine(
        settings,
        fixture_dir=None,
        provider_factory=lambda m: BedrockProvider(settings, model_id=m, client_factory=clients, sleep=lambda s: None),
    )
    task = InferenceTask(
        name="test.story", prompt_version="v1", system="s", instructions="i", input={"x": 1}, output_model=Story
    )
    live = engine.run(task)
    assert live.source is InferenceSource.LIVE and live.record.lane is not None
    assert (live.record.lane.region, live.record.lane.model_id) == ("us-west-2", US_OPUS)
    assert live.record.model_dump(mode="json")["lane"]["region"] == "us-west-2"
    entry = json.loads((settings.log_dir / "inference.jsonl").read_text().splitlines()[-1])
    assert entry["lane"] == {"region": "us-west-2", "model_id": US_OPUS, "auth": "default"}
    cached = engine.run(task)
    assert cached.source is InferenceSource.CACHED and cached.record.cache_key == live.record.cache_key
    assert "lane" not in cached.record.model_dump(mode="json"), "records without a lane serialize as before"


# -- models lanes ------------------------------------------------------------------------------------
class FakeControl:
    """boto3 'bedrock' client: system inference profiles and foundation models per region."""

    def __init__(self, region: str, profiles: list[str], error: str | None = None) -> None:
        self.region, self.profiles, self.error = region, profiles, error

    def list_inference_profiles(self, **kwargs: Any) -> dict[str, Any]:
        if self.error:
            from botocore.exceptions import ClientError

            raise ClientError({"Error": {"Code": self.error, "Message": "not enabled"}}, "ListInferenceProfiles")
        return {"inferenceProfileSummaries": [{"inferenceProfileId": p, "status": "ACTIVE"} for p in self.profiles]}

    def list_foundation_models(self, **kwargs: Any) -> dict[str, Any]:
        return {"modelSummaries": [{"modelId": OPUS, "inferenceTypesSupported": ["INFERENCE_PROFILE"]}]}


ACCOUNT = {
    "us-east-2": FakeControl("us-east-2", [US_OPUS, f"global.{OPUS}", "us.anthropic.claude-opus-5"]),
    "us-west-2": FakeControl("us-west-2", [US_OPUS, f"global.{OPUS}"]),
    "eu-west-1": FakeControl("eu-west-1", [f"eu.{OPUS}", f"global.{OPUS}"]),
    "ap-south-1": FakeControl("ap-south-1", [], error="UnrecognizedClientException"),
}


class FakeRuntime:
    """The API key works only in us-east-2; global. in eu-west-1 is not served; everything else answers."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    def __call__(self, settings: Any, method: str, region: str) -> object:
        import anthropic

        fake = self

        class Messages:
            def create(self, **kwargs: Any) -> object:
                fake.calls.append((region, method, kwargs["model"]))
                assert kwargs["max_tokens"] == 16
                if method == "bearer" and region != "us-east-2":
                    raise _status_error(anthropic.PermissionDeniedError, 403)
                if region == "eu-west-1" and kwargs["model"].startswith("global."):
                    raise _status_error(anthropic.NotFoundError, 404)
                return _Msg("ok")

        return type("Client", (), {"messages": Messages()})()


def _cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, FakeRuntime]:
    config = tmp_path / "inference.toml"
    config.write_text(REPO_CONFIG.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SNOWBANK_INFERENCE_CONFIG", str(config))
    monkeypatch.setenv("SNOWBANK_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("SNOWBANK_AWS_PROFILE", "test-profile")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "test-bearer-value")
    for name in ("SNOWBANK_BEDROCK_LANES", "SNOWBANK_ENV_FILE", "SNOWBANK_BEDROCK_AUTH", "SNOWBANK_BEDROCK_MODEL_ID"):
        monkeypatch.delenv(name, raising=False)
    runtime = FakeRuntime()
    monkeypatch.setattr(discovery_mod, "_control_client_factory", lambda settings: ACCOUNT.__getitem__)
    monkeypatch.setattr(discovery_mod, "_runtime_client", runtime)
    return config, runtime


def test_models_lanes_probe_write_round_trips_the_toml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config, runtime = _cli_env(tmp_path, monkeypatch)
    original = config.read_text(encoding="utf-8")
    preamble = original.split(LANES_BEGIN)[0].rstrip()  # the repo config may already hold a lane block
    regions = "us-east-2,us-west-2,eu-west-1,ap-south-1"
    assert admin_cli.main(["models", "lanes", "--probe", "--write", "--regions", regions]) == 0
    out = capsys.readouterr().out
    assert "Answered: 5 lane(s) x 5 requests/min = 25 requests/min" in out
    assert "ap-south-1" in out and "listing failed" in out

    text = config.read_text(encoding="utf-8")
    assert text.startswith(preamble), "everything before the lane block is kept byte for byte"
    assert text.count(LANES_BEGIN) == 1
    assert "# Active Claude models listed in this account/region at discovery time:" in text
    data = tomllib.loads(text)
    before = tomllib.loads(original)
    assert {k: v for k, v in data["bedrock"].items() if k != "lanes"} == {
        k: v for k, v in before["bedrock"].items() if k != "lanes"
    }
    assert [(lane["region"], lane["model_id"], lane.get("auth")) for lane in data["bedrock"]["lanes"]] == [
        ("us-east-2", US_OPUS, None),
        ("us-east-2", f"global.{OPUS}", None),
        ("us-west-2", US_OPUS, "profile"),
        ("us-west-2", f"global.{OPUS}", "profile"),
        ("eu-west-1", f"eu.{OPUS}", "profile"),
    ]
    assert f"eu-west-1 global.{OPUS}: model_not_found" in text and "ap-south-1: listing failed" in text
    assert "us.anthropic.claude-opus-5" not in text.split(LANES_BEGIN)[1], "only the selected model's routes"

    # At most one model request per lane: the API-key attempts outside us-east-2 were refused at auth.
    answered = [c for c in runtime.calls if not (c[1] == "bearer" and c[0] != "us-east-2")]
    assert len(answered) == len({(r, m) for r, _, m in answered}) == 6
    assert ("us-east-2", "bearer", US_OPUS) in runtime.calls

    settings = load_settings()
    assert [lane.key for lane in settings.bedrock_lanes][:2] == [f"us-east-2/{US_OPUS}", f"us-east-2/global.{OPUS}"]
    assert len(lanes_for_model(settings, settings.bedrock_model_id)) == 5

    # Rewriting replaces the block instead of appending a second one.
    assert admin_cli.main(["models", "lanes", "--probe", "--write", "--regions", "us-east-2"]) == 0
    rewritten = config.read_text(encoding="utf-8")
    assert rewritten.count(LANES_BEGIN) == 1 and rewritten.startswith(preamble)
    assert len(tomllib.loads(rewritten)["bedrock"]["lanes"]) == 2

    # `models discover --write` regenerates [bedrock] but keeps the recorded lanes.
    selected = ModelCandidate(base_model_id=OPUS, lifecycle="ACTIVE", inference_types=[], invoke_id=US_OPUS)
    report = DiscoveryReport(
        region="us-east-2",
        profile=None,
        discovered_at=datetime(2026, 12, 18, tzinfo=UTC),
        candidates=[selected],
        selected=selected,
        selection_reason="test",
        fallback_model_ids=[],
    )
    write_inference_config(report, config)
    assert len(load_inference_defaults(config).lanes) == 2


def test_models_lanes_write_needs_probe_and_listing_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config, runtime = _cli_env(tmp_path, monkeypatch)
    original = config.read_text(encoding="utf-8")
    assert admin_cli.main(["models", "lanes", "--write", "--regions", "us-east-2"]) == 2
    assert admin_cli.main(["models", "lanes", "--regions", "us-east-2,eu-west-1"]) == 0
    assert "Listed: 4 candidate lane(s)" in capsys.readouterr().out
    assert runtime.calls == [] and config.read_text(encoding="utf-8") == original


def test_replace_lanes_block_removes_hand_written_lane_tables() -> None:
    text = textwrap.dedent(
        f"""
        # header comment
        [bedrock]
        model_id = "{US_OPUS}"  # keep me

        [[bedrock.lanes]]
        region = "old-region"
        model_id = "{US_OPUS}"

        [other]
        value = 1
        """
    ).lstrip()
    block = f'{LANES_BEGIN}: test ---\n[[bedrock.lanes]]\nregion = "us-west-2"\nmodel_id = "{US_OPUS}"\n# --- end Bedrock lanes ---\n'
    updated = replace_lanes_block(text, block)
    data = tomllib.loads(updated)
    assert data["other"] == {"value": 1} and data["bedrock"]["model_id"] == US_OPUS
    assert [lane["region"] for lane in data["bedrock"]["lanes"]] == ["us-west-2"]
    assert "# header comment" in updated and "# keep me" in updated and "old-region" not in updated
    assert replace_lanes_block(updated, block) == updated, "idempotent"
