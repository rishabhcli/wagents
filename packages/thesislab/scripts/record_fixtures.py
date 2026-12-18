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

``--glasser STEM`` enables paid Glasser runs (capped, budget-limited) for that example only.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
ROOT = PKG.parents[1]


def run(args: list[str], env: dict[str, str] | None = None) -> int:
    print("$ " + " ".join(args), file=sys.stderr)
    return subprocess.run(args, cwd=ROOT, env=env, check=False).returncode  # noqa: S603


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--glasser", action="append", default=[], help="example stems allowed to run paid Glasser")
    parser.add_argument("--keep-as-of", action="store_true")
    args = parser.parse_args()
    files = sorted((PKG / "examples" / "requests").glob("*.json"))
    files = [f for f in files if not f.stem.startswith("invalid")]
    if args.only:
        files = [f for f in files if f.stem in set(args.only)]
    stamp = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not args.keep_as_of:
            data["as_of"] = stamp
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    base = ["uv", "run", "thesislab"]
    for path in files:  # pass 1: sources
        env = dict(os.environ)
        if path.stem in args.glasser:
            env["SNOWBANK_GLASSER_ALLOW_RUNS"] = "1"
        run([*base, "--data-mode", "live", "--inference-mode", "off", "--record-fixtures",
             "run", "--request", str(path), "--format", "none"], env)
    for path in files:  # pass 2: real model outputs against the recorded sources
        run([*base, "--data-mode", "fixture", "--inference-mode", "live", "--record-fixtures",
             "run", "--request", str(path), "--format", "none"])
    cmd = [*base, "--data-mode", "fixture", "--inference-mode", "fixture", "demo", "--out", str(PKG / "examples" / "outputs")]
    return run(cmd)  # pass 3: offline regeneration


if __name__ == "__main__":
    raise SystemExit(main())
