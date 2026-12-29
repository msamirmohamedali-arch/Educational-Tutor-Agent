"""Graph construction.

    START -> supervisor -> {explainer | question_generator | grader | planner}
    explainer / question_generator / planner -> finalize -> END
    grader -> (validate) -> planner | grader_repair -> planner | finalize

The graph is compiled once at startup with a checkpointer, so a student's thread
keeps its conversation history between requests.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .nodes import (
    finalize,
    make_explainer_node,
    make_grader_node,
    make_grader_repair_node,
    make_planner_node,
    make_question_generator_node,
    make_supervisor,
)
from .routing import make_route_after_grader, route_after_repair, route_from_supervisor
from .state import TutorState


def build_graph(runtime, checkpointer):
    workflow = StateGraph(TutorState)

    workflow.add_node("supervisor", make_supervisor())
    workflow.add_node("explainer", make_explainer_node(runtime.explainer, runtime.store))
    workflow.add_node(
        "question_generator", make_question_generator_node(runtime.generator, runtime.store)
    )
    workflow.add_node("grader", make_grader_node(runtime.grader, runtime.store))
    workflow.add_node("grader_repair", make_grader_repair_node(runtime.grader, runtime.store))
    workflow.add_node("planner", make_planner_node(runtime.planner))
    workflow.add_node("finalize", finalize)

    workflow.add_edge(START, "supervisor")
    workflow.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "explainer": "explainer",
            "question_generator": "question_generator",
            "grader": "grader",
            "planner": "planner",
            "unsupported": "finalize",
        },
    )
    workflow.add_edge("explainer", "finalize")
    workflow.add_edge("question_generator", "finalize")
    workflow.add_conditional_edges(
        "grader",
        make_route_after_grader(int(getattr(runtime.settings, "grader_attempts", 2))),
        {"planner": "planner", "grader_repair": "grader_repair", "finalize": "finalize"},
    )
    workflow.add_conditional_edges(
        "grader_repair", route_after_repair, {"planner": "planner", "finalize": "finalize"}
    )
    workflow.add_edge("planner", "finalize")
    workflow.add_edge("finalize", END)

    return workflow.compile(checkpointer=checkpointer)
