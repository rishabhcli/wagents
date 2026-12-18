"""``positionforge`` command line.

Standard Snowbank verbs (run, ask, demo, serve, agent, call, chat, schema, health, examples) plus::

    positionforge ledger list
    positionforge ledger show <portfolio_id>
    positionforge ledger replay <portfolio_id>      # verify the hash chain and rebuild state
    positionforge ledger mark <portfolio_id> [--execute-exits]
    positionforge testnet status                    # 1024EX testnet auth, balance and faucet allowance
    positionforge testnet faucet [--amount USDC]    # claim free testnet USDC (testnet only)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from snowbank_core.cli import build_cli
from snowbank_core.config import DataMode, InferenceMode, load_settings
from snowbank_core.errors import SnowbankError

from positionforge.ledger import LedgerError
from positionforge.service import PositionForgeService

_core_main = build_cli(PositionForgeService, default_http_port=8103, default_agent_port=8003)


def _ledger_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="positionforge ledger")
    parser.add_argument("--data-mode", choices=[m.value for m in DataMode])
    parser.add_argument("--inference-mode", choices=[m.value for m in InferenceMode])
    parser.add_argument("--home", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    for name in ("show", "replay"):
        p = sub.add_parser(name)
        p.add_argument("portfolio_id")
    p_mark = sub.add_parser("mark")
    p_mark.add_argument("portfolio_id")
    p_mark.add_argument("--execute-exits", action="store_true", help="paper-execute exits for fired stop/TP/time stops")
    args = parser.parse_args(argv)
    try:
        settings = load_settings(
            data_mode=DataMode(args.data_mode) if args.data_mode else None,
            inference_mode=InferenceMode(args.inference_mode) if args.inference_mode else None,
            home=args.home,
        )
        service = PositionForgeService(settings)
        from positionforge import ledger_ops

        if args.action == "list":
            result: object = ledger_ops.list_portfolios(service)
        elif args.action == "show":
            result = ledger_ops.show(service, args.portfolio_id)
        elif args.action == "replay":
            result = ledger_ops.verify_and_replay(service, args.portfolio_id)
        else:
            result = ledger_ops.mark(service, args.portfolio_id, execute_exits=args.execute_exits)
    except (LedgerError, SnowbankError) as exc:
        print(f"ledger error: {getattr(exc, 'message', exc)}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, default=str))
    if args.action == "replay" and isinstance(result, dict) and not result.get("hash_chain_ok", True):
        return 1
    return 0


def _testnet_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="positionforge testnet")
    parser.add_argument("--home", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status", help="verify HMAC auth and show permissions, balance and faucet allowance")
    p_faucet = sub.add_parser("faucet", help="claim free testnet USDC into this key's own testnet account")
    p_faucet.add_argument("--amount", type=float, default=None, help="USDC to mint (default: the venue default)")
    p_faucet.add_argument("--client-request-id", default=None, help="idempotency key (default: generated)")
    args = parser.parse_args(argv)
    from positionforge import testnet_ops

    try:
        settings = load_settings(home=args.home)
        if args.action == "status":
            result = testnet_ops.status(settings)
        else:
            import uuid

            rid = args.client_request_id or f"pf-faucet-{uuid.uuid4().hex[:16]}"
            result = testnet_ops.faucet(settings, args.amount, rid)
    except SnowbankError as exc:
        print(f"testnet error: {getattr(exc, 'message', exc)}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, default=str))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    globals_ = []
    i = 0
    while i < len(args) and args[i].startswith("--"):
        globals_.append(args[i])
        if args[i] in ("--data-mode", "--inference-mode", "--home", "--fixture-overlay") and i + 1 < len(args):
            globals_.append(args[i + 1])
            i += 1
        i += 1
    if i < len(args) and args[i] == "ledger":
        passthrough: list[str] = []
        skip = False
        for g in globals_:
            if skip:
                skip = False
                continue
            if g == "--record-fixtures":
                continue
            if g == "--fixture-overlay":
                skip = True
                continue
            passthrough.append(g)
        return _ledger_main(passthrough + args[i + 1 :])
    if i < len(args) and args[i] == "testnet":
        home = [g for j, g in enumerate(globals_) if j > 0 and globals_[j - 1] == "--home"]
        return _testnet_main((["--home", home[0]] if home else []) + args[i + 1 :])
    return _core_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
