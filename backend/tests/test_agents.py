"""Unit tests for the four agents, independent of the HTTP layer."""
from __future__ import annotations

import random

import pytest
from contracts.mastery import update_mastery
from contracts.models import GraderOutput, Question

from app.agents.grader import LocalGrader
from app.agents.planner import Planner
from app.agents.question_bank import CATALOGUE, bfs_order, bubble_passes, gd_steps, topological_order
from app.agents.question_generator import LocalQuestionGenerator, _to_question
from app.store.memory import MemoryStore


def _question(topic="sorting", difficulty="easy", seed=1) -> Question:
    rng = random.Random(seed)
    builder = CATALOGUE[(topic, difficulty)][0]
    return _to_question(builder(rng), rng)


# -- question bank ---------------------------------------------------------
def test_every_topic_and_difficulty_has_templates():
    for topic in ("sorting", "graph_traversal", "gradient_descent"):
        for difficulty in ("easy", "medium", "hard"):
            assert len(CATALOGUE[(topic, difficulty)]) >= 4


def test_generated_questions_satisfy_the_contract():
    generator = LocalQuestionGenerator()
    for topic in ("sorting", "graph_traversal", "gradient_descent"):
        for difficulty in ("easy", "medium", "hard"):
            questions = generator.generate(student_id="s_1", topic=topic, difficulty=difficulty, count=10)
            assert len(questions) == 10
            for question in questions:
                assert sum(c.points for c in question.rubric.criteria) == question.rubric.max_score == 10
                assert question.topic == topic and question.difficulty == difficulty
                assert all(hint in _all_tags() for hint in question.misconception_hints)


def _all_tags() -> set[str]:
    from contracts.models import ALL_TAGS

    return set(ALL_TAGS)


def test_algorithm_helpers_are_correct():
    assert bubble_passes([5, 1, 4, 2, 8], 2) == [[1, 4, 2, 5, 8], [1, 2, 4, 5, 8]]
    graph = {"A": ["B", "C"], "B": ["D"], "C": ["D", "E"], "D": ["F"], "E": ["F"], "F": []}
    assert bfs_order(graph, "A") == ["A", "B", "C", "D", "E", "F"]
    assert topological_order({"A": ["B"], "B": ["C"], "C": []}) == ["A", "B", "C"]
    assert topological_order({"A": ["B"], "B": ["A"]}) is None
    assert gd_steps(4.0, 0.1, 1) == [4.0, pytest.approx(3.2)]


# -- grader ----------------------------------------------------------------
def test_reference_answer_earns_full_marks():
    question = _question("sorting", "easy", seed=3)
    grading = LocalGrader().grade(question=question, answer=question.reference_answer,
                                  student_id="s_1", trace_id="t_1")
    assert grading.score == question.rubric.max_score
    assert grading.is_correct


def test_empty_answer_scores_zero():
    question = _question("sorting", "easy", seed=3)
    grading = LocalGrader().grade(question=question, answer="   ", student_id="s_1", trace_id="t_1")
    assert grading.score == 0 and not grading.is_correct
    assert all(c.points_awarded == 0 for c in grading.criteria_results)


def _first_question(topic: str, difficulty: str, *, kind: str | None = None, subtopic: str | None = None,
                    seed: int = 11) -> Question:
    rng = random.Random(seed)
    for builder in CATALOGUE[(topic, difficulty)]:
        spec = builder(rng)
        if kind and spec.type != kind:
            continue
        if subtopic and spec.subtopic != subtopic:
            continue
        return _to_question(spec, rng)
    raise AssertionError(f"no {kind or subtopic} template for {topic}/{difficulty}")


def test_mcq_grading_accepts_the_option_text_and_the_letter():
    rng = random.Random(11)
    question = _first_question("gradient_descent", "easy", kind="mcq")
    grader = LocalGrader()
    by_text = grader.grade(question=question, answer=question.reference_answer, student_id="s", trace_id="t")
    index = question.options.index(question.reference_answer)
    by_letter = grader.grade(question=question, answer="ABCD"[index], student_id="s", trace_id="t")
    wrong = grader.grade(
        question=question,
        answer=next(o for o in question.options if o != question.reference_answer),
        student_id="s", trace_id="t",
    )
    assert by_text.score == by_letter.score == 10
    assert wrong.score == 0 and not wrong.is_correct


def test_grading_is_always_a_valid_contract_document():
    grader = LocalGrader()
    for topic in ("sorting", "graph_traversal", "gradient_descent"):
        question = _question(topic, "medium", seed=5)
        for answer in ("", "I do not know", "queue stack visited", question.reference_answer, "12345"):
            grading = grader.grade(question=question, answer=answer, student_id="s", trace_id="t")
            GraderOutput.model_validate(grading.model_dump())
            assert grading.score == sum(c.points_awarded for c in grading.criteria_results)
            assert grading.is_correct == (grading.score >= 0.7 * grading.max_score)
            assert all(tag in _all_tags() for tag in grading.misconception_tags)


def test_misconception_tags_never_fire_on_a_passing_answer():
    question = _question("graph_traversal", "easy", seed=2)
    grading = LocalGrader().grade(question=question, answer=question.reference_answer,
                                  student_id="s", trace_id="t")
    assert grading.is_correct and grading.misconception_tags == []


def test_queue_stack_mixup_is_detected():
    question = _first_question("graph_traversal", "easy", subtopic="bfs")
    grading = LocalGrader().grade(
        question=question, answer="BFS keeps a stack and pops the deepest node first",
        student_id="s", trace_id="t",
    )
    assert not grading.is_correct
    assert "queue_stack_mixup" in grading.misconception_tags


# -- planner ---------------------------------------------------------------
def test_mastery_matches_the_shared_formula():
    store = MemoryStore()
    planner = Planner(store)
    question = _question("sorting", "easy", seed=8)
    grading = LocalGrader().grade(question=question, answer=question.reference_answer,
                                  student_id="s_1", trace_id="t_1")
    result = planner.record_graded_attempt(student_id="s_1", question=question,
                                           answer=question.reference_answer, grading=grading)
    assert result["mastery"] == update_mastery(None, 10, 10) == 0.65
    assert result["attempts"] == 1

    second = planner.record_graded_attempt(student_id="s_1", question=question,
                                           answer=question.reference_answer, grading=grading)
    assert second["mastery"] == update_mastery(0.65, 10, 10)


def test_progress_only_lists_attempted_topics():
    store = MemoryStore()
    planner = Planner(store)
    question = _question("gradient_descent", "easy", seed=9)
    grading = LocalGrader().grade(question=question, answer="", student_id="s_2", trace_id="t")
    planner.record_graded_attempt(student_id="s_2", question=question, answer="", grading=grading)
    progress = planner.progress("s_2", "t")
    assert [topic.topic for topic in progress.topics] == ["gradient_descent"]
    assert progress.topics[0].mastery == update_mastery(None, 0, 10)


def test_next_activity_policy_by_mastery():
    store = MemoryStore()
    planner = Planner(store)
    assert planner.next_activity("fresh", "t").activity.type == "explain"

    store.set_mastery("s_3", "sorting", 0.2, 3)
    assert planner.next_activity("s_3", "t").activity.difficulty == "easy"

    store.set_mastery("s_3", "sorting", 0.6, 3)
    assert planner.next_activity("s_3", "t").activity.difficulty == "medium"

    store.set_mastery("s_3", "sorting", 0.8, 3)
    assert planner.next_activity("s_3", "t").activity.difficulty == "hard"

    store.set_mastery("s_3", "sorting", 0.95, 3)
    assert planner.next_activity("s_3", "t").activity.type == "review"
