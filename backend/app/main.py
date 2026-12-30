"""FastAPI application for the Animus CS tutor.

Every path, request model and response model comes from contracts/models.py and
docs/api-contracts.md: /api/v1/ask, /api/v1/quiz/generate, /api/v1/quiz/submit,
/api/v1/students/{id}/progress, /api/v1/students/{id}/next-activity and
/api/v1/health. The endpoints are thin: they hand the request to the LangGraph
graph, which routes it to the Explainer, Question Generator, Grader or Planner
and returns the contract document.

Every response carries an X-Trace-Id header (and the contract's trace_id field
where the model has one); errors use {"error": {"code", "message"}}.
"""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from contracts.models import (
    AskRequest,
    AskResponse,
    GraderOutput,
    HealthResponse,
    NextActivityResponse,
    ProgressResponse,
    QuizGenerateRequest,
    QuizGenerateResponse,
    QuizSubmitRequest,
)
from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .errors import UpstreamError, install_error_handlers
from .runtime import build_runtime

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("tutor.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.runtime = build_runtime(settings)
    log.info("tutor api ready on %s", settings.api_prefix)
    yield
    app.state.runtime.close()


app = FastAPI(
    title="Animus CS Tutor API",
    version="1.0",
    description="Course-grounded multi-agent tutor: FastAPI backend over a LangGraph supervisor.",
    lifespan=lifespan,
)
install_error_handlers(app)

# The student UI is a browser app on another origin (Vite dev server, or a
# static host later), so the API has to answer CORS preflights and expose the
# trace header. Origins come from CORS_ALLOW_ORIGINS; see docs/backend.md.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Trace-Id"],
    expose_headers=["X-Trace-Id"],
    max_age=600,
)


@app.middleware("http")
async def trace_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-Id") or f"t_{uuid.uuid4().hex[:12]}"
    request.state.trace_id = trace_id
    response = await call_next(request)
    response.headers["X-Trace-Id"] = trace_id
    return response


router = APIRouter(prefix=settings.api_prefix)


def _trace(request: Request) -> str:
    return getattr(request.state, "trace_id", "") or f"t_{uuid.uuid4().hex[:12]}"


def _run(request: Request, intent: str, **fields):
    """Run one graph invocation for this request and return its response document."""
    runtime = request.app.state.runtime
    state = {"intent": intent, "trace_id": _trace(request), **fields}
    config = {"configurable": {"thread_id": f"student:{fields['student_id']}"}}
    result = runtime.graph.invoke(state, config=config)
    if result.get("grader_error"):
        raise UpstreamError(result["grader_error"])
    response = result.get("response") or {}
    if not response:
        raise UpstreamError(f"the graph produced no response for intent {intent}")
    return response


@router.get("/health", response_model=HealthResponse, tags=["ops"])
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/ask", response_model=AskResponse, tags=["tutor"])
def ask(payload: AskRequest, request: Request) -> AskResponse:
    request.app.state.runtime.store.ensure_student(payload.student_id)
    response = _run(
        request,
        "ask",
        student_id=payload.student_id,
        message=payload.message,
        topic=payload.topic,
    )
    return AskResponse.model_validate(response)


@router.post("/quiz/generate", response_model=QuizGenerateResponse, tags=["quiz"])
def quiz_generate(payload: QuizGenerateRequest, request: Request) -> QuizGenerateResponse:
    request.app.state.runtime.store.ensure_student(payload.student_id)
    response = _run(
        request,
        "quiz_generate",
        student_id=payload.student_id,
        topic=payload.topic,
        difficulty=payload.difficulty,
        count=payload.count,
    )
    return QuizGenerateResponse.model_validate(response)


@router.post("/quiz/submit", response_model=GraderOutput, tags=["quiz"])
def quiz_submit(payload: QuizSubmitRequest, request: Request) -> GraderOutput:
    request.app.state.runtime.store.ensure_student(payload.student_id)
    response = _run(
        request,
        "quiz_submit",
        student_id=payload.student_id,
        question_id=payload.question_id,
        answer=payload.answer,
    )
    return GraderOutput.model_validate(response)


@router.get("/students/{student_id}/progress", response_model=ProgressResponse, tags=["students"])
def progress(student_id: str, request: Request) -> ProgressResponse:
    request.app.state.runtime.store.ensure_student(student_id)
    response = _run(request, "progress", student_id=student_id)
    return ProgressResponse.model_validate(response)


@router.get("/students/{student_id}/next-activity", response_model=NextActivityResponse, tags=["students"])
def next_activity(student_id: str, request: Request) -> NextActivityResponse:
    request.app.state.runtime.store.ensure_student(student_id)
    response = _run(request, "next_activity", student_id=student_id)
    return NextActivityResponse.model_validate(response)



from .agents.visual_generator import (
    VisualRequest,
    VisualResponse,
    generate_visual
)


@router.post(
    "/visualize",
    response_model=VisualResponse,
    tags=["visual"]
)
def visualize(payload: VisualRequest, request: Request):
    runtime = request.app.state.runtime

    return generate_visual(
        payload,
        runtime.retriever,
        runtime.llm
    )


app.include_router(router)



@app.get("/_ready", include_in_schema=False)
def ready(request: Request):
    """Internal readiness probe for Compose: which components are live."""
    runtime = request.app.state.runtime
    database = bool(runtime.store.ping())
    components = runtime.components()
    status = "ok" if database else "degraded"
    return JSONResponse(
        status_code=200 if database else 503,
        content={"status": status, "database": database, **components},
    )


@app.get("/", include_in_schema=False)
def index():
    return {"name": "Animus CS Tutor API", "version": "1.0", "docs": "/docs", "api": settings.api_prefix}
