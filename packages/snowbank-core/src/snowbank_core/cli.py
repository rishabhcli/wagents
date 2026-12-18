"""Shared command-line interface for Snowbank products.

Every product exposes the same verbs::

    <product> run --request FILE [--format markdown|json|both] [--out DIR]
    <product> ask "natural-language question"
    <product> demo [--out DIR]             # runs every example request
    <product> serve [--port N]             # local HTTP API
    <product> agent [--port N]             # local uAgent (chat + typed protocol)
    <product> call --request FILE          # typed-protocol client against a running agent
    <product> chat "text"                  # AgentChatProtocol client against a running agent
    <product> schema request|response
    <product> health

Global flags select data/inference modes; see docs/configuration.md.
Exit codes: 0 complete/partial/insufficient_evidence, 2 invalid request, 3 rejected, 1 error.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from snowbank_core.config import DataMode, InferenceMode, load_settings
from snowbank_core.errors import RequestValidationError, SnowbankError
from snowbank_core.schemas import model_schema
from snowbank_core.service import ProductService

EXIT_OK, EXIT_ERROR, EXIT_INVALID, EXIT_REJECTED = 0, 1, 2, 3


def _exit_code(response: BaseModel) -> int:
    status = str(getattr(response, "status", "complete"))
    status = getattr(getattr(response, "status", None), "value", status)
    return EXIT_REJECTED if status in {"rejected"} else EXIT_ERROR if status == "error" else EXIT_OK


def _print_validation(exc: RequestValidationError) -> None:
    print(f"invalid request: {len(exc.issues)} problem(s)", file=sys.stderr)
    for issue in exc.issues:
        value = f" (got {issue.input_value})" if issue.input_value else ""
        print(f"  - {issue.field}: {issue.problem}{value}", file=sys.stderr)


def _html_report(service: ProductService[Any, Any], response: BaseModel, report: str) -> str:
    from snowbank_core.html import report_page

    meta = getattr(response, "metadata", None)
    rid = getattr(meta, "request_id", "")
    status = getattr(getattr(response, "status", None), "value", "")
    return report_page(
        report, title=f"{service.product} {rid}", product=service.product, subtitle=f"request {rid} · status {status}"
    )


def _emit(service: ProductService[Any, Any], response: BaseModel, fmt: str, out: Path | None, stem: str) -> None:
    dumped = response.model_dump(mode="json")
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        report = service.render_markdown(response)
        (out / f"{stem}.json").write_text(json.dumps(dumped, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (out / f"{stem}.md").write_text(report + "\n", encoding="utf-8")
        (out / f"{stem}.html").write_text(_html_report(service, response, report), encoding="utf-8")
        print(f"wrote {out / stem}.json, .md and .html", file=sys.stderr)
    if fmt == "json":
        print(json.dumps(dumped, indent=2, ensure_ascii=False))
    elif fmt == "both":
        print(service.render_markdown(response))
        print("\n```json\n" + json.dumps(dumped, indent=2, ensure_ascii=False) + "\n```")
    elif fmt == "markdown":
        print(service.render_markdown(response))
    elif fmt == "html":
        print(_html_report(service, response, service.render_markdown(response)))


def build_cli(
    service_cls: type[ProductService[Any, Any]],
    *,
    default_http_port: int,
    default_agent_port: int,
) -> Callable[[list[str] | None], int]:
    product = service_cls.product

    def main(argv: list[str] | None = None) -> int:
        parser = argparse.ArgumentParser(prog=product, description=service_cls.description)
        parser.add_argument("--data-mode", choices=[m.value for m in DataMode], help="source data mode")
        parser.add_argument("--inference-mode", choices=[m.value for m in InferenceMode], help="model inference mode")
        parser.add_argument("--home", type=Path, help="runtime directory for cache/logs/audit (default ./.snowbank)")
        parser.add_argument(
            "--record-fixtures", action="store_true", help="record live sources and model outputs as fixtures"
        )
        parser.add_argument(
            "--fixture-overlay",
            action="append",
            type=Path,
            default=[],
            help="scenario fixture dir that shadows base fixtures",
        )
        sub = parser.add_subparsers(dest="command", required=True)

        p_run = sub.add_parser("run", help="run one request")
        src = p_run.add_mutually_exclusive_group(required=True)
        src.add_argument("--request", type=Path, help="JSON request file")
        src.add_argument("--json", dest="json_text", help="JSON request string")
        p_run.add_argument("--format", choices=["markdown", "json", "both", "html", "none"], default="markdown")
        p_run.add_argument("--out", type=Path, help="directory for <request_id>.json and .md")
        p_run.add_argument("--request-id")

        p_ask = sub.add_parser("ask", help="run from natural-language text")
        p_ask.add_argument("text")
        p_ask.add_argument("--format", choices=["markdown", "json", "both", "html", "none"], default="markdown")
        p_ask.add_argument("--out", type=Path)

        p_demo = sub.add_parser("demo", help="run every example request")
        p_demo.add_argument("--out", type=Path, help="output dir (default .snowbank/demo/<product>)")
        p_demo.add_argument("--only", action="append", default=[], help="example file stem(s) to run")

        p_serve = sub.add_parser("serve", help="local HTTP API")
        p_serve.add_argument("--host", default="127.0.0.1")
        p_serve.add_argument("--port", type=int, default=default_http_port)

        p_agent = sub.add_parser("agent", help="local uAgent (chat + typed protocol)")
        p_agent.add_argument("--host", default="127.0.0.1")
        p_agent.add_argument("--port", type=int, default=default_agent_port)

        p_call = sub.add_parser("call", help="send a typed request to a running local agent")
        p_call.add_argument("--request", type=Path, required=True)
        p_call.add_argument("--target", default=product)
        p_call.add_argument("--markdown", action="store_true")
        p_call.add_argument("--timeout", type=int, default=600)

        p_chat = sub.add_parser("chat", help="send chat text to a running local agent")
        p_chat.add_argument("text")
        p_chat.add_argument("--target", default=product)
        p_chat.add_argument("--port", type=int, default=8009, help="client agent port")
        p_chat.add_argument("--timeout", type=float, default=600, help="seconds to wait for the final reply")
        p_chat.add_argument(
            "--select",
            type=int,
            action="append",
            default=[],
            metavar="N",
            help="press button N on the reply's card (repeat for later turns)",
        )

        p_schema = sub.add_parser("schema", help="print a JSON Schema")
        p_schema.add_argument("which", choices=["request", "response"])

        sub.add_parser("health", help="print configuration health")
        sub.add_parser("examples", help="list bundled example requests")

        args = parser.parse_args(argv)
        overrides: dict[str, Any] = {
            "data_mode": DataMode(args.data_mode) if args.data_mode else None,
            "inference_mode": InferenceMode(args.inference_mode) if args.inference_mode else None,
            "home": args.home,
            "record_fixtures": True if args.record_fixtures else None,
        }
        try:
            settings = load_settings(**overrides)
            if args.fixture_overlay:
                settings = settings.with_overrides(
                    fixture_overlays=tuple(args.fixture_overlay) + settings.fixture_overlays
                )
        except SnowbankError as exc:
            print(f"configuration error: {exc.message}", file=sys.stderr)
            return EXIT_ERROR

        examples_dir = service_cls.package_root / "examples" / "requests"

        if args.command == "schema":
            model = service_cls.request_model if args.which == "request" else service_cls.response_model
            print(json.dumps(model_schema(model), indent=2))
            return EXIT_OK
        if args.command == "examples":
            for path in sorted(examples_dir.glob("*.json")):
                print(path)
            return EXIT_OK

        service = service_cls(settings)
        if args.command == "health":
            print(json.dumps(service.health(), indent=2))
            return EXIT_OK

        try:
            if args.command == "run":
                payload = args.request.read_text(encoding="utf-8") if args.request else args.json_text
                response = service.run(payload, request_id=args.request_id)
                stem = response.metadata.request_id if hasattr(response, "metadata") else "result"
                _emit(service, response, args.format, args.out, stem)
                return _exit_code(response)
            if args.command == "ask":
                request = service.request_from_text(args.text)
                response = service.run(request)
                _emit(service, response, args.format, args.out, response.metadata.request_id)
                return _exit_code(response)
            if args.command == "demo":
                out = args.out or settings.home / "demo" / product
                files = sorted(examples_dir.glob("*.json"))
                if args.only:
                    files = [f for f in files if f.stem in set(args.only)]
                if not files:
                    print(f"no example requests in {examples_dir}", file=sys.stderr)
                    return EXIT_ERROR
                worst = EXIT_OK
                for path in files:
                    print(f"== {product} demo: {path.name}", file=sys.stderr)
                    try:
                        response = service.run(path.read_text(encoding="utf-8"))
                    except RequestValidationError as exc:
                        # Example files named invalid_* intentionally demonstrate validation errors.
                        _print_validation(exc)
                        if not path.stem.startswith("invalid"):
                            worst = EXIT_INVALID
                        continue
                    _emit(service, response, "none", out, path.stem)
                    status = getattr(response.status, "value", response.status)
                    print(f"   status={status} request_id={response.metadata.request_id}", file=sys.stderr)
                return worst
            if args.command == "serve":
                from snowbank_core.http_api import serve

                print(f"{product} HTTP API on http://{args.host}:{args.port} (docs at /docs)", file=sys.stderr)
                serve(service, host=args.host, port=args.port)
                return EXIT_OK
            if args.command == "agent":
                from snowbank_core.agent import build_agent

                agent = build_agent(service, port=args.port, host=args.host)
                where = (
                    "Agentverse mailbox mode; connect it once with `snowbank agents connect`"
                    if settings.published
                    else "local only; not registered on Agentverse"
                )
                print(
                    f"{product} uAgent address {agent.address} on http://{args.host}:{args.port}/submit ({where})",
                    file=sys.stderr,
                )
                agent.run()
                return EXIT_OK
            if args.command == "call":
                from snowbank_core.agent import call_agent

                result = asyncio.run(
                    call_agent(
                        settings,
                        target=args.target,
                        payload_json=args.request.read_text(encoding="utf-8"),
                        schema_version=service_cls.schema_version,
                        with_markdown=args.markdown,
                        timeout=args.timeout,
                    )
                )
                if args.markdown and result.get("report_markdown"):
                    print(result["report_markdown"])
                else:
                    print(json.dumps(result["payload"], indent=2))
                return EXIT_OK if result["status"] != "error" else EXIT_ERROR
            if args.command == "chat":
                from snowbank_core.agent import chat_with_agent

                chat_with_agent(
                    settings,
                    target=args.target,
                    text=args.text,
                    port=args.port,
                    timeout=args.timeout,
                    select=args.select,
                    on_message=lambda reply: print(reply + "\n", flush=True),
                )
                return EXIT_OK
        except RequestValidationError as exc:
            _print_validation(exc)
            return EXIT_INVALID
        except SnowbankError as exc:
            print(f"{product} error [{exc.code}]: {exc.message}", file=sys.stderr)
            return EXIT_ERROR
        except KeyboardInterrupt:
            return EXIT_ERROR
        except Exception as exc:  # unexpected: short message here, full traceback in the redacted log
            from snowbank_core.logging import get_logger
            from snowbank_core.redaction import redact_text

            get_logger("cli").exception("unhandled error in %s %s", product, args.command)
            print(f"{product} internal error: {type(exc).__name__}: {redact_text(str(exc))}", file=sys.stderr)
            print(f"details: {settings.log_dir / 'snowbank.jsonl'}", file=sys.stderr)
            return EXIT_ERROR
        return EXIT_ERROR

    return main
