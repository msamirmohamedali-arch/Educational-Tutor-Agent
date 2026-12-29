"""Retrieval adapter.

`Retriever.retrieve()` is the seam between the backend and the RAG pipeline
(Hana's work package). Two implementations:

  HttpRetriever     calls her service: POST {RAG_BASE_URL}/retrieve
  FixtureRetriever  keyword search over the demo notes in fixtures.py

The HTTP contract is in docs/backend.md: request {"query", "topic", "k"} and
response {"chunks": [{"doc", "page", "text", "score"}]}. Field aliases are
accepted so a service that returns "source"/"content"/"results" still works.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import httpx

from ..errors import UpstreamError
from .fixtures import DEMO_CORPUS, TOPIC_ALIASES

log = logging.getLogger("tutor.rag")

_WORD = re.compile(r"[a-z0-9_]+")


@dataclass
class Chunk:
    doc: str
    page: int
    text: str
    score: float = 0.0


class Retriever:
    name = "base"

    def retrieve(self, query: str, topic: str | None = None, k: int = 4) -> list[Chunk]:  # pragma: no cover
        raise NotImplementedError


def _tokens(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


class FixtureRetriever(Retriever):
    name = "demo_fixture"

    def retrieve(self, query: str, topic: str | None = None, k: int = 4) -> list[Chunk]:
        query_tokens = _tokens(query)
        for alias in TOPIC_ALIASES.get(topic or "", []):
            if alias in query.lower():
                query_tokens.add(alias)
        scored: list[Chunk] = []
        for row in DEMO_CORPUS:
            if topic and row["topic"] != topic:
                continue
            chunk_tokens = _tokens(row["text"])
            overlap = len(query_tokens & chunk_tokens)
            if overlap == 0:
                continue
            scored.append(Chunk(doc=row["doc"], page=row["page"], text=row["text"], score=round(overlap / max(len(query_tokens), 1), 4)))
        scored.sort(key=lambda c: (-c.score, c.doc, c.page))
        return scored[:k]


class HttpRetriever(Retriever):
    name = "http"

    def __init__(self, base_url: str, timeout: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def retrieve(self, query: str, topic: str | None = None, k: int = 4) -> list[Chunk]:
        payload = {"query": query, "topic": topic, "k": k}
        try:
            response = httpx.post(f"{self.base_url}/retrieve", json=payload, timeout=self.timeout)
            response.raise_for_status()
            body = response.json()
        except Exception as exc:
            raise UpstreamError(f"retrieval service failed: {exc}") from exc
        rows = body.get("chunks") or body.get("results") or []
        chunks: list[Chunk] = []
        for row in rows:
            try:
                chunks.append(
                    Chunk(
                        doc=str(row.get("doc") or row.get("source") or row.get("document")),
                        page=int(row.get("page") or row.get("page_number") or 0),
                        text=str(row.get("text") or row.get("content") or ""),
                        score=float(row.get("score") or 0.0),
                    )
                )
            except (TypeError, ValueError) as exc:
                raise UpstreamError(f"retrieval service returned a malformed chunk: {exc}") from exc
        if not chunks:
            log.info("retrieval service returned no chunks for query=%r topic=%r", query, topic)
        return chunks[:k]


def build_retriever(base_url: str, timeout: float) -> Retriever:
    if base_url:
        log.info("using HTTP retriever at %s", base_url)
        return HttpRetriever(base_url, timeout)
    log.info("using demo fixture retriever (set RAG_BASE_URL to use the RAG pipeline)")
    return FixtureRetriever()
