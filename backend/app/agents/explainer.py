"""Explainer agent: answers a student question from retrieved course material.

Retrieval is the RAG pipeline (Hana). Composition is either a configured model
or, with no model, an extractive answer that quotes the retrieved passages and
cites them. Both paths use only what retrieval returned, so an answer can never
claim course material that was not retrieved.
"""
from __future__ import annotations

import logging

from contracts.models import SourceRef

from ..rag.client import Chunk, Retriever
from .llm import LLM

log = logging.getLogger("tutor.explainer")

SYSTEM = (
    "You are a patient teaching assistant for a computer science course. Answer the student's "
    "question using only the course passages provided. Cite each claim with the passage label in "
    "square brackets, for example [lecture3.pdf p.7]. If the passages do not answer the question, "
    "say so plainly instead of guessing. Keep the answer under 200 words."
)

TOPIC_PHRASE = {
    "sorting": "sorting",
    "graph_traversal": "graph traversal",
    "gradient_descent": "gradient descent",
}


def _trim(text: str, limit: int = 700) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "..."


class Explainer:
    name = "explainer"

    def __init__(self, retriever: Retriever, llm: LLM, *, k: int = 4, history_turns: int = 6) -> None:
        self.retriever = retriever
        self.llm = llm
        self.k = k
        self.history_turns = history_turns

    def answer(
        self,
        *,
        student_id: str,
        message: str,
        topic: str | None,
        history: list[dict] | None = None,
    ) -> tuple[str, list[SourceRef]]:
        chunks = self.retriever.retrieve(message, topic=topic, k=self.k)
        sources = [SourceRef(doc=c.doc, page=max(c.page, 1)) for c in chunks]

        if not chunks:
            subject = TOPIC_PHRASE.get(topic or "", "that topic")
            return (
                f"I could not find anything about {subject} in the course material I can search yet. "
                "Try rephrasing the question, or ask for a practice question so we can check what you know.",
                [],
            )

        if self.llm.available:
            answer = self._compose_with_model(message, chunks, history or [])
            if answer:
                return answer, sources
            log.warning("model returned an empty answer; falling back to the extractive answer")

        return self._compose_extractive(message, chunks), sources

    # -- composition ---------------------------------------------------------
    def _compose_extractive(self, message: str, chunks: list[Chunk]) -> str:
        parts = [f"Here is what the course material says, in its own words:"]
        for chunk in chunks:
            parts.append(f"[{chunk.doc} p.{max(chunk.page, 1)}] {_trim(chunk.text)}")
        parts.append(
            "If you want to check your understanding, ask me for a practice question on this topic "
            "and I will grade your answer against the rubric."
        )
        return "\n\n".join(parts)

    def _compose_with_model(self, message: str, chunks: list[Chunk], history: list[dict]) -> str:
        passages = "\n\n".join(
            f"[{c.doc} p.{max(c.page, 1)}] {_trim(c.text, 900)}" for c in chunks
        )
        convo = ""
        if history:
            recent = history[-self.history_turns :]
            convo = "Earlier in this conversation:\n" + "\n".join(
                f"{turn.get('role', 'student')}: {turn.get('content', '')}" for turn in recent
            ) + "\n\n"
        prompt = f"{convo}Course passages:\n{passages}\n\nStudent question: {message}"
        try:
            return self.llm.complete(SYSTEM, prompt)
        except Exception:
            log.exception("model call failed; using the extractive answer")
            return ""
