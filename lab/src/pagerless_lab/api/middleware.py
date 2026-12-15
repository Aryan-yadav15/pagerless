"""Request middleware and the one place that turns unexpected failures into the error envelope."""

from collections.abc import Awaitable, Callable
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from pagerless_lab.api.envelope import Envelope
from pagerless_lab.core.errors import AppError, InvalidInput
from pagerless_lab.core.logging import get_logger

CORRELATION_HEADER = "X-Correlation-Id"

log = get_logger(__name__)


async def correlation_id(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Tag every log line of this request with one id, and echo it back to the caller."""
    request_id = request.headers.get(CORRELATION_HEADER) or uuid4().hex
    with structlog.contextvars.bound_contextvars(correlation_id=request_id):
        response = await call_next(request)
    response.headers[CORRELATION_HEADER] = request_id
    return response


def _error_response(status: int, error: AppError) -> JSONResponse:
    body = Envelope[None].fail(error).model_dump(mode="json")
    return JSONResponse(status_code=status, content=body)


async def _on_validation_error(_: Request, exc: Exception) -> JSONResponse:
    return _error_response(422, InvalidInput(message=str(exc)))


async def _on_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled_error", error_type=type(exc).__name__)
    return _error_response(500, AppError(message="Internal error"))


def install(app: FastAPI) -> None:
    app.middleware("http")(correlation_id)
    app.add_exception_handler(RequestValidationError, _on_validation_error)
    app.add_exception_handler(Exception, _on_unexpected_error)
