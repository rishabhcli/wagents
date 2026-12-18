"""Local HTTP API (FastAPI) for any Snowbank product.

Routes:
    GET  /health                    liveness, configuration and execution-mode labels
    GET  /v1/schema/request         JSON Schema of the request
    GET  /v1/schema/response        JSON Schema of the response
    POST /v1/run?format=json|markdown|both|html   run with a JSON request body
    POST /v1/ask                    run from {"text": "..."} (natural language or JSON in text)
    GET  /v1/runs/{request_id}      audit record of an earlier run
    GET  /                          local web console (question box, example loader, HTML report)
    GET  /v1/examples/{name}        bundled example request
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from starlette.concurrency import run_in_threadpool

from snowbank_core.errors import ExecutionForbidden, RequestValidationError, SnowbankError
from snowbank_core.html import console_page, report_page
from snowbank_core.logging import get_logger, log_event
from snowbank_core.redaction import redact_text
from snowbank_core.schemas import ErrorBody, model_schema
from snowbank_core.service import ProductService

_LOG = get_logger("http_api")


def _error(status: int, exc: SnowbankError) -> JSONResponse:
    issues = exc.issues if isinstance(exc, RequestValidationError) else []
    body = ErrorBody(code=exc.code, message=exc.message, issues=issues)
    return JSONResponse(status_code=status, content=body.model_dump(mode="json"))


def create_app(service: ProductService[Any, Any]) -> FastAPI:
    app = FastAPI(
        title=f"{service.product} (Snowbank) local API",
        version=service.version,
        description=service.description,
    )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return service.health()

    @app.get("/v1/schema/request")
    def request_schema() -> dict[str, Any]:
        return model_schema(service.request_model)

    @app.get("/v1/schema/response")
    def response_schema() -> dict[str, Any]:
        return model_schema(service.response_model)

    async def _run(payload: Any, fmt: str, from_text: bool) -> Any:
        try:
            if from_text:
                request = await run_in_threadpool(service.request_from_text, payload)
                response = await run_in_threadpool(service.run, request)
            else:
                response = await run_in_threadpool(service.run, payload)
        except RequestValidationError as exc:
            return _error(422, exc)
        except ExecutionForbidden as exc:
            return _error(403, exc)
        except SnowbankError as exc:
            return _error(500, exc)
        except Exception as exc:  # never leak a traceback to API clients
            log_event(_LOG, 40, "unhandled error", product=service.product, error=repr(exc))
            body = ErrorBody(code="internal_error", message=redact_text(f"{type(exc).__name__}: {exc}"))
            return JSONResponse(status_code=500, content=body.model_dump(mode="json"))
        if fmt == "html":
            dumped_meta = getattr(response, "metadata", None)
            rid = getattr(dumped_meta, "request_id", "")
            status = getattr(getattr(response, "status", None), "value", "")
            return HTMLResponse(
                report_page(
                    service.render_markdown(response),
                    title=f"{service.product} {rid}",
                    product=service.product,
                    subtitle=f"request {rid} · status {status}",
                )
            )
        if fmt == "markdown":
            return PlainTextResponse(service.render_markdown(response), media_type="text/markdown")
        dumped = response.model_dump(mode="json")
        if fmt == "both":
            return JSONResponse({"response": dumped, "report_markdown": service.render_markdown(response)})
        return JSONResponse(dumped)

    @app.post("/v1/run")
    async def run(request: Request, format: str = "json") -> Any:
        return await _run(await request.body(), format, from_text=False)

    @app.post("/v1/ask")
    async def ask(request: Request, format: str = "both") -> Any:
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict) or not isinstance(body.get("text"), str):
            return _error(
                422,
                RequestValidationError(
                    [],
                    message='POST /v1/ask expects {"text": "<question or JSON request>"}',
                ),
            )
        return await _run(body["text"], format, from_text=True)

    @app.get("/v1/runs/{request_id}")
    def get_run(request_id: str) -> Any:
        record = service.audit.load(request_id) if service.audit else None
        if record is None:
            return JSONResponse(status_code=404, content={"status": "error", "code": "not_found"})
        return record

    examples_dir = service.package_root / "examples" / "requests"

    def _examples() -> list[str]:
        return sorted(p.name for p in examples_dir.glob("*.json")) if examples_dir.is_dir() else []

    @app.get("/", response_class=HTMLResponse)
    def console() -> HTMLResponse:
        return HTMLResponse(
            console_page(
                product=service.product,
                description=service.description,
                health=service.health(),
                examples=_examples(),
            )
        )

    @app.get("/v1/examples/{name}")
    def example(name: str) -> Any:
        if name not in _examples():  # only bundled files; no path traversal
            return JSONResponse(status_code=404, content={"status": "error", "code": "not_found"})
        return PlainTextResponse((examples_dir / name).read_text(encoding="utf-8"), media_type="application/json")

    register = getattr(service, "register_routes", None)
    if callable(register):
        register(app)
    return app


def serve(service: ProductService[Any, Any], *, host: str = "127.0.0.1", port: int) -> None:
    import uvicorn

    uvicorn.run(create_app(service), host=host, port=port, log_level="warning")
