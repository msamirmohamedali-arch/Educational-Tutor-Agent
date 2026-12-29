"""Postgres store tests. Run with TEST_DATABASE_URL pointing at a real database.

    TEST_DATABASE_URL=postgresql://tutor:tutor@localhost:5432/tutor pytest backend/tests/test_postgres_store.py
"""
from __future__ import annotations

import os
import random
import uuid

import pytest
from contracts.models import SourceRef

from app.agents.grader import LocalGrader
from app.agents.planner import Planner
from app.agents.question_bank import CATALOGUE
from app.agents.question_generator import _to_question
from app.store.postgres import PostgresStore

URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(not URL, reason="set TEST_DATABASE_URL to run Postgres tests")


@pytest.fixture()
def store():
    s = PostgresStore(URL, schema_path="db/schema.sql", apply_schema=True)
    yield s
    s.close()


def test_round_trip(store):
    student = f"s_{uuid.uuid4().hex[:8]}"
    store.ensure_student(student)

    rng = random.Random(2)
    question = _to_question(CATALOGUE[("sorting", "easy")][0](rng), rng)
    store.save_questions([question])
    loaded = store.get_question(question.question_id)
    assert loaded is not None and loaded.question_id == question.question_id
    assert loaded.rubric.max_score == 10

    grading = LocalGrader().grade(question=question, answer=question.reference_answer,
                                  student_id=student, trace_id="t_pg")
    planner = Planner(store)
    result = planner.record_graded_attempt(student_id=student, question=question,
                                           answer=question.reference_answer, grading=grading)
    assert result["attempts"] == 1

    mastery = store.mastery(student)
    assert mastery["sorting"].attempts == 1

    attempts = store.recent_attempts(student)
    assert len(attempts) == 1 and attempts[0].score == grading.score

    store.log_ask(student, topic="sorting", message="q", answer="a",
                  sources=[SourceRef(doc="demo_fixture/sorting.md", page=1)], trace_id="t_pg")
    assert store.ping()

    progress = planner.progress(student, "t_pg")
    assert progress.topics[0].topic == "sorting"
