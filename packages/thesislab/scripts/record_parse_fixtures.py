"""Record real Claude outputs for the chat parse task (``thesislab.parse_request``).

Each message in ``examples/chat/parse_messages.json`` is parsed once, live, with the clock pinned to the file's
``as_of``, and the validated model output is written to ``fixtures/inference/thesislab.parse_request/``. Tests replay
these outputs offline (inference fixtures are keyed by the exact task input, which includes ``as_of``).

Source data stays in fixture mode, so no source fixture is touched. Calls are sequential with a pause between them
(the Bedrock account allows about 5 Opus requests per minute per region and is shared).

Usage (from the repository root):
    uv run python packages/thesislab/scripts/record_parse_fixtures.py [--only KEY ...] [--pause 15]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from snowbank_core.config import DataMode, InferenceMode, load_settings
from snowbank_core.errors import RequestValidationError
from snowbank_core.timeutil import FixedClock
from thesislab.service import ThesisLabService

PKG = Path(__file__).resolve().parents[1]
MESSAGES = PKG / "examples" / "chat" / "parse_messages.json"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--pause", type=float, default=15.0, help="seconds between live calls")
    args = parser.parse_args()
    spec = json.loads(MESSAGES.read_text(encoding="utf-8"))
    clock = FixedClock(datetime.fromisoformat(spec["as_of"].replace("Z", "+00:00")))
    settings = load_settings(data_mode=DataMode.FIXTURE, inference_mode=InferenceMode.LIVE, record_fixtures=True)
    service = ThesisLabService(settings, clock=clock, audit=False)
    items = [(k, v) for k, v in spec["messages"].items() if not args.only or k in args.only]
    for n, (key, message) in enumerate(items):
        if n:
            time.sleep(args.pause)
        try:
            draft = service.draft_from_text(message)
            print(f"{key}: draft with keys {sorted(draft)}", file=sys.stderr)
        except RequestValidationError as exc:
            print(f"{key}: {exc.issues[0].code}: {exc.issues[0].problem}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
