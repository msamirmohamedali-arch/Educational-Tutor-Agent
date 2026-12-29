"""Generic questions for a course that has no template bank.

A course added through the Course Library has no hand-written question bank and
no hand-written rubric. This module builds questions from the course material
itself: it asks the retrieval service for chunks of that course, then turns a
retrieved passage into a question whose reference answer and rubric criteria are
the passage's own key terms.

It is a fallback, not a replacement for Noureen's Question Generator. The
questions are only as good as the retrieval behind them, they cannot ask for an
algorithm trace the way the taught-topic templates do, and their rubric is
keyword coverage. Every question it builds carries
`origin="course_retrieval"`, so the UI, the grader and any evaluation can tell it
apart from a real generated question, and every `source_refs` entry names the
document and page the question came from.

Nothing here invents content: if retrieval returns no chunk for the course, the
generator raises instead of producing a question.
"""
from __future__ import annotations

import logging
import re
import uuid
from typing import Protocol

from contracts.models import Criterion, Question, Rubric, SourceRef

from ..errors import UpstreamError
from ..rag.client import Chunk, Retriever

log = logging.getLogger("tutor.course_questions")

MAX_SCORE = 10
CRITERIA_BY_DIFFICULTY = {"easy": 2, "medium": 3, "hard": 4}

_WORD = re.compile(r"[A-Za-z][A-Za-z0-9_'-]{3,}")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")

# Words that carry no course content. Kept short on purpose: the point is to find
# the terms the passage is actually about, not to be a full NLP pipeline.
STOPWORDS = {
    "about", "above", "after", "again", "against", "also", "among", "another", "because", "been",
    "before", "being", "below", "between", "both", "cannot", "could", "does", "doing", "down",
    "during", "each", "every", "from", "further", "have", "having", "here", "into", "itself",
    "just", "like", "more", "most", "much", "must", "only", "other", "others", "over", "same",
    "should", "some", "such", "than", "that", "their", "them", "then", "there", "these", "they",
    "this", "those", "through", "under", "until", "very", "were", "what", "when", "where", "which",
    "while", "will", "with", "within", "without", "would", "your", "yours", "using", "used", "use",
    "example", "examples", "figure", "table", "chapter", "section", "slide", "lecture", "course",
    "student", "students", "lectures", "material", "materials", "page", "pages",
}


def key_terms(text: str, limit: int, min_count: int = 1) -> list[str]:
    """The `limit` most repeated content words in `text`, most frequent first.

    Deterministic for a given text, limit and min_count: the grader recomputes the
    same list from the stored reference answer to know which term each rubric
    criterion is about, so the defaults matter more than they look.
    """
    counts: dict[str, int] = {}
    surface: dict[str, str] = {}
    order: dict[str, int] = {}
    for position, word in enumerate(_WORD.findall(text)):
        token = word.lower().strip("'-")
        if len(token) < 4 or token in STOPWORDS or token.isdigit():
            continue
        counts[token] = counts.get(token, 0) + 1
        surface.setdefault(token, word)
        order.setdefault(token, position)
    ranked = [t for t in sorted(counts, key=lambda t: (-counts[t], order[t])) if counts[t] >= min_count]
    return [surface[t] for t in ranked[:limit]]


def _sentences(text: str) -> list[str]:
    parts = [s.strip() for s in _SENTENCE.split(text.strip()) if s.strip()]
    return parts or [text.strip()]


def _split_points(total: int, count: int) -> list[int]:
    """Split `total` points over `count` criteria, remainder to the earliest ones."""
    base, extra = divmod(total, count)
    return [base + (1 if i < extra else 0) for i in range(count)]


class QuestionGenerator(Protocol):
    name: str

    def generate(self, *, student_id: str, topic: str, difficulty: str, count: int) -> list[Question]: ...


class CourseQuestionGenerator:
    """Builds questions from retrieved passages of a course added to the library."""

    name = "course_retrieval"

    def __init__(self, retriever: Retriever, k: int = 4) -> None:
        self.retriever = retriever
        self.k = k

    # -- retrieval -----------------------------------------------------------
    def _query(self, topic: str) -> str:
        return " ".join(part for part in re.split(r"[_-]+", topic) if part) or topic

    def _chunks(self, topic: str) -> list[Chunk]:
        """Chunks for the course, widened from the course name to its own terms.

        Retrieval is keyword based, so the course name alone often matches only the
        first passage. When that happens the generator asks again with the terms of
        the passage it did get, which keeps the second round grounded in the course
        material instead of in words this module made up.
        """
        query = self._query(topic)
        chunks = [c for c in self.retriever.retrieve(query, topic=topic, k=max(self.k, 4)) if c.text.strip()]
        if not chunks:
            raise UpstreamError(
                f"no indexed course material matched '{query}' in course '{topic}': add a lecture to "
                f"that course in the Course Library, or check that the course has indexed text"
            )
        if len(chunks) < 2:
            wider = " ".join(key_terms(chunks[0].text, 6, min_count=2)) or " ".join(key_terms(chunks[0].text, 6))
            if wider:
                seen = {(c.doc, c.page, c.text) for c in chunks}
                for extra in self.retriever.retrieve(wider, topic=topic, k=max(self.k, 4)):
                    key = (extra.doc, extra.page, extra.text)
                    if extra.text.strip() and key not in seen:
                        seen.add(key)
                        chunks.append(extra)
        return chunks

    # -- builders ------------------------------------------------------------
    def _cloze(self, chunk: Chunk, topic: str, term: str, difficulty: str = "easy") -> Question:
        candidates = [s for s in _sentences(chunk.text) if term.lower() in s.lower()]
        # A heading ("Lecture 2: learning rate and momentum") makes a poor blank, so
        # prefer a full sentence and fall back only when the passage has none.
        usable = [
            s for s in candidates
            if len(s.split()) >= 8 and not re.match(r"^(lecture|chapter|course|slide|section|unit)\b", s, re.I)
        ]
        sentence = (usable or candidates or [chunk.text])[0]
        pattern = re.compile(re.escape(term), re.IGNORECASE)
        prompt = (
            "Fill in the blank with the term this course uses: "
            f"\"{pattern.sub('______', sentence, count=1)}\""
        )
        return Question(
            question_id=f"q_{topic[:8]}_{uuid.uuid4().hex[:8]}",
            topic=topic,
            subtopic="course_material_term",
            difficulty=difficulty,
            type="short_answer",
            prompt=prompt,
            reference_answer=term,
            rubric=Rubric(
                max_score=MAX_SCORE,
                criteria=[
                    Criterion(id="term", description=f"The answer gives the missing term '{term}'.", points=MAX_SCORE)
                ],
            ),
            misconception_hints=["other"],
            source_refs=[SourceRef(doc=chunk.doc, page=max(chunk.page, 1))],
            origin="course_retrieval",
        )

    def _explain(self, chunk: Chunk, topic: str, term: str, difficulty: str) -> Question:
        sentences = [s for s in _sentences(chunk.text) if term.lower() in s.lower()]
        passage = " ".join(sentences) if sentences else chunk.text
        wanted = CRITERIA_BY_DIFFICULTY.get(difficulty, 3)
        terms = key_terms(passage, wanted)
        if not terms:
            # No usable terms in the passage: fall back to the cloze builder, which
            # needs only the one term the prompt already names.
            return self._cloze(chunk, topic, term, difficulty)
        points = _split_points(MAX_SCORE, len(terms))
        criteria = [
            Criterion(id=f"k{i + 1}", description=f"The answer mentions '{t}'.", points=points[i])
            for i, t in enumerate(terms)
        ]
        prompt = (
            f"In one or two sentences, explain '{term}' as this course presents it."
        )
        return Question(
            question_id=f"q_{topic[:8]}_{uuid.uuid4().hex[:8]}",
            topic=topic,
            subtopic="course_material_explain",
            difficulty=difficulty,
            type="explain",
            prompt=prompt,
            reference_answer=passage,
            rubric=Rubric(max_score=MAX_SCORE, criteria=criteria),
            misconception_hints=["other"],
            source_refs=[SourceRef(doc=chunk.doc, page=max(chunk.page, 1))],
            origin="course_retrieval",
        )

    # -- public API ----------------------------------------------------------
    def generate(self, *, student_id: str, topic: str, difficulty: str, count: int) -> list[Question]:
        chunks = self._chunks(topic)
        questions: list[Question] = []
        for index in range(count):
            chunk = chunks[index % len(chunks)]
            # A fill-in-the-blank term should be one the passage actually repeats;
            # a word that appears once is usually a title or a proper noun.
            terms = key_terms(chunk.text, 8, min_count=2) or key_terms(chunk.text, 8)
            if not terms:
                raise UpstreamError(
                    f"the retrieved material for course '{topic}' ({chunk.doc} page {chunk.page}) "
                    f"has no usable terms to build a question from"
                )
            term = terms[index % len(terms)]
            if index % 2 == 0:
                questions.append(self._cloze(chunk, topic, term, difficulty))
            else:
                questions.append(self._explain(chunk, topic, term, difficulty))
        log.info(
            "generated %s generic questions for course=%s difficulty=%s student=%s from %s chunks",
            len(questions), topic, difficulty, student_id, len(chunks),
        )
        return questions
