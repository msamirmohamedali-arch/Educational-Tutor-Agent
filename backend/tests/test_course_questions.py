"""The generic path for a course with no template bank: retrieval in, questions out.

These tests use a stub retriever, so they check the generator and the grader
without a running RAG service. The end-to-end proof against a real Postgres and a
real uploaded course lives in docs/backend.md.
"""
from __future__ import annotations

import pytest

from contracts.models import Question
from app.agents.course_questions import CourseQuestionGenerator, key_terms
from app.agents.grader import LocalGrader
from app.errors import UpstreamError
from app.rag.client import Chunk

COURSE = "ml_foundations"
PASSAGE = (
    "Gradient descent minimises a loss function by repeatedly stepping against the gradient. "
    "The learning rate controls the size of each step: too small and training crawls, too large "
    "and the loss diverges. Momentum accumulates past gradients so the optimiser keeps moving "
    "through flat regions."
)


class StubRetriever:
    name = "stub"

    def __init__(self, chunks):
        self.chunks = chunks
        self.calls = []

    def retrieve(self, query, topic=None, k=4):
        self.calls.append((query, topic, k))
        return self.chunks[:k]


class EmptyRetriever(StubRetriever):
    def __init__(self):
        super().__init__([])


def _chunks():
    return [Chunk(doc=f"{COURSE}/lecture.pdf", page=page, text=PASSAGE, score=0.9) for page in (1, 2, 3, 4)]


def test_generates_questions_from_retrieved_material():
    retriever = StubRetriever(_chunks())
    generator = CourseQuestionGenerator(retriever, k=4)

    questions = generator.generate(student_id="s_001", topic=COURSE, difficulty="medium", count=4)

    assert len(questions) == 4
    assert retriever.calls and retriever.calls[0][1] == COURSE
    for question in questions:
        Question.model_validate(question.model_dump())
        assert question.topic == COURSE
        assert question.origin == "course_retrieval"
        assert question.rubric.max_score == 10
        assert sum(c.points for c in question.rubric.criteria) == 10
        assert question.source_refs and question.source_refs[0].doc.startswith(COURSE)
        assert question.source_refs[0].page >= 1
        assert question.reference_answer.strip()
    assert {q.type for q in questions} == {"short_answer", "explain"}


def test_taught_topic_generation_is_untouched():
    from app.agents.question_generator import build_question_generator

    routing = build_question_generator("", 5.0, StubRetriever(_chunks()), 4)
    questions = routing.generate(student_id="s_001", topic="sorting", difficulty="easy", count=3)
    assert len(questions) == 3
    assert {q.origin for q in questions} == {"template_bank"}


def test_no_retrieval_means_no_question():
    generator = CourseQuestionGenerator(EmptyRetriever(), k=4)
    with pytest.raises(UpstreamError) as excinfo:
        generator.generate(student_id="s_001", topic=COURSE, difficulty="easy", count=3)
    assert COURSE in str(excinfo.value)
    assert "Course Library" in str(excinfo.value)


def test_grading_is_labelled_and_grounded():
    generator = CourseQuestionGenerator(StubRetriever(_chunks()), k=4)
    questions = generator.generate(student_id="s_001", topic=COURSE, difficulty="medium", count=2)
    explain = next(q for q in questions if q.type == "explain")
    grader = LocalGrader()

    weak = grader.grade(question=explain, answer="it is fine", student_id="s_001", trace_id="t1")
    strong = grader.grade(
        question=explain,
        answer=(
            "Gradient descent steps against the gradient to minimise the loss. The learning rate sets "
            "each step size, momentum keeps past gradients moving through flat regions."
        ),
        student_id="s_001",
        trace_id="t2",
    )

    for grading in (weak, strong):
        assert grading.graded_by == "course_retrieval_overlap"
        assert "generic course-retrieval grader" in grading.feedback
        assert grading.score == sum(c.points_awarded for c in grading.criteria_results)
        assert grading.is_correct == (grading.score >= 0.7 * grading.max_score)
    assert weak.score < strong.score
    assert strong.score == strong.max_score


def test_cloze_grading_needs_the_term():
    generator = CourseQuestionGenerator(StubRetriever(_chunks()), k=4)
    cloze = generator.generate(student_id="s_001", topic=COURSE, difficulty="easy", count=1)[0]
    assert cloze.rubric.criteria[0].id == "term"
    grader = LocalGrader()

    right = grader.grade(question=cloze, answer=cloze.reference_answer, student_id="s_001", trace_id="t3")
    wrong = grader.grade(question=cloze, answer="no idea", student_id="s_001", trace_id="t4")

    assert right.score == 10 and right.is_correct
    assert wrong.score == 0 and not wrong.is_correct
    assert wrong.misconception_tags == ["other"]


def test_empty_answer_scores_zero_without_inventing_points():
    generator = CourseQuestionGenerator(StubRetriever(_chunks()), k=4)
    question = generator.generate(student_id="s_001", topic=COURSE, difficulty="easy", count=1)[0]
    grading = LocalGrader().grade(question=question, answer="   ", student_id="s_001", trace_id="t5")
    assert grading.score == 0
    assert grading.misconception_tags == []
    assert grading.graded_by == "course_retrieval_overlap"


def test_key_terms_are_deterministic_and_skip_stopwords():
    first = key_terms(PASSAGE, 4)
    assert first == key_terms(PASSAGE, 4)
    assert "gradient" in [t.lower() for t in first]
    assert not {"the", "and", "each"} & {t.lower() for t in first}
