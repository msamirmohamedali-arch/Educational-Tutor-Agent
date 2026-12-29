"""One error shape for the whole API: {"error": {"code": ..., "message": ...}}.

Codes used by the backend:
  INVALID_INPUT      request failed validation (HTTP 422)
  QUESTION_NOT_FOUND submitted question_id is unknown (HTTP 404)
  UPSTREAM_ERROR     a teammate service (RAG / generator / grader) failed or
                     returned output that breaks the contracts (HTTP 502)
  INTERNAL_ERROR     unexpected failure (HTTP 500)

The trace id never goes inside the error body (ErrorResponse has no field for
it); the middleware puts it on the X-Trace-Id response header instead.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("tutor.errors")


class TutorError(Exception):
    code = "INTERNAL_ERROR"
    status_code = 500

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code


class InvalidInput(TutorError):
    code = "INVALID_INPUT"
    status_code = 422


class QuestionNotFound(TutorError):
    code = "QUESTION_NOT_FOUND"
    status_code = 404


class UpstreamError(TutorError):
    code = "UPSTREAM_ERROR"
    status_code = 502


def _body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def _trace_id(request: Request) -> str:
    return getattr(request.state, "trace_id", "") or ""


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(TutorError)
    async def _tutor_error(request: Request, exc: TutorError):
        log.warning("tutor error code=%s trace=%s: %s", exc.code, _trace_id(request), exc.message)
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError):
        # Keep the message short and readable: the first problem, plus where it is.
        problems = []
        for err in exc.errors():
            loc = ".".join(str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path"))
            problems.append(f"{loc}: {err.get('msg', 'invalid')}" if loc else str(err.get("msg", "invalid")))
        message = "; ".join(problems) or "request did not match the contract"
        log.info("invalid input trace=%s: %s", _trace_id(request), message)
        return JSONResponse(status_code=422, content=_body("INVALID_INPUT", message))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        return JSONResponse(status_code=exc.status_code, content=_body(code, str(exc.detail)))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled error trace=%s", _trace_id(request))
        return JSONResponse(status_code=500, content=_body("INTERNAL_ERROR", "internal server error"))
