"""Storage interface shared by the in-memory store and the Postgres store.

The tables and their columns come from db/schema.sql; docs/database.md says
which API call writes what. Both stores implement the same methods so the API
and the graph do not know which one is running.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from contracts.models import GraderOutput, Question, SourceRef


@dataclass
class MasteryRow:
    topic: str
    mastery: float
    attempts: int


@dataclass
class AttemptRow:
    attempt_id: int
    topic: str
    question_id: str
    score: int
    max_score: int
    submitted_at: str
    tags: list[str] = field(default_factory=list)


class Store(Protocol):
    """Everything the backend needs from the profile database."""

    def ensure_student(self, student_id: str) -> None: ...

    def save_questions(self, questions: list[Question]) -> None: ...

    def get_question(self, question_id: str) -> Question | None: ...

    def record_attempt(
        self,
        *,
        student_id: str,
        question: Question,
        answer: str,
        grading: GraderOutput,
    ) -> int: ...

    def mastery(self, student_id: str) -> dict[str, MasteryRow]: ...

    def set_mastery(self, student_id: str, topic: str, mastery: float, attempts: int) -> None: ...

    def misconception_counts(self, student_id: str, limit: int = 5) -> list[tuple[str, int]]: ...

    def recent_attempts(self, student_id: str, limit: int = 10) -> list[AttemptRow]: ...

    def log_ask(
        self,
        student_id: str,
        *,
        topic: str | None,
        message: str,
        answer: str,
        sources: list[SourceRef],
        trace_id: str,
    ) -> None: ...

    def ping(self) -> bool: ...

    def close(self) -> None: ...
