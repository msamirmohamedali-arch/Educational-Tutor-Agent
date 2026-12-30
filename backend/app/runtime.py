"""Builds everything the API needs once, at startup."""
from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from .agents.explainer import Explainer
from .agents.grader import build_grader
from .agents.llm import build_llm
from .agents.planner import Planner
from .agents.question_generator import build_question_generator
from .config import Settings
from .graph.build import build_graph
from .rag.client import build_retriever
from .store.factory import build_store

log = logging.getLogger("tutor.runtime")


def build_checkpointer(settings: Settings):
    if settings.checkpoint_backend == "memory":
        from langgraph.checkpoint.memory import InMemorySaver

        log.info("graph checkpointer: in memory")
        return InMemorySaver()

    from langgraph.checkpoint.sqlite import SqliteSaver

    path = Path(settings.checkpoint_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), check_same_thread=False)
    saver = SqliteSaver(connection)
    saver.setup()
    log.info("graph checkpointer: sqlite at %s", path)
    return saver


@dataclass
class Runtime:
    settings: Settings
    store: object
    retriever: object
    llm: object
    explainer: Explainer
    generator: object
    grader: object
    planner: Planner
    graph: object
    _closers: list = field(default_factory=list)

    def components(self) -> dict:
        return {
            "store": type(self.store).__name__,
            "retriever": getattr(self.retriever, "name", type(self.retriever).__name__),
            "llm": getattr(self.llm, "name", type(self.llm).__name__),
            "question_generator": getattr(self.generator, "name", type(self.generator).__name__),
            "grader": getattr(self.grader, "name", type(self.grader).__name__),
        }

    def close(self) -> None:
        try:
            self.store.close()
        except Exception:  # pragma: no cover - shutdown best effort
            log.exception("failed to close the store")


def build_runtime(settings: Settings) -> Runtime:
    store = build_store(settings)
    retriever = build_retriever(settings.rag_base_url, settings.adapter_timeout)
    llm = build_llm(
        settings.llm_provider, settings.llm_base_url, settings.llm_model,
        settings.llm_api_key, settings.llm_timeout,
    )
    explainer = Explainer(retriever, llm, k=settings.retrieval_k, history_turns=settings.history_turns)
    generator = build_question_generator(
        settings.question_generator_base_url, settings.adapter_timeout, retriever, settings.retrieval_k,
        external_all_topics=settings.question_generator_all_topics
    )
    grader = build_grader(settings.grader_base_url, settings.adapter_timeout)
    planner = Planner(store)
    checkpointer = build_checkpointer(settings)

    runtime = Runtime(
        settings=settings,
        store=store,
        retriever=retriever,
        llm=llm,
        explainer=explainer,
        generator=generator,
        grader=grader,
        planner=planner,
        graph=None,
    )
    runtime.graph = build_graph(runtime, checkpointer)
    log.info("runtime ready: %s", runtime.components())
    return runtime
