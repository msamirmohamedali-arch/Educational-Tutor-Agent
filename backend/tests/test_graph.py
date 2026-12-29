"""Graph behaviour: routing, the grader validation loop and thread memory."""
from __future__ import annotations

import pytest
from contracts.models import GraderOutput

from app.agents.grader import GraderContractError, LocalGrader
from app.config import Settings
from app.graph.build import build_graph
from app.graph.routing import make_route_after_grader, route_from_supervisor
from app.runtime import build_runtime


def _config(student: str) -> dict:
    return {"configurable": {"thread_id": f"student:{student}"}}


def test_supervisor_routes_each_intent():
    assert route_from_supervisor({"intent": "ask"}) == "explainer"
    assert route_from_supervisor({"intent": "quiz_generate"}) == "question_generator"
    assert route_from_supervisor({"intent": "quiz_submit"}) == "grader"
    assert route_from_supervisor({"intent": "progress"}) == "planner"
    assert route_from_supervisor({"intent": "next_activity"}) == "planner"


def test_unsupported_intent_finishes_without_a_response():
    runtime = build_runtime(Settings(store_backend="memory", checkpoint_backend="memory"))
    result = runtime.graph.invoke({"intent": "teleport", "student_id": "s_x", "trace_id": "t_x"},
                                  config=_config("s_x"))
    assert result["route"] == "unsupported"
    assert not result.get("response")


def test_grader_contract_failure_is_retried_once():
    runtime = build_runtime(Settings(store_backend="memory", checkpoint_backend="memory"))
    question = runtime.generator.generate(
        student_id="s_retry", topic="sorting", difficulty="easy", count=1
    )[0]
    runtime.store.save_questions([question])

    class FlakyGrader:
        name = "flaky"
        calls = 0

        def grade(self, *, question, answer, student_id, trace_id):
            FlakyGrader.calls += 1
            if FlakyGrader.calls == 1:
                raise GraderContractError("score did not match the criteria")
            return LocalGrader().grade(
                question=question, answer=answer, student_id=student_id, trace_id=trace_id
            )

    runtime.grader = FlakyGrader()
    from langgraph.checkpoint.memory import InMemorySaver

    runtime.graph = build_graph(runtime, InMemorySaver())

    result = runtime.graph.invoke(
        {
            "intent": "quiz_submit",
            "student_id": "s_retry",
            "trace_id": "t_retry",
            "question_id": question.question_id,
            "answer": "the biggest element ends up at the end",
        },
        config=_config("s_retry"),
    )
    assert FlakyGrader.calls == 2, "the orchestrator must retry a broken grader output once"
    assert result["grader_attempts"] == 2
    assert result["grader_error"] is None
    GraderOutput.model_validate(result["response"])


def test_grader_that_keeps_failing_stops_after_the_budget():
    runtime = build_runtime(Settings(store_backend="memory", checkpoint_backend="memory"))
    question = runtime.generator.generate(
        student_id="s_bad_grader", topic="sorting", difficulty="easy", count=1
    )[0]
    runtime.store.save_questions([question])

    class BrokenGrader:
        name = "broken"
        calls = 0

        def grade(self, *, question, answer, student_id, trace_id):
            BrokenGrader.calls += 1
            raise GraderContractError("always invalid")

    runtime.grader = BrokenGrader()
    from langgraph.checkpoint.memory import InMemorySaver

    runtime.graph = build_graph(runtime, InMemorySaver())
    result = runtime.graph.invoke(
        {
            "intent": "quiz_submit",
            "student_id": "s_bad_grader",
            "trace_id": "t_bad",
            "question_id": question.question_id,
            "answer": "anything",
        },
        config=_config("s_bad_grader"),
    )
    assert BrokenGrader.calls == 2
    assert result["grader_error"]


def test_thread_memory_keeps_the_conversation():
    runtime = build_runtime(Settings(store_backend="memory", checkpoint_backend="memory"))
    first = runtime.graph.invoke(
        {"intent": "ask", "student_id": "s_mem", "trace_id": "t1", "message": "what is bubble sort?",
         "topic": "sorting"},
        config=_config("s_mem"),
    )
    assert len(first["history"]) == 2
    second = runtime.graph.invoke(
        {"intent": "ask", "student_id": "s_mem", "trace_id": "t2", "message": "and merge sort?",
         "topic": "sorting"},
        config=_config("s_mem"),
    )
    assert len(second["history"]) == 4, "the checkpoint must carry the earlier turns"
    assert second["history"][0]["content"] == "what is bubble sort?"
