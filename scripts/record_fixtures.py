"""Record live source payloads and real model outputs as fixtures for one product.

Usage:
    uv run python scripts/record_fixtures.py marketgrid [--only STEM ...] [--keep-as-of]

For each example request (except invalid_*.json) this stamps ``as_of`` with the current time,
runs the product live with --record-fixtures (sources and inference), then regenerates
examples/outputs in fixture mode so the committed outputs replay deterministically.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("product", choices=["marketgrid", "thesislab", "positionforge"])
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--keep-as-of", action="store_true", help="do not restamp as_of")
    args = parser.parse_args()
    pkg = ROOT / "packages" / args.product
    files = sorted((pkg / "examples" / "requests").glob("*.json"))
    files = [f for f in files if not f.stem.startswith("invalid")]
    if args.only:
        files = [f for f in files if f.stem in set(args.only)]
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not args.keep_as_of:
            data["as_of"] = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"== recording {args.product}/{path.name} (as_of {data.get('as_of')})", file=sys.stderr)
        cmd = [
            "uv",
            "run",
            args.product,
            "--data-mode",
            "live",
            "--inference-mode",
            "live",
            "--record-fixtures",
            "run",
            "--request",
            str(path),
            "--format",
            "none",
        ]
        result = subprocess.run(cmd, cwd=ROOT, check=False)  # noqa: S603
        if result.returncode not in (0, 3):
            print(f"   recording returned {result.returncode}", file=sys.stderr)
    out = pkg / "examples" / "outputs"
    cmd = [
        "uv",
        "run",
        args.product,
        "--data-mode",
        "fixture",
        "--inference-mode",
        "fixture",
        "demo",
        "--out",
        str(out),
    ]
    for stem in args.only:
        cmd += ["--only", stem]
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode  # noqa: S603


if __name__ == "__main__":
    raise SystemExit(main())
