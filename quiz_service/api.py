from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from pydantic import BaseModel

from contracts.models import (
    Question, QuizGenerateRequest, GraderOutput
)

from backend.app.config import load_settings
from backend.app.agents.llm import build_llm
from backend.app.rag.client import build_retriever
from backend.app.errors import install_error_handlers

from .generator import generate_questions
from .grader import GradeRequest, grade_answer


class GeneratedQuestions(BaseModel):
    questions: list[Question]


def create_app(retriever=None, llm=None):

    @asynccontextmanager
    async def lifespan(app):
        settings = load_settings()

        app.state.retriever = (
            retriever if retriever is not None
            else build_retriever(
                settings.rag_base_url,
                settings.adapter_timeout
            )
        )

        app.state.llm = (
            llm if llm is not None
            else build_llm(
                settings.llm_provider,
                settings.llm_base_url,
                settings.llm_model,
                settings.llm_api_key,
                settings.llm_timeout
            )
        )

        if not app.state.llm.available:
            raise RuntimeError("Configure an LLM provider")

        yield

    app = FastAPI(
        title="Animus Question Generator and Grader",
        version="1.0",
        lifespan=lifespan
    )

    install_error_handlers(app)

    @app.get("/health")
    def health(request: Request):
        return {
            "status": "ok",
            "service": "llm_quiz",
            "llm": request.app.state.llm.name,
            "retriever": request.app.state.retriever.name
        }

    @app.post("/generate", response_model=GeneratedQuestions)
    def generate(payload: QuizGenerateRequest, request: Request):
        return GeneratedQuestions(
            questions=generate_questions(
                payload,
                request.app.state.retriever,
                request.app.state.llm
            )
        )

    @app.post("/grade", response_model=GraderOutput)
    def grade(payload: GradeRequest, request: Request):
        return grade_answer(
            payload,
            request.app.state.llm
        )

    return app


app = create_app()
