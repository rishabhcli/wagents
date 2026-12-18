"""Two-pass fixture recording for ThesisLab.

Examples share source resources (central-bank feeds, Binance candles, Kalshi books), so recording
them one after another live would let a later example overwrite data that an earlier example's
model outputs were recorded against. This recorder therefore:

1. stamps ``as_of`` on every example and records all *source* payloads live (inference off);
2. replays those source fixtures and records the *real model outputs* (live Bedrock calls) against
   exactly that data;
3. regenerates ``examples/outputs`` fully offline (fixture data + fixture inference).

Usage (from the repository root):
    uv run python packages/thesislab/scripts/record_fixtures.py [--only STEM ...] [--glasser STEM ...]
        [--passes 1,2,3] [--keep-inference-cache]

``--glasser STEM`` enables paid Glasser runs (capped, budget-limited) for that example only.
``--passes`` selects passes; ``g`` records only the Glasser resources of the ``--glasser`` examples (no other
source is touched, so fixtures shared with other examples stay as they are). Skipping pass 1 keeps every
example's ``as_of``, because recorded model outputs are keyed by inputs that include it.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
ROOT = PKG.parents[1]


def run(args: list[str], env: dict[str, str] | None = None, timeout: int = 900) -> int:
    print("$ " + " ".join(args), file=sys.stderr, flush=True)
    try:
        return subprocess.run(args, cwd=ROOT, env=env, check=False, timeout=timeout).returncode  # noqa: S603
    except subprocess.TimeoutExpired:
        print(f"!! timed out after {timeout}s", file=sys.stderr, flush=True)
        return 124


def record_glasser(stems: list[str]) -> None:
    """Record only the Glasser news resources of the given examples (paid; capped and budget-limited)."""
    from snowbank_core.config import DataMode, load_settings
    from thesislab.adapters.glasser import glasser_news
    from thesislab.service import ThesisLabService

    os.environ["SNOWBANK_GLASSER_ALLOW_RUNS"] = "1"
    svc = ThesisLabService(load_settings(data_mode=DataMode.LIVE, record_fixtures=True))
    for stem in stems:
        data = json.loads((PKG / "examples" / "requests" / f"{stem}.json").read_text(encoding="utf-8"))
        for query in data.get("sources", {}).get("glasser_queries", []):
            ctx = svc.new_context(None)
            try:
                docs, payload = glasser_news(ctx, query)
                print(
                    f"glasser {stem}: {payload.status} {len(docs)} document(s) {payload.error or ''}", file=sys.stderr
                )
            finally:
                ctx.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--glasser", action="append", default=[], help="example stems allowed to run paid Glasser")
    parser.add_argument("--keep-as-of", action="store_true")
    parser.add_argument("--passes", default="1,2,3", help="comma-separated subset of 1,2,3 and g")
    parser.add_argument("--keep-inference-cache", action="store_true", help="do not clear the local inference cache")
    args = parser.parse_args()
    passes = {x.strip() for x in args.passes.split(",") if x.strip()}
    files = sorted((PKG / "examples" / "requests").glob("*.json"))
    files = [f for f in files if not f.stem.startswith("invalid")]
    if args.only:
        files = [f for f in files if f.stem in set(args.only)]
    stamp = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    if "1" in passes and not args.keep_as_of:
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            data["as_of"] = stamp
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    base = ["uv", "run", "thesislab"]
    if "1" in passes:  # pass 1: sources
        for path in files:
            env = dict(os.environ)
            if path.stem in args.glasser:
                env["SNOWBANK_GLASSER_ALLOW_RUNS"] = "1"
            run(
                [
                    *base,
                    "--data-mode",
                    "live",
                    "--inference-mode",
                    "off",
                    "--record-fixtures",
                    "run",
                    "--request",
                    str(path),
                    "--format",
                    "none",
                ],
                env,
            )
    if "g" in passes:
        record_glasser([f.stem for f in files if f.stem in args.glasser])
    if "2" in passes:
        # pass 2: real model outputs against the recorded sources. Clearing the local inference cache makes the
        # first occurrence of every input a live, recorded call; identical inputs in later examples are served
        # from this session's cache, which was recorded when first produced.
        home = Path(os.environ.get("SNOWBANK_HOME") or ROOT / ".snowbank")
        if not args.keep_inference_cache:
            shutil.rmtree(home / "cache" / "inference", ignore_errors=True)
        for path in files:
            run(
                [
                    *base,
                    "--data-mode",
                    "fixture",
                    "--inference-mode",
                    "auto",
                    "--record-fixtures",
                    "run",
                    "--request",
                    str(path),
                    "--format",
                    "none",
                ]
            )
    if "3" in passes:  # pass 3: offline regeneration of every example
        out = str(PKG / "examples" / "outputs")
        return run([*base, "--data-mode", "fixture", "--inference-mode", "fixture", "demo", "--out", out])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
