"""Record MarketGrid fixtures: real source payloads and real model outputs, in three passes.

    uv run python packages/marketgrid/tools/record_fixtures.py [--only STEM ...] [--skip-pass1] [--outputs-only]

Why not ``scripts/record_fixtures.py``: MarketGrid examples share resources (the Riverbit universe,
Binance tickers, the Kalshi BTC ladder, ...). Recording examples one after another lets a later
example overwrite a shared fixture, so an earlier example's recorded model outputs stop matching
the data it replays. Here every example sees one consistent snapshot.

Pass 1 (sources). All examples are stamped with one ``as_of`` a little in the future. Stage A parses
every request with the model, one call at a time (parsing depends only on the request and as_of).
Stage B starts shortly before as_of and runs all examples concurrently against live sources with
recording on; each (source, resource) is fetched once and shared by every example, so each fixture
file is written once and every fetch lands within seconds of as_of. Contract matching runs here
because it decides what to fetch; settlement extraction and the narrative are skipped.
Pass 2 (inference). Each example, then each scenario overlay, re-runs on the recorded fixtures with
inference mode ``auto`` and recording on: pass-1 outputs come from the local cache, new calls are
recorded, so every recorded model output matches the fixtures it will replay against.
Pass 3 (outputs). Fixture-mode replays regenerate ``examples/outputs`` (and ``outputs/scenarios``)
in a fresh runtime home, so ``compare_to: "last"`` resolves within the demo itself.

Model calls are serialised and retried with back-off when Bedrock rate-limits. Scenario overlays
(``fixtures/scenarios/<name>/sources``) are derived from pass-1 recordings and labelled
``capture_method: synthetic`` with the reason. Glasser paid runs are enabled for stage B only (an
equity example is the only caller), capped at USD 0.05 per run and USD 0.25 in total.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

PKG = Path(__file__).resolve().parents[1]
ROOT = PKG.parents[1]
REQUESTS = PKG / "examples" / "requests"
OUTPUTS = PKG / "examples" / "outputs"
SOURCES = PKG / "fixtures" / "sources"
SCENARIOS = PKG / "fixtures" / "scenarios"
RECORD_HOME = ROOT / ".snowbank" / "recording-marketgrid"
SCENARIO_REQUEST = "01_btc_stage_demo"
SKIP_IN_PASS1 = {"marketgrid.extract_settlement", "marketgrid.narrative"}
GLASSER_ENV = {
    "SNOWBANK_GLASSER_ALLOW_RUNS": "1",
    "SNOWBANK_GLASSER_MAX_CHARGE_USD": "0.05",
    "SNOWBANK_GLASSER_BUDGET_USD": "0.25",
}
LEAD_SECONDS = 120  # as_of is stamped this far ahead; stage B starts 15 s before it

sys.path.insert(0, str(PKG / "src"))


def log(message: str) -> None:
    print(f"[{datetime.now(UTC):%H:%M:%S}] {message}", file=sys.stderr, flush=True)


def examples(only: list[str]) -> list[Path]:
    files = sorted(p for p in REQUESTS.glob("*.json") if not p.stem.startswith("invalid"))
    return [p for p in files if not only or p.stem in only]


def stamp(files: list[Path], as_of: str) -> None:
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["as_of"] = as_of
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def service_for(**overrides: Any) -> Any:
    from marketgrid.service import MarketGridService
    from snowbank_core.config import load_settings

    return MarketGridService(load_settings(home=RECORD_HOME, record_fixtures=True, **overrides))


@contextlib.contextmanager
def patched_engine(skip: set[str], concurrency: int) -> Iterator[None]:
    """Serialise model calls, retry on rate limits, optionally skip some tasks."""
    from snowbank_core.inference.engine import InferenceEngine
    from snowbank_core.schemas import InferenceSource

    original: Callable[..., Any] = InferenceEngine.run
    gate = threading.Semaphore(concurrency)

    def run(self: InferenceEngine, task: Any) -> Any:
        if task.name in skip:
            sha = task.input_sha256()
            key = self._cache_key(task, sha, self.settings.bedrock_model_id)
            return self._unavailable(task, sha, key, "skipped during the source-recording pass")
        result: Any = None
        for attempt in range(1, 7):
            with gate:
                result = original(self, task)
            record = result.record
            # The engine records fixtures on live calls only; a recording run must also keep outputs it reused
            # from the local cache (they are the same real model outputs).
            if (
                record.source is InferenceSource.CACHED
                and self.settings.record_fixtures
                and self.fixtures is not None
                and self.fixtures.load(task.name, record.input_sha256) is None
                and (entry := self.cache.get(record.cache_key or "")) is not None
            ):
                self.fixtures.save(entry)
            if record.source is not InferenceSource.UNAVAILABLE or "rate_limited" not in (record.error or ""):
                return result
            if attempt < 6:
                with contextlib.suppress(ValueError):
                    self.calls.remove(record)
                log(f"  rate limited on {task.name}; retry {attempt} in {20 * attempt}s")
                time.sleep(20 * attempt)
        return result

    InferenceEngine.run = run  # type: ignore[method-assign]
    try:
        yield
    finally:
        InferenceEngine.run = original  # type: ignore[method-assign]


@contextlib.contextmanager
def shared_snapshot() -> Iterator[dict[tuple[str, str], Any]]:
    """Fetch each (source, resource) live once and hand the same payload to every example."""
    from snowbank_core.sources import SourceGateway

    memo: dict[tuple[str, str], Any] = {}
    locks: dict[tuple[str, str], threading.Lock] = {}
    guard = threading.Lock()
    original: Callable[..., Any] = SourceGateway.fetch

    def fetch(self: SourceGateway, source: str, resource: str, live: Any) -> Any:
        key = (source, resource)
        with guard:
            lock = locks.setdefault(key, threading.Lock())
        with lock:
            hit = memo.get(key)
            if hit is not None:
                self.reports.append(hit.report())
                return hit
            payload = original(self, source, resource, live)
            if payload.ok:
                memo[key] = payload
            return payload

    SourceGateway.fetch = fetch  # type: ignore[method-assign]
    try:
        yield memo
    finally:
        SourceGateway.fetch = original  # type: ignore[method-assign]


def summary(response: Any) -> str:
    calls = response.metadata.inference.calls
    used = ", ".join(f"{c.task.split('.')[-1]}={c.source.value}" for c in calls)
    return f"status={response.status.value} inference[{used}]"


# ----------------------------------------------------------------------------------------------
# pass 1
# ----------------------------------------------------------------------------------------------
def pass1(files: list[Path], as_of: datetime) -> None:
    from marketgrid.pipeline import Pipeline
    from snowbank_core.config import DataMode, InferenceMode

    with patched_engine(set(), concurrency=1):
        service = service_for(data_mode=DataMode.LIVE, inference_mode=InferenceMode.AUTO)
        for path in files:
            request = service.parse_request(path.read_text(encoding="utf-8"))
            ctx = service.new_context()
            try:
                intent = Pipeline(request, ctx, None, "")._intent()
            finally:
                ctx.close()
            log(f"pass 1 stage A {path.stem}: parsed_by={intent.parsed_by}")

    wait = (as_of - timedelta(seconds=15) - datetime.now(UTC)).total_seconds()
    if wait > 0:
        log(f"pass 1 waiting {wait:.0f}s so fetches land at as_of")
        time.sleep(wait)
    elif wait < -60:
        log(f"pass 1 WARNING: stage A overran as_of by {-wait - 15:.0f}s; source timestamps may lead as_of")

    os.environ.update(GLASSER_ENV)
    try:
        with patched_engine(SKIP_IN_PASS1, concurrency=2), shared_snapshot() as memo:
            service = service_for(data_mode=DataMode.LIVE, inference_mode=InferenceMode.AUTO)

            def one(path: Path) -> str:
                try:
                    return f"{path.stem}: {summary(service.run(path.read_text(encoding='utf-8')))}"
                except Exception as exc:  # report and continue with the other examples
                    return f"{path.stem}: FAILED {type(exc).__name__}: {exc}"

            with ThreadPoolExecutor(max_workers=max(1, len(files))) as pool:
                for line in pool.map(one, files):
                    log(f"pass 1 stage B {line}")
            log(f"pass 1 recorded {len(memo)} source resources")
    finally:
        for name in GLASSER_ENV:
            os.environ.pop(name, None)


# ----------------------------------------------------------------------------------------------
# scenario overlays (synthetic, derived from real recordings)
# ----------------------------------------------------------------------------------------------
def _derive(src: Path, dst_root: Path, hours: float, reason: str, mutate: Callable[[Any], Any]) -> None:
    record = json.loads(src.read_text(encoding="utf-8"))
    captured = datetime.fromisoformat(record["captured_at"].replace("Z", "+00:00")) - timedelta(hours=hours)
    record["captured_at"] = captured.isoformat()
    record["capture_method"] = "synthetic"
    record["synthetic_reason"] = reason
    record["data"] = mutate(record["data"])
    record.pop("content_sha256", None)
    dst = dst_root / "sources" / src.parent.name / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def build_scenarios() -> None:
    shift_ms = 2 * 3600 * 1000

    def age_binance(data: Any) -> Any:
        if isinstance(data, dict):
            return {
                k: (int(v) - shift_ms if k in ("openTime", "closeTime") and v is not None else v)
                for k, v in data.items()
            }
        if isinstance(data, list):
            return [
                [r[0] - shift_ms, *r[1:6], r[6] - shift_ms, *r[7:]] if isinstance(r, list) and len(r) > 6 else r
                for r in data
            ]
        return data

    stale = SCENARIOS / "stale-binance"
    shutil.rmtree(stale, ignore_errors=True)
    for src in sorted((SOURCES / "binance").glob("*.json")):
        _derive(
            src,
            stale,
            2.0,
            "scenario 'stale-binance': a real Binance recording re-dated two hours earlier to demonstrate "
            "stale-feed handling; it is not an observation of the market at that time",
            age_binance,
        )

    def lift_okx(data: Any) -> Any:
        rows = data.get("data") if isinstance(data, dict) else None
        if isinstance(rows, list):
            for row in rows:
                for key in ("markPx", "last", "bidPx", "askPx", "open24h"):
                    if isinstance(row, dict) and row.get(key) not in (None, ""):
                        row[key] = f"{float(row[key]) * 1.02:.2f}"
        return data

    conflict = SCENARIOS / "conflict-okx"
    shutil.rmtree(conflict, ignore_errors=True)
    for src in sorted((SOURCES / "okx").glob("*.json")):
        if "ticker" in src.name or "mark" in src.name:
            _derive(
                src,
                conflict,
                0.0,
                "scenario 'conflict-okx': a real OKX swap recording with prices raised 2% to demonstrate "
                "conflicting-feed detection; it is not an observation of the market",
                lift_okx,
            )
    log(f"scenarios: {', '.join(p.name for p in scenario_overlays())}")


def scenario_overlays() -> list[Path]:
    return sorted(p for p in SCENARIOS.iterdir() if p.is_dir()) if SCENARIOS.is_dir() else []


# ----------------------------------------------------------------------------------------------
# pass 2 and pass 3
# ----------------------------------------------------------------------------------------------
def pass2(files: list[Path], scenarios: bool) -> None:
    from snowbank_core.config import DataMode, InferenceMode

    with patched_engine(set(), concurrency=1):
        service = service_for(data_mode=DataMode.FIXTURE, inference_mode=InferenceMode.AUTO)
        for path in files:
            log(f"pass 2 {path.stem}: {summary(service.run(path.read_text(encoding='utf-8')))}")
        if not scenarios:
            return
        text = (REQUESTS / f"{SCENARIO_REQUEST}.json").read_text(encoding="utf-8")
        for overlay in scenario_overlays():
            scenario = service_for(
                data_mode=DataMode.FIXTURE,
                inference_mode=InferenceMode.AUTO,
                fixture_overlays=(overlay / "sources",),
            )
            log(f"pass 2 scenario {overlay.name}: {summary(scenario.run(text))}")


def cli(args: list[str]) -> int:
    cmd = ["uv", "run", "marketgrid", *args]
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode  # noqa: S603


def pass3(only: list[str], scenarios: bool) -> None:
    home = Path(tempfile.mkdtemp(prefix="marketgrid-regen-"))
    fixture = ["--home", str(home), "--data-mode", "fixture", "--inference-mode", "fixture"]
    try:
        args = [*fixture, "demo", "--out", str(OUTPUTS)]
        for stem in only:
            args += ["--only", stem]
        cli(args)
        if not scenarios:
            return
        out = OUTPUTS / "scenarios"
        out.mkdir(parents=True, exist_ok=True)
        request = REQUESTS / f"{SCENARIO_REQUEST}.json"
        for overlay in scenario_overlays():
            rid = f"scenario-{overlay.name}"
            cli(
                [
                    *fixture,
                    "--fixture-overlay",
                    str(overlay / "sources"),
                    "run",
                    "--request",
                    str(request),
                    "--format",
                    "both",
                    "--out",
                    str(out),
                    "--request-id",
                    rid,
                ]
            )
            for ext in ("json", "md"):
                produced = out / f"{rid}.{ext}"
                if produced.exists():
                    produced.replace(out / f"{overlay.name}.{ext}")
            log(f"pass 3 scenario {overlay.name}: written")
    finally:
        shutil.rmtree(home, ignore_errors=True)


def prune() -> None:
    """Delete recorded fixtures that no regenerated output replays (left over from earlier recordings)."""
    used_inference: set[tuple[str, str]] = set()
    used_sources: set[str] = set()
    for path in OUTPUTS.rglob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        for call in data.get("metadata", {}).get("inference", {}).get("calls", []):
            if call.get("input_sha256"):
                used_inference.add((call["task"], call["input_sha256"][:24]))
        used_sources.update(s["fixture_id"] for s in data.get("sources", []) if s.get("fixture_id"))
    removed = 0
    for f in sorted((PKG / "fixtures" / "inference").glob("*/*.json")):
        if (f.parent.name, f.stem) not in used_inference:
            f.unlink()
            removed += 1
    for f in sorted(SOURCES.glob("*/*.json")):
        if f"{f.parent.name}/{f.name}" not in used_sources:
            f.unlink()
            removed += 1
    log(f"pruned {removed} fixture file(s) that no output replays")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", action="append", default=[], help="example stem(s); default all")
    parser.add_argument("--skip-pass1", action="store_true", help="reuse the recorded source fixtures")
    parser.add_argument("--outputs-only", action="store_true", help="only regenerate outputs (pass 3)")
    args = parser.parse_args()
    files = examples(args.only)
    with_scenarios = not args.only or SCENARIO_REQUEST in args.only
    if not args.outputs_only:
        if not args.skip_pass1:
            as_of = (datetime.now(UTC) + timedelta(seconds=LEAD_SECONDS)).replace(microsecond=0)
            stamp(files, as_of.isoformat().replace("+00:00", "Z"))
            log(f"recording {len(files)} examples at as_of {as_of.isoformat()}")
            pass1(files, as_of)
            if with_scenarios:
                build_scenarios()
        pass2(files, with_scenarios)
    pass3(args.only, with_scenarios)
    if not args.only:
        prune()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
