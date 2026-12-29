"""Question Generator agent.

`LocalQuestionGenerator` builds `Question` documents from question_bank.py.
`HttpQuestionGenerator` calls Noureen's generator service and validates every
question it returns against contracts/models.py before the API hands any of it
out. Setting QUESTION_GENERATOR_BASE_URL switches between them.
"""
from __future__ import annotations

import logging
import random
import uuid
from typing import Protocol

import httpx
from contracts.models import Question

from ..errors import UpstreamError
from .question_bank import CATALOGUE, MAX_SCORE, QSpec

log = logging.getLogger("tutor.question_generator")


class QuestionGenerator(Protocol):
    name: str

    def generate(self, *, student_id: str, topic: str, difficulty: str, count: int) -> list[Question]: ...


def _to_question(spec: QSpec, rng: random.Random) -> Question:
    question_id = f"q_{spec.topic[:4]}_{uuid.uuid4().hex[:8]}"
    payload = {
        "question_id": question_id,
        "topic": spec.topic,
        "subtopic": spec.subtopic,
        "difficulty": spec.difficulty,
        "type": spec.type,
        "prompt": spec.prompt,
        "options": list(spec.options) if spec.options else None,
        "reference_answer": spec.reference_answer,
        "rubric": {
            "max_score": MAX_SCORE,
            "criteria": [
                {"id": cid, "description": desc, "points": points} for cid, desc, points in spec.criteria
            ],
        },
        "misconception_hints": list(spec.hints),
        "source_refs": [],
    }
    if spec.options:
        rng.shuffle(payload["options"])  # keep the correct answer's position unpredictable
    return Question.model_validate(payload)


class LocalQuestionGenerator:
    """Stand-in generator: 12 templates per topic, 4 per difficulty."""

    name = "local"

    def __init__(self, seed: int | None = None) -> None:
        self.seed = seed

    def generate(self, *, student_id: str, topic: str, difficulty: str, count: int) -> list[Question]:
        builders = CATALOGUE.get((topic, difficulty), [])
        if not builders:
            raise UpstreamError(f"no local question templates for topic={topic} difficulty={difficulty}")
        # Seeded per request so a retry of the same call is reproducible, but
        # different requests get different data.
        rng = random.Random(f"{student_id}:{topic}:{difficulty}:{uuid.uuid4().hex}" if self.seed is None else self.seed)
        questions: list[Question] = []
        attempts = 0
        while len(questions) < count and attempts < count * 4:
            attempts += 1
            builder = builders[len(questions) % len(builders)]
            questions.append(_to_question(builder(rng), rng))
        if len(questions) < count:
            raise UpstreamError("local question bank ran out of templates")
        log.info("generated %s questions topic=%s difficulty=%s student=%s", count, topic, difficulty, student_id)
        return questions


class HttpQuestionGenerator:
    """Noureen's generator: POST {base}/generate -> {"questions": [Question, ...]}."""

    name = "http"

    def __init__(self, base_url: str, timeout: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(self, *, student_id: str, topic: str, difficulty: str, count: int) -> list[Question]:
        payload = {"student_id": student_id, "topic": topic, "difficulty": difficulty, "count": count}
        try:
            response = httpx.post(f"{self.base_url}/generate", json=payload, timeout=self.timeout)
            response.raise_for_status()
            body = response.json()
        except Exception as exc:
            raise UpstreamError(f"question generator failed: {exc}") from exc
        rows = body.get("questions", [])
        questions: list[Question] = []
        for row in rows:
            try:
                questions.append(Question.model_validate(row))
            except Exception as exc:
                raise UpstreamError(f"question generator returned a question that breaks the contract: {exc}") from exc
        if len(questions) != count:
            raise UpstreamError(f"question generator returned {len(questions)} questions, expected {count}")
        return questions


def build_question_generator(base_url: str, timeout: float) -> QuestionGenerator:
    if base_url:
        log.info("using HTTP question generator at %s", base_url)
        return HttpQuestionGenerator(base_url, timeout)
    log.info("using local question generator (set QUESTION_GENERATOR_BASE_URL for Noureen's service)")
    return LocalQuestionGenerator()
