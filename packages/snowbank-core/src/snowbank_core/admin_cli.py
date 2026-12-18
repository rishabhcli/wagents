"""``snowbank`` admin CLI: model and lane discovery, configuration, secrets status, audit and agents."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from snowbank_core.agent import address_book_path, read_address_book
from snowbank_core.audit import AuditLog
from snowbank_core.config import Settings, find_repo_root, inference_config_path, load_settings
from snowbank_core.errors import SnowbankError

if TYPE_CHECKING:
    import httpx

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


def main(argv: list[str] | None = None, *, transport: httpx.BaseTransport | None = None) -> int:
    """Entry point. ``transport`` replaces the HTTP transport of the Agentverse commands (tests)."""
    parser = argparse.ArgumentParser(prog="snowbank", description="Snowbank administration")
    sub = parser.add_subparsers(dest="command", required=True)

    p_models = sub.add_parser("models", help="Bedrock model discovery")
    msub = p_models.add_subparsers(dest="action", required=True)
    p_disc = msub.add_parser("discover", help="list Claude models visible to this account/region")
    p_disc.add_argument("--probe", action="store_true", help="send a tiny live request to confirm access")
    p_disc.add_argument("--write", action="store_true", help="write the selection to config/inference.toml")
    p_disc.add_argument("--json", action="store_true")
    p_lanes = msub.add_parser(
        "lanes",
        help="find region/inference-profile lanes for the selected model (spreads per-region rate limits)",
    )
    p_lanes.add_argument(
        "--probe",
        action="store_true",
        help="send one 16-token request per lane, sequentially, and keep those that answer",
    )
    p_lanes.add_argument(
        "--write", action="store_true", help="record the lanes that answered in config/inference.toml (needs --probe)"
    )
    p_lanes.add_argument("--regions", help="comma-separated regions to check (default: every default-enabled region)")
    p_lanes.add_argument("--model", help="base model id (default: the configured model without its profile prefix)")
    p_lanes.add_argument("--json", action="store_true")

    sub.add_parser("config", help="show non-secret configuration")
    sub.add_parser("secrets", help="show which optional secrets are configured (names only)")

    p_audit = sub.add_parser("audit", help="inspect audit records")
    p_audit.add_argument("product")
    p_audit.add_argument("request_id", nargs="?")
    p_audit.add_argument("--limit", type=int, default=20)

    p_agents = sub.add_parser("agents", help="local address book; Agentverse connect/profile/addresses")
    asub = p_agents.add_subparsers(dest="action")
    p_conn = asub.add_parser("connect", help="connect running mailbox agents to Agentverse (POST /connect)")
    p_prof = asub.add_parser("profile", help="push starter prompts, README and metadata to Agentverse")
    for p in (p_conn, p_prof):
        p.add_argument("--product", action="append", default=[], help="only this product (repeatable)")
        p.add_argument(
            "--key-env",
            default="AGENTVERSE_API_KEY",
            help="name of the secret holding a write-capable Agentverse API key (value is never printed)",
        )
    p_addr = asub.add_parser("addresses", help="names, addresses and Agentverse profile links")
    p_addr.add_argument(
        "--write", action="store_true", help="write addresses into config/agents.toml (mailbox host or --set)"
    )
    p_addr.add_argument(
        "--set", action="append", default=[], metavar="PRODUCT=ADDRESS", help="record an address from another host"
    )
    p_addr.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        settings = load_settings()
    except SnowbankError as exc:
        print(f"configuration error: {exc.message}", file=sys.stderr)
        return 1

    if args.command == "models" and args.action == "lanes":
        return _models_lanes(args, settings)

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
            path = _inference_config_target()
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
        if args.action is None:
            book = read_address_book(settings)
            print(f"address book: {address_book_path(settings)}")
            for name, entry in sorted(book.items()):
                print(f"  {name:22} {entry['address']}  {entry['endpoint']}")
            return 0
        try:
            return _agents_command(settings, args, transport)
        except SnowbankError as exc:
            print(f"agents {args.action} failed: {exc.message}", file=sys.stderr)
            return 1
    return 1


def _inference_config_target() -> Path:
    return inference_config_path() or (find_repo_root() or Path.cwd()) / "config" / "inference.toml"


def _models_lanes(args: argparse.Namespace, settings: Settings) -> int:
    from snowbank_core.inference.discovery import discover_lanes, write_lanes_config
    from snowbank_core.inference.lanes import lanes_for_model

    if args.write and not args.probe:
        print("--write needs --probe: only lanes that answer are recorded", file=sys.stderr)
        return 2
    for noisy in ("httpx", "httpx2", "botocore", "urllib3"):  # one INFO line per probe request otherwise
        logging.getLogger(noisy).setLevel(logging.WARNING)
    regions = [r.strip() for r in args.regions.split(",") if r.strip()] if args.regions else None
    try:
        report = discover_lanes(settings, base_model_id=args.model, regions=regions, probe=args.probe)
    except SnowbankError as exc:
        print(f"lane discovery failed: {exc.message}", file=sys.stderr)
        return 1
    except Exception as exc:  # boto3 credential/network problems
        from snowbank_core.inference.discovery import safe_error

        print(f"lane discovery failed: {safe_error(exc)}", file=sys.stderr)
        return 1
    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        active = lanes_for_model(settings, settings.bedrock_model_id)
        print(
            f"Base model {report.base_model_id} · profile {report.profile or '(default chain)'} · "
            f"{len(report.regions)} region(s) · {report.rpm_per_lane} requests/min per lane"
        )
        by_region: dict[str, list[str]] = {}
        for c in report.candidates:
            if c.probe_ok is None:
                status = ""
            elif c.probe_ok:
                status = f"  probe=ok via {c.probe_auth} ({c.probe_latency_ms:.0f} ms)" + (
                    f", record auth={c.auth}" if c.auth else ""
                )
            else:
                status = f"  probe=FAILED {c.probe_error}"
            by_region.setdefault(c.region, []).append(f"{c.model_id}{status}")
        for r in report.regions:
            if not r.listed:
                print(f"  {r.region:15} listing failed: {r.error}")
            elif not by_region.get(r.region):
                print(f"  {r.region:15} no route to this model")
            for line in by_region.get(r.region, []):
                print(f"  {r.region:15} {line}")
        if report.probed:
            answered = report.answered()
            print(
                f"Answered: {len(answered)} lane(s) x {report.rpm_per_lane} requests/min = "
                f"{len(answered) * report.rpm_per_lane} requests/min"
            )
        else:
            print(f"Listed: {len(report.candidates)} candidate lane(s); add --probe to test them")
        print(
            f"Configured now: {len(active)} lane(s) for {settings.bedrock_model_id}"
            + (" (none: single route " + f"{settings.aws_region}/{settings.bedrock_model_id})" if not active else "")
        )
    if args.write:
        path = _inference_config_target()
        try:
            lanes = write_lanes_config(report, path)
        except SnowbankError as exc:
            print(f"not written: {exc.message}", file=sys.stderr)
            return 1
        print(f"wrote {len(lanes)} lane(s) to {path}", file=sys.stderr)
    return 0


def _agents_command(settings: Settings, args: argparse.Namespace, transport: httpx.BaseTransport | None) -> int:
    from snowbank_core.publish import (
        MANUAL_PROFILE_STEPS,
        AgentverseAdmin,
        agents_config_path,
        load_agent_listings,
        published_addresses,
        write_listing_addresses,
    )

    listings = load_agent_listings()

    if args.action == "addresses":
        found = published_addresses(settings, listings) if settings.published else {}
        for item in args.set:
            product, _, address = item.partition("=")
            if product not in listings or not address:
                print(f"--set expects PRODUCT=ADDRESS with PRODUCT in {sorted(listings)}", file=sys.stderr)
                return 2
            found[product] = address.strip()
        rows = []
        for product, listing in listings.items():
            address = found.get(product) or listing.address
            rows.append(
                {
                    "product": product,
                    "name": listing.name,
                    "agent_name": listing.agent_name,
                    "address": address or None,
                    "profile_url": listing.profile_url(address),
                    "handle": listing.handle,
                }
            )
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                print(f"{row['name']}")
                print(f"  address  {row['address'] or '(not registered yet)'}")
                if row["profile_url"]:
                    print(f"  profile  {row['profile_url']}  (ASI:One: open the profile -> Chat with Agent)")
        if args.write:
            if not found:
                print(
                    "nothing to write: run on the mailbox host (SNOWBANK_AGENT_MODE=mailbox, agents started) "
                    "or pass --set PRODUCT=ADDRESS",
                    file=sys.stderr,
                )
                return 1
            path = write_listing_addresses(found, agents_config_path())
            print(f"wrote {len(found)} address(es) to {path}", file=sys.stderr)
        return 0

    selected = args.product or list(listings)
    unknown = [p for p in selected if p not in listings]
    if unknown:
        print(f"unknown product(s) {unknown}; listed: {sorted(listings)}", file=sys.stderr)
        return 2
    secret = settings.secret(args.key_env)
    if secret is None:
        print(f"{args.key_env} is not set (environment or SNOWBANK_ENV_FILE)", file=sys.stderr)
        return 1
    failures = 0
    with AgentverseAdmin(settings, secret.get_secret_value(), transport=transport) as admin:
        for product in selected:
            listing = listings[product]
            result = admin.connect(listing) if args.action == "connect" else admin.push_profile(listing)
            mark = "ok  " if result.ok else "FAIL"
            address = f" {result.address}" if result.address else ""
            print(f"{mark} {listing.agent_name:14}{address}  {result.message}")
            failures += 0 if result.ok else 1
    if args.action == "connect" and failures < len(selected):
        print("next: `snowbank agents profile` (a reconnect resets the starter prompts)", file=sys.stderr)
    if args.action == "profile" and failures:
        print(MANUAL_PROFILE_STEPS, file=sys.stderr)
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
