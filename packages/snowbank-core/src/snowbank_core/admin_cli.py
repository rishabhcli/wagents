"""``snowbank`` admin CLI: model discovery, configuration, secrets status, audit and agents."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from snowbank_core.agent import address_book_path, read_address_book
from snowbank_core.audit import AuditLog
from snowbank_core.config import find_repo_root, load_settings
from snowbank_core.errors import SnowbankError

KNOWN_SECRETS = [
    "AWS_BEARER_TOKEN_BEDROCK",
    "FRED_API_KEY",
    "EIA_API_KEY",
    "BEA_API_KEY",
    "BLS_API_KEY",
    "NOAA_CDO_TOKEN",
    "SEMANTIC_SCHOLAR_API_KEY",
    "GLASSER_API_KEY",
    "AGENTVERSE_API_KEY",
    "EX1024_TESTNET_API_KEY",
    "EX1024_TESTNET_API_SECRET",
    "ETH_RPC_URL",
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="snowbank", description="Snowbank administration")
    sub = parser.add_subparsers(dest="command", required=True)

    p_models = sub.add_parser("models", help="Bedrock model discovery")
    msub = p_models.add_subparsers(dest="action", required=True)
    p_disc = msub.add_parser("discover", help="list Claude models visible to this account/region")
    p_disc.add_argument("--probe", action="store_true", help="send a tiny live request to confirm access")
    p_disc.add_argument("--write", action="store_true", help="write the selection to config/inference.toml")
    p_disc.add_argument("--json", action="store_true")

    sub.add_parser("config", help="show non-secret configuration")
    sub.add_parser("secrets", help="show which optional secrets are configured (names only)")

    p_audit = sub.add_parser("audit", help="inspect audit records")
    p_audit.add_argument("product")
    p_audit.add_argument("request_id", nargs="?")
    p_audit.add_argument("--limit", type=int, default=20)

    sub.add_parser("agents", help="show the local agent address book")

    args = parser.parse_args(argv)
    try:
        settings = load_settings()
    except SnowbankError as exc:
        print(f"configuration error: {exc.message}", file=sys.stderr)
        return 1

    if args.command == "models":
        from snowbank_core.inference.discovery import discover_bedrock_models, write_inference_config

        try:
            report = discover_bedrock_models(settings, probe=args.probe)
        except SnowbankError as exc:
            print(f"discovery failed: {exc.message}", file=sys.stderr)
            return 1
        except Exception as exc:  # boto3 credential/network problems
            print(f"discovery failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(report.model_dump_json(indent=2))
        else:
            print(f"Region {report.region} · profile {report.profile or '(default chain)'}")
            for c in report.candidates:
                probe = "" if c.probe_ok is None else (" probe=ok" if c.probe_ok else f" probe=FAILED {c.probe_error}")
                print(f"  {c.base_model_id:45} {c.lifecycle:8} invoke={c.invoke_id}{probe}")
            chosen = report.selected.invoke_id if report.selected else None
            print(f"Selected: {chosen}\nReason: {report.selection_reason}")
        if args.write:
            root = find_repo_root() or Path.cwd()
            path = root / "config" / "inference.toml"
            write_inference_config(report, path)
            print(f"wrote {path}", file=sys.stderr)
        return 0

    if args.command == "config":
        data = settings.model_dump(mode="json")
        data["env_files"] = [str(p) for p in settings.env_files]
        data["fingerprint"] = settings.fingerprint()
        print(json.dumps(data, indent=2))
        return 0

    if args.command == "secrets":
        for name, present in settings.configured_secret_names(KNOWN_SECRETS).items():
            print(f"  {name:28} {'configured' if present else 'not set'}")
        return 0

    if args.command == "audit":
        log = AuditLog(settings, args.product)
        if args.request_id:
            record = log.load(args.request_id)
            if record is None:
                print("not found", file=sys.stderr)
                return 1
            print(json.dumps(record, indent=2))
        else:
            for entry in log.recent(args.limit):
                print(f"{entry['recorded_at']}  {entry['request_id']}  {entry['status']}")
        return 0

    if args.command == "agents":
        book = read_address_book(settings)
        print(f"address book: {address_book_path(settings)}")
        for name, entry in sorted(book.items()):
            print(f"  {name:22} {entry['address']}  {entry['endpoint']}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
