"""Local HTTP API (FastAPI) for any Snowbank product.

Routes:
    GET  /health                    liveness, configuration and execution-mode labels
    GET  /v1/schema/request         JSON Schema of the request
    GET  /v1/schema/response        JSON Schema of the response
    POST /v1/run?format=json|markdown|both   run with a JSON request body
    POST /v1/ask                    run from {"text": "..."} (natural language or JSON in text)
    GET  /v1/runs/{request_id}      audit record of an earlier run
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.concurrency import run_in_threadpool

from snowbank_core.errors import ExecutionForbidden, RequestValidationError, SnowbankError
from snowbank_core.schemas import ErrorBody, model_schema
from snowbank_core.service import ProductService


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

    register = getattr(service, "register_routes", None)
    if callable(register):
        register(app)
    return app


def serve(service: ProductService[Any, Any], *, host: str = "127.0.0.1", port: int) -> None:
    import uvicorn

    uvicorn.run(create_app(service), host=host, port=port, log_level="warning")
