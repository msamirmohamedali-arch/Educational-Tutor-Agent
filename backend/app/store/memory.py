"""In-memory store: the default when DATABASE_URL is not set.

It holds the same information as the Postgres schema so the whole API and the
agent graph run with no database, which is what the tests and the local demo
use. Nothing survives a restart; Compose runs the Postgres store.
"""
from __future__ import annotations

import itertools
import threading
from datetime import datetime, timezone

from contracts.models import GraderOutput, Question, SourceRef

from .base import AttemptRow, MasteryRow


class MemoryStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._students: set[str] = set()
        self._questions: dict[str, Question] = {}
        self._attempts: list[dict] = []
        self._mastery: dict[tuple[str, str], MasteryRow] = {}
        self._ask_log: list[dict] = []
        self._ids = itertools.count(1)

    # -- students / questions ------------------------------------------------
    def ensure_student(self, student_id: str) -> None:
        with self._lock:
            self._students.add(student_id)

    def save_questions(self, questions: list[Question]) -> None:
        with self._lock:
            for q in questions:
                self._questions.setdefault(q.question_id, q)

    def get_question(self, question_id: str) -> Question | None:
        with self._lock:
            return self._questions.get(question_id)

    # -- attempts ------------------------------------------------------------
    def record_attempt(
        self,
        *,
        student_id: str,
        question: Question,
        answer: str,
        grading: GraderOutput,
    ) -> int:
        with self._lock:
            self._students.add(student_id)
            attempt_id = next(self._ids)
            self._attempts.append(
                {
                    "attempt_id": attempt_id,
                    "student_id": student_id,
                    "question_id": question.question_id,
                    "topic": question.topic,
                    "answer": answer,
                    "score": grading.score,
                    "max_score": grading.max_score,
                    "is_correct": grading.is_correct,
                    "feedback": grading.feedback,
                    "tags": list(grading.misconception_tags),
                    "trace_id": grading.trace_id,
                    "submitted_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            return attempt_id

    def _student_attempts(self, student_id: str) -> list[dict]:
        return [a for a in self._attempts if a["student_id"] == student_id]

    # -- mastery -------------------------------------------------------------
    def mastery(self, student_id: str) -> dict[str, MasteryRow]:
        with self._lock:
            return {topic: row for (sid, topic), row in self._mastery.items() if sid == student_id}

    def set_mastery(self, student_id: str, topic: str, mastery: float, attempts: int) -> None:
        with self._lock:
            self._students.add(student_id)
            self._mastery[(student_id, topic)] = MasteryRow(topic=topic, mastery=float(mastery), attempts=int(attempts))

    # -- reporting -----------------------------------------------------------
    def misconception_counts(self, student_id: str, limit: int = 5) -> list[tuple[str, int]]:
        with self._lock:
            counts: dict[str, int] = {}
            for attempt in self._student_attempts(student_id):
                for tag in attempt["tags"]:
                    counts[tag] = counts.get(tag, 0) + 1
        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        return ordered[:limit]

    def recent_attempts(self, student_id: str, limit: int = 10) -> list[AttemptRow]:
        with self._lock:
            rows = sorted(self._student_attempts(student_id), key=lambda a: (a["submitted_at"], a["attempt_id"]), reverse=True)
        return [
            AttemptRow(
                attempt_id=r["attempt_id"],
                topic=r["topic"],
                question_id=r["question_id"],
                score=r["score"],
                max_score=r["max_score"],
                submitted_at=r["submitted_at"],
                tags=list(r["tags"]),
            )
            for r in rows[:limit]
        ]

    def log_ask(
        self,
        student_id: str,
        *,
        topic: str | None,
        message: str,
        answer: str,
        sources: list[SourceRef],
        trace_id: str,
    ) -> None:
        with self._lock:
            self._students.add(student_id)
            self._ask_log.append(
                {
                    "student_id": student_id,
                    "topic": topic,
                    "message": message,
                    "answer": answer,
                    "sources": [s.model_dump() for s in sources],
                    "trace_id": trace_id,
                    "asked_at": datetime.now(timezone.utc).isoformat(),
                }
            )

    # -- housekeeping --------------------------------------------------------
    def ping(self) -> bool:
        return True

    def close(self) -> None:  # nothing to release
        return None
