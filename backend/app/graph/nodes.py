"""Graph nodes: the supervisor, the four specialists and the finaliser.

Each node is a thin wrapper: it reads its slice of the state, calls the agent
that owns that work, and writes back a contract-shaped result. No node talks to
HTTP directly, so the agents stay testable on their own.
"""
from __future__ import annotations

import logging

from contracts.models import GraderOutput, Question, to_student_view

from ..agents.explainer import Explainer
from ..agents.grader import Grader, GraderContractError
from ..agents.planner import Planner
from ..agents.question_generator import QuestionGenerator
from ..errors import QuestionNotFound
from ..store.base import Store
from .routing import INTENT_TO_NODE

log = logging.getLogger("tutor.graph")


def make_supervisor():
    def supervisor(state: dict) -> dict:
        intent = state.get("intent", "")
        route = INTENT_TO_NODE.get(intent)
        if not route:
            return {
                "route": "unsupported",
                "grader_error": f"unsupported intent {intent!r}",
                "logs": [f"[supervisor] no specialist for intent {intent!r}"],
            }
        # A new run starts with a clean grader budget, whatever the last run left.
        return {
            "route": route,
            "grader_attempts": 0,
            "grader_error": None,
            "logs": [f"[supervisor] intent={intent} -> {route}"],
        }

    return supervisor


def make_explainer_node(explainer: Explainer, store: Store):
    def explainer_node(state: dict) -> dict:
        student_id = state["student_id"]
        trace_id = state["trace_id"]
        message = (state.get("message") or "").strip()
        topic = state.get("topic")
        history = state.get("history", [])
        answer, sources = explainer.answer(
            student_id=student_id, message=message, topic=topic, history=history
        )
        store.log_ask(
            student_id,
            topic=topic,
            message=message,
            answer=answer,
            sources=sources,
            trace_id=trace_id,
        )
        return {
            "response": {
                "answer": answer,
                "sources": [s.model_dump() for s in sources],
                "trace_id": trace_id,
            },
            "history": [
                {"role": "student", "content": message},
                {"role": "tutor", "content": answer},
            ],
            "logs": [f"[explainer] answered {len(answer)} chars from {len(sources)} sources"],
        }

    return explainer_node


def make_question_generator_node(generator: QuestionGenerator, store: Store):
    def question_generator_node(state: dict) -> dict:
        student_id = state["student_id"]
        trace_id = state["trace_id"]
        topic = state["topic"]
        difficulty = state["difficulty"]
        count = int(state.get("count") or 3)
        questions = generator.generate(
            student_id=student_id, topic=topic, difficulty=difficulty, count=count
        )
        store.save_questions(questions)
        return {
            "response": {
                "questions": [to_student_view(q).model_dump() for q in questions],
                "trace_id": trace_id,
            },
            "logs": [f"[question_generator] generated {len(questions)} {difficulty} questions on {topic}"],
        }

    return question_generator_node


def make_grader_node(grader: Grader, store: Store):
    def grader_node(state: dict) -> dict:
        student_id = state["student_id"]
        trace_id = state["trace_id"]
        question_id = state["question_id"]
        answer = state.get("answer") or ""
        question = store.get_question(question_id)
        if question is None:
            raise QuestionNotFound(f"question {question_id} does not exist")
        attempts = int(state.get("grader_attempts", 0)) + 1
        try:
            grading = grader.grade(
                question=question, answer=answer, student_id=student_id, trace_id=trace_id
            )
        except GraderContractError as exc:
            return {
                "grader_attempts": attempts,
                "grader_error": str(exc),
                "question": question.model_dump(),
                "logs": [f"[grader] attempt {attempts} broke the contract: {exc}"],
            }
        return {
            "grader_attempts": attempts,
            "grader_error": None,
            "question": question.model_dump(),
            "grading": grading.model_dump(),
            "response": grading.model_dump(),
            "logs": [f"[grader] attempt {attempts}: {grading.score}/{grading.max_score}"],
        }

    return grader_node


def make_grader_repair_node(grader: Grader, store: Store):
    def grader_repair(state: dict) -> dict:
        # One more attempt with the same input; a service that is briefly broken
        # often answers correctly the second time. This is the single retry the
        # contract documentation asks the orchestrator for.
        question = Question.model_validate(state["question"])
        attempts = int(state.get("grader_attempts", 0)) + 1
        try:
            grading = grader.grade(
                question=question,
                answer=state.get("answer") or "",
                student_id=state["student_id"],
                trace_id=state["trace_id"],
            )
        except GraderContractError as exc:
            return {
                "grader_attempts": attempts,
                "grader_error": str(exc),
                "logs": [f"[grader_repair] attempt {attempts} still invalid: {exc}"],
            }
        return {
            "grader_attempts": attempts,
            "grader_error": None,
            "grading": grading.model_dump(),
            "response": grading.model_dump(),
            "logs": [f"[grader_repair] valid output: {grading.score}/{grading.max_score}"],
        }

    return grader_repair


def make_planner_node(planner: Planner):
    def planner_node(state: dict) -> dict:
        intent = state["intent"]
        student_id = state["student_id"]
        trace_id = state["trace_id"]
        if intent == "progress":
            progress = planner.progress(student_id, trace_id)
            return {
                "response": progress.model_dump(),
                "logs": [f"[planner] progress for {student_id}: {len(progress.topics)} topics"],
            }
        if intent == "quiz_submit":
            question = Question.model_validate(state["question"])
            grading = GraderOutput.model_validate(state["grading"])
            mastery = planner.record_graded_attempt(
                student_id=student_id,
                question=question,
                answer=state.get("answer") or "",
                grading=grading,
            )
            return {
                "mastery": mastery,
                "logs": [
                    f"[planner] {question.topic} mastery -> {mastery['mastery']} "
                    f"(attempt {mastery['attempts']})"
                ],
            }
        activity = planner.next_activity(student_id, trace_id)
        return {
            "response": activity.model_dump(),
            "logs": [f"[planner] next activity: {activity.activity.type} {activity.activity.topic}"],
        }

    return planner_node


def finalize(state: dict) -> dict:
    if not state.get("response"):
        return {"response": {}, "logs": ["[finalize] no response was produced"]}
    return {"logs": ["[finalize] response ready"]}
