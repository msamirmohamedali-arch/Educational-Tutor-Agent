"""Postgres store, written against db/schema.sql and docs/database.md.

One connection guarded by a lock: enough for the MVP and for Compose, and the
place where a pool goes in later. Every write follows the API-to-database table
in docs/database.md.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path

import psycopg

from contracts.models import GraderOutput, Question, SourceRef

from .base import AttemptRow, MasteryRow

log = logging.getLogger("tutor.store.postgres")


class PostgresStore:
    def __init__(self, database_url: str, *, schema_path: str | None = None, apply_schema: bool = True,
                 connect_attempts: int = 20, connect_delay: float = 1.5) -> None:
        self._lock = threading.Lock()
        self._conn = self._connect(database_url, connect_attempts, connect_delay)
        if apply_schema and schema_path:
            self.apply_schema(schema_path)

    # -- connection ----------------------------------------------------------
    @staticmethod
    def _connect(database_url: str, attempts: int, delay: float):
        last: Exception | None = None
        for i in range(attempts):
            try:
                conn = psycopg.connect(database_url, autocommit=True)
                log.info("connected to Postgres")
                return conn
            except Exception as exc:  # database may still be starting under Compose
                last = exc
                log.info("Postgres not ready (%s/%s): %s", i + 1, attempts, exc)
                time.sleep(delay)
        raise RuntimeError(f"could not connect to Postgres: {last}")

    def apply_schema(self, schema_path: str) -> None:
        sql = Path(schema_path).read_text(encoding="utf-8")
        statements = [s.strip() for s in sql.split(";") if s.strip()]
        with self._lock:
            for statement in statements:
                self._conn.execute(statement)
        log.info("applied %s statements from %s", len(statements), schema_path)

    def _execute(self, sql: str, params: tuple = ()):
        with self._lock:
            with self._conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchall() if cur.description else []

    # -- students / questions ------------------------------------------------
    def ensure_student(self, student_id: str) -> None:
        self._execute("INSERT INTO students (student_id) VALUES (%s) ON CONFLICT DO NOTHING", (student_id,))

    def save_questions(self, questions: list[Question]) -> None:
        rows = [
            (
                q.question_id,
                q.topic,
                q.subtopic,
                q.difficulty,
                q.type,
                json.dumps(q.model_dump()),
                q.schema_version,
            )
            for q in questions
        ]
        if not rows:
            return
        with self._lock:
            with self._conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO questions (question_id, topic, subtopic, difficulty, type, body, schema_version)
                       VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                       ON CONFLICT (question_id) DO NOTHING""",
                    rows,
                )

    def get_question(self, question_id: str) -> Question | None:
        rows = self._execute("SELECT body FROM questions WHERE question_id = %s", (question_id,))
        if not rows:
            return None
        body = rows[0][0]
        return Question.model_validate(body if isinstance(body, dict) else json.loads(body))

    # -- attempts ------------------------------------------------------------
    def record_attempt(self, *, student_id: str, question: Question, answer: str,
                       grading: GraderOutput) -> int:
        rows = self._execute(
            """INSERT INTO attempts (student_id, question_id, answer, score, max_score, is_correct,
                                     feedback, criteria_results, trace_id)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
               RETURNING attempt_id""",
            (
                student_id,
                question.question_id,
                answer,
                grading.score,
                grading.max_score,
                grading.is_correct,
                grading.feedback,
                json.dumps([c.model_dump() for c in grading.criteria_results]),
                grading.trace_id,
            ),
        )
        attempt_id = int(rows[0][0])
        if grading.misconception_tags:
            with self._lock:
                with self._conn.cursor() as cur:
                    cur.executemany(
                        "INSERT INTO attempt_misconceptions (attempt_id, tag) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        [(attempt_id, tag) for tag in grading.misconception_tags],
                    )
        return attempt_id

    # -- mastery -------------------------------------------------------------
    def mastery(self, student_id: str) -> dict[str, MasteryRow]:
        rows = self._execute(
            "SELECT topic, mastery, attempts FROM topic_mastery WHERE student_id = %s", (student_id,)
        )
        return {r[0]: MasteryRow(topic=r[0], mastery=float(r[1]), attempts=int(r[2])) for r in rows}

    def set_mastery(self, student_id: str, topic: str, mastery: float, attempts: int) -> None:
        self._execute(
            """INSERT INTO topic_mastery (student_id, topic, mastery, attempts)
               VALUES (%s, %s, %s, %s)
               ON CONFLICT (student_id, topic)
               DO UPDATE SET mastery = EXCLUDED.mastery, attempts = EXCLUDED.attempts, updated_at = now()""",
            (student_id, topic, float(mastery), int(attempts)),
        )

    # -- reporting -----------------------------------------------------------
    def misconception_counts(self, student_id: str, limit: int = 5) -> list[tuple[str, int]]:
        rows = self._execute(
            """SELECT m.tag, count(*) AS n
               FROM attempt_misconceptions m
               JOIN attempts a ON a.attempt_id = m.attempt_id
               WHERE a.student_id = %s
               GROUP BY m.tag
               ORDER BY n DESC, m.tag ASC
               LIMIT %s""",
            (student_id, limit),
        )
        return [(r[0], int(r[1])) for r in rows]

    def recent_attempts(self, student_id: str, limit: int = 10) -> list[AttemptRow]:
        rows = self._execute(
            """SELECT a.attempt_id, q.topic, q.question_id, a.score, a.max_score, a.submitted_at,
                      COALESCE(array_agg(m.tag) FILTER (WHERE m.tag IS NOT NULL), '{}') AS tags
               FROM attempts a
               JOIN questions q ON q.question_id = a.question_id
               LEFT JOIN attempt_misconceptions m ON m.attempt_id = a.attempt_id
               WHERE a.student_id = %s
               GROUP BY a.attempt_id, q.topic, q.question_id, a.score, a.max_score, a.submitted_at
               ORDER BY a.submitted_at DESC, a.attempt_id DESC
               LIMIT %s""",
            (student_id, limit),
        )
        return [
            AttemptRow(
                attempt_id=int(r[0]),
                topic=r[1],
                question_id=r[2],
                score=int(r[3]),
                max_score=int(r[4]),
                submitted_at=r[5].isoformat(),
                tags=list(r[6] or []),
            )
            for r in rows
        ]

    def log_ask(self, student_id: str, *, topic: str | None, message: str, answer: str,
                sources: list[SourceRef], trace_id: str) -> None:
        self._execute(
            """INSERT INTO ask_log (student_id, topic, message, answer, sources, trace_id)
               VALUES (%s, %s, %s, %s, %s::jsonb, %s)""",
            (student_id, topic, message, answer, json.dumps([s.model_dump() for s in sources]), trace_id),
        )

    # -- housekeeping --------------------------------------------------------
    def ping(self) -> bool:
        try:
            return self._execute("SELECT 1")[0][0] == 1
        except Exception:
            log.exception("database ping failed")
            return False

    def close(self) -> None:
        with self._lock:
            self._conn.close()
