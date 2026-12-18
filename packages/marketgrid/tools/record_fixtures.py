"""Record MarketGrid fixtures: real source payloads and real model outputs, in three passes.

    uv run python packages/marketgrid/tools/record_fixtures.py [--only STEM ...] [--skip-pass1]

Why three passes instead of ``scripts/record_fixtures.py``: MarketGrid examples share resources
(the Riverbit universe, Binance tickers, the Kalshi BTC ladder, ...). Recording examples one after
another lets a later example overwrite a shared fixture, so an earlier example's recorded model
outputs no longer match the data it replays. Here every example sees one consistent snapshot.

Pass 1 (sources, in-process): every example is stamped with one shared ``as_of`` and all examples
run concurrently against live sources with fixture recording on. Each (source, resource) is
fetched live once and reused by every example in the pass, so each fixture file is written once.
Only the model calls that decide *what to fetch* run here (request parsing, contract matching);
settlement extraction and the narrative are skipped because they run in pass 2 on final data.
Pass 2 (inference): each example, then each scenario overlay, re-runs on the recorded fixtures with
``--inference-mode auto --record-fixtures``; pass-1 model outputs are reused from the local cache and
new calls are recorded, so every recorded model output matches the fixtures it will replay against.
Pass 3 (outputs): fixture-mode replays regenerate ``examples/outputs`` (and ``outputs/scenarios``)
in a fresh runtime home, so ``compare_to: "last"`` resolves within the demo itself.

Scenario overlays (``fixtures/scenarios/<name>/sources``) are derived from pass-1 recordings and
labelled ``capture_method: synthetic`` with the reason; they are never presented as observations.

Glasser paid runs are enabled for pass 1 only (an equity example is the only caller) and stay
capped per run (USD 0.05) and in total (USD 0.25). Bedrock credentials come from the environment.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable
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


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def cli(args: list[str]) -> int:
    cmd = ["uv", "run", "marketgrid", *args]
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode  # noqa: S603


def examples(only: list[str]) -> list[Path]:
    files = sorted(p for p in REQUESTS.glob("*.json") if not p.stem.startswith("invalid"))
    return [p for p in files if not only or p.stem in only]


def stamp(files: list[Path], as_of: str) -> None:
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["as_of"] = as_of
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------------------------
# pass 1
# ----------------------------------------------------------------------------------------------
def pass1(files: list[Path]) -> None:
    sys.path.insert(0, str(PKG / "src"))
    from marketgrid.service import MarketGridService
    from snowbank_core.config import DataMode, InferenceMode, load_settings
    from snowbank_core.inference.engine import InferenceEngine
    from snowbank_core.sources import SourceGateway

    memo: dict[tuple[str, str], Any] = {}
    locks: dict[tuple[str, str], threading.Lock] = {}
    guard = threading.Lock()
    original_fetch: Callable[..., Any] = SourceGateway.fetch
    original_run: Callable[..., Any] = InferenceEngine.run

    def fetch_once(self: SourceGateway, source: str, resource: str, live: Any) -> Any:
        key = (source, resource)
        with guard:
            lock = locks.setdefault(key, threading.Lock())
        with lock:
            hit = memo.get(key)
            if hit is not None:
                self.reports.append(hit.report())
                return hit
            payload = original_fetch(self, source, resource, live)
            if payload.ok:
                memo[key] = payload
            return payload

    def run_selected(self: InferenceEngine, task: Any) -> Any:
        if task.name in SKIP_IN_PASS1:
            sha = task.input_sha256()
            key = self._cache_key(task, sha, self.settings.bedrock_model_id)
            return self._unavailable(task, sha, key, "skipped during the source-recording pass")
        return original_run(self, task)

    SourceGateway.fetch = fetch_once  # type: ignore[method-assign]
    InferenceEngine.run = run_selected  # type: ignore[method-assign]
    os.environ.update(GLASSER_ENV)
    try:
        settings = load_settings(
            data_mode=DataMode.LIVE, inference_mode=InferenceMode.LIVE, record_fixtures=True, home=RECORD_HOME
        )
        service = MarketGridService(settings)

        def one(path: Path) -> str:
            try:
                response = service.run(path.read_text(encoding="utf-8"))
            except Exception as exc:  # report and continue with the other examples
                return f"{path.stem}: FAILED {type(exc).__name__}: {exc}"
            calls = response.metadata.inference.calls if response.metadata.inference else []
            used = ", ".join(f"{c.task.split('.')[-1]}={c.source.value}" for c in calls)
            return f"{path.stem}: status={response.status.value} inference[{used}]"

        with ThreadPoolExecutor(max_workers=len(files) or 1) as pool:
            for line in pool.map(one, files):
                log(f"pass 1 {line}")
    finally:
        SourceGateway.fetch = original_fetch  # type: ignore[method-assign]
        InferenceEngine.run = original_run  # type: ignore[method-assign]
        for name in GLASSER_ENV:
            os.environ.pop(name, None)
    log(f"pass 1 recorded {len(memo)} source resources")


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
    common = ["--home", str(RECORD_HOME), "--data-mode", "fixture", "--inference-mode", "auto", "--record-fixtures"]
    for path in files:
        code = cli([*common, "run", "--request", str(path), "--format", "none"])
        log(f"pass 2 {path.stem}: exit {code}")
    if not scenarios:
        return
    for overlay in scenario_overlays():
        request = REQUESTS / f"{SCENARIO_REQUEST}.json"
        code = cli(
            [
                *common,
                "--fixture-overlay",
                str(overlay / "sources"),
                "run",
                "--request",
                str(request),
                "--format",
                "none",
            ]
        )
        log(f"pass 2 scenario {overlay.name}: exit {code}")


def pass3(only: list[str], scenarios: bool) -> None:
    home = Path(tempfile.mkdtemp(prefix="marketgrid-regen-"))
    try:
        args = [
            "--home",
            str(home),
            "--data-mode",
            "fixture",
            "--inference-mode",
            "fixture",
            "demo",
            "--out",
            str(OUTPUTS),
        ]
        for stem in only:
            args += ["--only", stem]
        cli(args)
        if not scenarios:
            return
        out = OUTPUTS / "scenarios"
        out.mkdir(parents=True, exist_ok=True)
        request = REQUESTS / f"{SCENARIO_REQUEST}.json"
        for overlay in scenario_overlays():
            fmt = ["--format", "both", "--out", str(out), "--request-id", f"scenario-{overlay.name}"]
            cli(
                [
                    "--home",
                    str(home),
                    "--data-mode",
                    "fixture",
                    "--inference-mode",
                    "fixture",
                    "--fixture-overlay",
                    str(overlay / "sources"),
                    "run",
                    "--request",
                    str(request),
                    *fmt,
                ]
            )
            for ext in ("json", "md"):
                produced = out / f"scenario-{overlay.name}.{ext}"
                if produced.exists():
                    produced.replace(out / f"{overlay.name}.{ext}")
            log(f"pass 3 scenario {overlay.name}: written")
    finally:
        shutil.rmtree(home, ignore_errors=True)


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
            # Stamped slightly ahead so every pass-1 fetch lands within the freshness skew window of as_of.
            as_of = (datetime.now(UTC) + timedelta(seconds=45)).replace(microsecond=0)
            stamp(files, as_of.isoformat().replace("+00:00", "Z"))
            log(f"recording {len(files)} examples at as_of {as_of.isoformat()}")
            pass1(files)
            if with_scenarios:
                build_scenarios()
        pass2(files, with_scenarios)
    pass3(args.only, with_scenarios)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
