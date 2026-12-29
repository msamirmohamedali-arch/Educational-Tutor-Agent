"""The whole graph on a course that has no template bank.

generate -> submit a weak answer -> submit a strong answer -> progress -> next activity,
all through the real LangGraph graph, with a stub retriever standing in for the RAG
service. The end-to-end run against a real Postgres and a real uploaded course is in
docs/backend.md.
"""
from __future__ import annotations

import pytest

from contracts.models import GraderOutput, NextActivityResponse, ProgressResponse, QuizGenerateResponse
from app.rag.client import Chunk

COURSE = "ml_foundations"
PASSAGE = (
    "Gradient descent minimises a loss function by repeatedly stepping against the gradient. "
    "The learning rate controls the size of each step: too small and training crawls, too large "
    "and the loss diverges. Momentum accumulates past gradients so the optimiser keeps moving "
    "through flat regions."
)
STRONG = (
    "Gradient descent steps against the gradient to minimise the loss. The learning rate sets each "
    "step size, and momentum accumulates past gradients so the optimiser keeps moving through flat "
    "regions."
)


class StubRetriever:
    name = "stub"

    def retrieve(self, query, topic=None, k=4):
        if topic != COURSE:
            return []
        return [Chunk(doc=f"{COURSE}/lecture.pdf", page=page, text=PASSAGE, score=0.9) for page in (1, 2, 3, 4)][:k]


@pytest.fixture()
def runtime(monkeypatch):
    from app import runtime as runtime_mod
    from app.config import Settings

    monkeypatch.setattr(runtime_mod, "build_retriever", lambda *args, **kwargs: StubRetriever())
    settings = Settings(store_backend="memory", checkpoint_backend="memory", retrieval_k=4)
    built = runtime_mod.build_runtime(settings)
    yield built
    built.close()


def _invoke(built, **state):
    config = {"configurable": {"thread_id": f"student:{state['student_id']}"}}
    return built.graph.invoke({"trace_id": "t_flow", **state}, config=config)


def _progress(built, student_id):
    return ProgressResponse.model_validate(_invoke(built, intent="progress", student_id=student_id)["response"])


def test_quiz_grading_and_mastery_for_a_new_course(runtime):
    generated = _invoke(
        runtime, intent="quiz_generate", student_id="s_course", topic=COURSE, difficulty="medium", count=3
    )
    quiz = QuizGenerateResponse.model_validate(generated["response"])
    assert len(quiz.questions) == 3
    assert {q.origin for q in quiz.questions} == {"course_retrieval"}
    assert all(q.topic == COURSE for q in quiz.questions)

    question_id = quiz.questions[0].question_id
    weak = GraderOutput.model_validate(
        _invoke(runtime, intent="quiz_submit", student_id="s_course", question_id=question_id, answer="not sure")["response"]
    )
    assert weak.graded_by == "course_retrieval_overlap"
    assert "generic course-retrieval grader" in weak.feedback
    after_weak = {t.topic: t for t in _progress(runtime, "s_course").topics}[COURSE]
    assert after_weak.attempts == 1

    strong = GraderOutput.model_validate(
        _invoke(runtime, intent="quiz_submit", student_id="s_course", question_id=question_id, answer=STRONG)["response"]
    )
    after_strong = {t.topic: t for t in _progress(runtime, "s_course").topics}[COURSE]
    assert after_strong.attempts == 2
    assert strong.score >= weak.score
    assert after_strong.mastery >= after_weak.mastery

    activity = NextActivityResponse.model_validate(
        _invoke(runtime, intent="next_activity", student_id="s_course")["response"]
    )
    assert activity.activity.topic == COURSE


def test_course_with_no_material_reports_an_upstream_error(runtime):
    with pytest.raises(Exception) as excinfo:
        _invoke(runtime, intent="quiz_generate", student_id="s_empty", topic="empty_course", difficulty="easy", count=2)
    assert "empty_course" in str(excinfo.value)


def test_taught_topics_still_use_the_template_bank(runtime):
    generated = _invoke(
        runtime, intent="quiz_generate", student_id="s_taught", topic="sorting", difficulty="easy", count=2
    )
    quiz = QuizGenerateResponse.model_validate(generated["response"])
    assert {q.origin for q in quiz.questions} == {"template_bank"}
