"""Shared, checkpointed graph state.

One graph serves every endpoint. `intent` says which job this run is (ask,
quiz_generate, quiz_submit, progress, next_activity); the supervisor routes on
it, the specialist fills in its slice of the state, and `response` holds the
document the API returns.
"""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict


class TutorState(TypedDict, total=False):
    # request
    intent: str
    student_id: str
    trace_id: str
    message: str
    topic: str | None
    difficulty: str | None
    count: int
    question_id: str
    answer: str
    # conversation memory, appended per turn (checkpointed per student)
    history: Annotated[list[dict], operator.add]
    # routing and results
    route: str
    question: dict
    grading: dict
    mastery: dict
    response: dict
    grader_attempts: int
    grader_error: str | None
    logs: Annotated[list[str], operator.add]
