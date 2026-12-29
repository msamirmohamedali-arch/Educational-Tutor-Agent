"""Routing rules for the tutor graph.

The supervisor is deterministic: it maps the request intent to one specialist
and never does the work itself. The grader is followed by a validation edge,
because docs/api-contracts.md requires the orchestrator to check Grader output
and retry once when it breaks the contract.
"""
from __future__ import annotations

INTENT_TO_NODE = {
    "ask": "explainer",
    "quiz_generate": "question_generator",
    "quiz_submit": "grader",
    "progress": "planner",
    "next_activity": "planner",
}


def route_from_supervisor(state: dict) -> str:
    return state.get("route") or INTENT_TO_NODE.get(state.get("intent", ""), "unsupported")


def make_route_after_grader(max_attempts: int = 2):
    def route_after_grader(state: dict) -> str:
        if not state.get("grader_error"):
            return "planner"
        if int(state.get("grader_attempts", 0)) < max_attempts:
            return "grader_repair"
        return "finalize"

    return route_after_grader


def route_after_repair(state: dict) -> str:
    return "finalize" if state.get("grader_error") else "planner"
