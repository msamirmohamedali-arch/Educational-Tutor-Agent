"""Grader agent.

`LocalGrader` is a deterministic rubric grader: it scores each rubric criterion
from the overlap between the student's answer and the reference answer, keeps
score equal to the sum of awarded points, sets is_correct at the 70% rule, and
tags misconceptions from a small rule table. It exists so the pipeline runs
end to end; Noureen owns the real Grader, its rubrics and its evaluation.

`HttpGrader` calls her service and validates the response against
`contracts.models.GraderOutput`. A response that breaks the contract raises
`GraderContractError`, which the graph answers with one retry, as
docs/api-contracts.md requires ("the orchestrator validates Grader output and
retries on failure").
"""
from __future__ import annotations

import logging
import re
from typing import Protocol

import httpx
from contracts.models import (
    PASS_THRESHOLD,
    CriterionResult,
    GraderOutput,
    Question,
)

from ..errors import UpstreamError, InvalidInput
from .course_questions import key_terms

log = logging.getLogger("tutor.grader")

_TOKEN = re.compile(r"[a-z0-9_]+(?:\^[0-9]+)?")
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "of", "to", "in", "on",
    "at", "for", "with", "and", "or", "but", "if", "then", "than", "that", "this", "these", "those",
    "it", "its", "as", "by", "from", "so", "we", "you", "your", "can", "may", "will", "would",
    "should", "must", "not", "no", "do", "does", "did", "has", "have", "had", "each", "every",
    "one", "two", "which", "what", "when", "how", "why", "into", "over", "under", "more", "less",
    "shows", "show", "given", "state", "states", "explain", "explains", "describe",
    "describes", "correct", "correctly", "answer", "answers", "question", "student",
    "after", "before", "then", "only", "first", "second", "third", "last", "next", "same",
    "other", "also", "such", "using", "used", "use", "part", "parts", "step", "steps",
    "still", "least", "must", "reaches", "reached", "names", "notes", "gives", "mentions",
}


class GraderContractError(UpstreamError):
    code = "UPSTREAM_ERROR"


def _stem(token: str) -> str:
    """Very light suffix stripping so "moves", "moved" and "move" count as one word."""
    for suffix in ("ing", "ed", "es", "s"):
        if len(token) > 4 and token.endswith(suffix):
            return token[: -len(suffix)]
    if len(token) > 5 and token.endswith("est"):
        return token[:-3]
    if len(token) > 5 and token.endswith("er"):
        return token[:-2]
    return token


def _tokens(text: str) -> set[str]:
    return {
        _stem(t)
        for t in _TOKEN.findall(text.lower())
        if len(t) > 1 and t not in STOPWORDS
    }


def _numbers(text: str) -> set[str]:
    return set(_NUMBER.findall(text))


_ARRAY = re.compile(r"\[[^\]]*\]")


def _arrays(text: str) -> set[str]:
    return {"".join(a.split()) for a in _ARRAY.findall(text)}


def _coverage(expected: set[str], got: set[str]) -> float:
    if not expected:
        return 0.0
    return len(expected & got) / len(expected)


def _covers(answer: str, expected: str) -> bool:
    """True when the answer contains the expected word or phrase, ignoring case and suffixes."""
    want = _tokens(expected)
    if want and want <= _tokens(answer):
        return True
    phrase = " ".join(expected.lower().split())
    return bool(phrase) and phrase in " ".join(answer.lower().split())


class Grader(Protocol):
    name: str

    def grade(self, *, question: Question, answer: str, student_id: str, trace_id: str) -> GraderOutput: ...


# --------------------------------------------------------------------------
# misconception heuristics
# --------------------------------------------------------------------------
def _misconception_tags(question: Question, answer: str, score: int) -> list[str]:
    """Only tag an answer that did not pass: a correct answer needs no repair."""
    if score >= PASS_THRESHOLD * question.rubric.max_score:
        return []
    text = answer.lower()
    tags: list[str] = []
    allowed = set(question.misconception_hints) | {"other"}

    def add(tag: str) -> None:
        if tag in allowed and tag not in tags:
            tags.append(tag)

    if question.topic == "sorting":
        if re.search(r"best case.*(n\^2|n2|n squared|quadratic)", text) or re.search(
            r"(bubble|insertion) sort.*n log n.*best", text
        ):
            add("confuses_best_worst_case")
        if ("merge sort" in text and "not stable" in text) or ("quicksort" in text and "stable" in text and "not" not in text):
            add("confuses_merge_and_quick")
        if "swap" in text and "comparison" not in text:
            add("swaps_vs_comparisons")
    elif question.topic == "graph_traversal":
        if "stack" in text and ("bfs" in text or "breadth" in text):
            add("queue_stack_mixup")
        if ("dfs" in text or "depth" in text) and "shortest" in text and "not" not in text and "does not" not in text:
            add("assumes_dfs_shortest_path")
        if "visited" in text and re.search(r"(don't|do not|doesn't|no) need", text):
            add("ignores_visited_set")
    elif question.topic == "gradient_descent":
        if re.search(r"(add|plus|\+) (the )?gradient", text) or "w + learning" in text:
            add("wrong_gradient_direction")
        if "larger learning rate" in text and "faster" in text and "diverge" not in text:
            add("wrong_lr_effect")
        if "momentum" in text and ("same as" in text or "resets" in text):
            add("momentum_misunderstood")
        if ("sgd" in text or "stochastic" in text) and re.search(r"(whole|entire|all) (dataset|training set|data)", text):
            add("sgd_vs_batch_confused")
    return tags


# --------------------------------------------------------------------------
# local grader
# --------------------------------------------------------------------------
class LocalGrader:
    name = "local"

    def grade(self, *, question: Question, answer: str, student_id: str, trace_id: str) -> GraderOutput:
        cleaned = " ".join((answer or "").split())
        if question.origin == "course_retrieval":
            return self._grade_course_question(question, cleaned, student_id, trace_id)
        if question.type == "mcq":
            results, score, feedback = self._grade_mcq(question, cleaned)
        elif len(cleaned) < 2:
            results, score = self._zero(question), 0
            feedback = "No answer was submitted, so no points could be awarded."
        else:
            results, score, feedback = self._grade_text(question, cleaned)

        max_score = question.rubric.max_score
        return GraderOutput(
            question_id=question.question_id,
            student_id=student_id,
            score=score,
            max_score=max_score,
            is_correct=score >= PASS_THRESHOLD * max_score,
            criteria_results=results,
            feedback=feedback,
            misconception_tags=_misconception_tags(question, cleaned, score),
            graded_by="local_rubric",
            trace_id=trace_id,
        )

    # -- generic course questions --------------------------------------------
    def _grade_course_question(self, question: Question, answer: str, student_id: str,
                               trace_id: str) -> GraderOutput:
        """Score a course-retrieval question by keyword coverage of its passage.

        The question carries the retrieved passage as its reference answer, and its
        rubric criteria were built from that passage's key terms in order, so the
        terms are recomputed here with the same function to know which criterion is
        about which term. Nothing is invented: every point comes from a term the
        course material actually uses.
        """
        max_score = question.rubric.max_score
        source = question.source_refs[0] if question.source_refs else None
        where = f"{source.doc} page {source.page}" if source else "the retrieved course passage"

        if not answer:
            return GraderOutput(
                question_id=question.question_id,
                student_id=student_id,
                score=0,
                max_score=max_score,
                is_correct=False,
                criteria_results=self._zero(question),
                feedback=(
                    f"No answer was submitted, so nothing could be matched against {where}. "
                    "This question comes from the generic course-retrieval path."
                ),
                misconception_tags=[],
                graded_by="course_retrieval_overlap",
                trace_id=trace_id,
            )

        terms = key_terms(question.reference_answer, len(question.rubric.criteria))
        got = _tokens(answer)
        results: list[CriterionResult] = []
        missing: list[str] = []
        for index, criterion in enumerate(question.rubric.criteria):
            if criterion.id == "term":
                label = question.reference_answer
                covered = _covers(answer, label)
                comment = (
                    f"Gives the missing term '{label}'." if covered
                    else f"Does not give the term the passage uses: '{label}'."
                )
            else:
                label = terms[index] if index < len(terms) else ""
                covered = bool(label) and (label.lower() in got or _covers(answer, label))
                comment = f"Mentions '{label}'." if covered else f"Does not mention '{label}'."
            if not covered and label:
                missing.append(label)
            results.append(
                CriterionResult(
                    id=criterion.id,
                    points_awarded=criterion.points if covered else 0,
                    max_points=criterion.points,
                    comment=comment,
                )
            )

        score = sum(r.points_awarded for r in results)
        is_correct = score >= PASS_THRESHOLD * max_score
        note = (
            f"Scored {score}/{max_score} against {where} by keyword coverage. This is the generic "
            "course-retrieval grader, not the rubric grader: it checks whether the answer uses the "
            "terms the course material uses, and it cannot judge reasoning or wording."
        )
        if missing:
            note += " The answer did not use: " + ", ".join(dict.fromkeys(missing)) + "."
        return GraderOutput(
            question_id=question.question_id,
            student_id=student_id,
            score=score,
            max_score=max_score,
            is_correct=is_correct,
            criteria_results=results,
            feedback=note,
            misconception_tags=[] if is_correct else ["other"],
            graded_by="course_retrieval_overlap",
            trace_id=trace_id,
        )

    @staticmethod
    def _zero(question: Question) -> list[CriterionResult]:
        return [
            CriterionResult(id=c.id, points_awarded=0, max_points=c.points, comment=f"Not addressed: {c.description}.")
            for c in question.rubric.criteria
        ]

    def _grade_mcq(self, question: Question, answer: str) -> tuple[list[CriterionResult], int, str]:
        options = question.options or []
        chosen = None
        letter = answer.strip().upper()[:1]
        if len(answer.strip()) == 1 and letter.isalpha() and "A" <= letter <= "Z":
            index = ord(letter) - ord("A")
            if 0 <= index < len(options):
                chosen = options[index]
        if chosen is None:
            for option in options:
                if answer.strip().lower() == option.strip().lower():
                    chosen = option
                    break
        if chosen is None:
            for option in options:
                if option.strip().lower() in answer.lower():
                    chosen = option
                    break

        criteria = question.rubric.criteria
        correct = chosen is not None and chosen.strip().lower() == question.reference_answer.strip().lower()
        results = [
            CriterionResult(
                id=c.id,
                points_awarded=c.points if correct else 0,
                max_points=c.points,
                comment="Correct option." if correct else f"Expected: {question.reference_answer}",
            )
            for c in criteria
        ]
        score = sum(r.points_awarded for r in results)
        feedback = (
            "Correct. " if correct else f"Not quite. The correct option is: {question.reference_answer}. "
        ) + "Review the passage this question came from and try the next one."
        return results, score, feedback

    def _grade_text(self, question: Question, answer: str) -> tuple[list[CriterionResult], int, str]:
        reference = question.reference_answer
        expected = _tokens(reference)
        got = _tokens(answer)
        expected_numbers = _numbers(reference)
        got_numbers = _numbers(answer)
        expected_arrays = _arrays(reference)
        got_arrays = _arrays(answer)

        token_cov = _coverage(expected, got)
        number_cov = _coverage(expected_numbers, got_numbers)
        array_cov = _coverage(expected_arrays, got_arrays)
        if expected_arrays:
            # A trace question lives or dies on the arrays it produces, so the
            # array match carries most of the weight and the prose words little.
            global_cov = 0.3 * token_cov + 0.1 * number_cov + 0.6 * array_cov
        elif expected_numbers:
            global_cov = 0.65 * token_cov + 0.35 * number_cov
        else:
            global_cov = token_cov
        # A very short answer cannot cover a rubric even if it hits the keywords.
        if len(got) < 3:
            global_cov *= 0.5

        results: list[CriterionResult] = []
        missing_notes: list[str] = []
        for criterion in question.rubric.criteria:
            terms = _tokens(criterion.description) & expected
            if terms:
                cov = 0.5 * global_cov + 0.5 * _coverage(terms, got)
                missing = sorted(terms - got)
            else:
                cov = global_cov
                missing = []
            if expected_arrays and "array" in criterion.description.lower():
                cov = 0.8 * array_cov + 0.2 * cov
            points = min(criterion.points, int(round(criterion.points * max(0.0, min(cov, 1.0)))))
            if points == criterion.points:
                comment = f"Covered: {criterion.description}."
            elif points == 0:
                comment = f"Missing: {criterion.description}."
                missing_notes.append(criterion.description)
            else:
                detail = f"; still missing: {', '.join(missing[:4])}" if missing else ""
                comment = f"Partly covered: {criterion.description}{detail}."
                missing_notes.append(criterion.description)
            results.append(
                CriterionResult(id=criterion.id, points_awarded=points, max_points=criterion.points, comment=comment)
            )

        score = sum(r.points_awarded for r in results)
        max_score = question.rubric.max_score
        if score == max_score:
            feedback = "Full marks: every rubric point is covered. Move on to a harder question on this topic."
        elif score >= PASS_THRESHOLD * max_score:
            feedback = (
                f"Passing at {score}/{max_score}. To reach full marks, add: "
                + "; ".join(dict.fromkeys(missing_notes))
                + "."
            )
        else:
            feedback = (
                f"{score}/{max_score}. The rubric still needs: "
                + "; ".join(dict.fromkeys(missing_notes))
                + f". Compare your answer with the reference: {reference}"
            )
        return results, score, feedback


# --------------------------------------------------------------------------
# remote grader
# --------------------------------------------------------------------------
class HttpGrader:
    """Noureen's grader: POST {base}/grade -> GraderOutput."""

    name = "http"

    def __init__(self, base_url: str, timeout: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def grade(self, *, question: Question, answer: str, student_id: str, trace_id: str) -> GraderOutput:
        payload = {
            "student_id": student_id,
            "trace_id": trace_id,
            "answer": answer,
            "question": question.model_dump(),
        }
        try:
            response = httpx.post(f"{self.base_url}/grade", json=payload, timeout=self.timeout)

            if response.status_code == 422:
                error = response.json().get("error", {})
                if error.get("code") == "UNTRUSTED_ANSWER":
                    raise InvalidInput(
                        error.get("message", "Invalid student answer"),
                        code="UNTRUSTED_ANSWER"
                    )

            response.raise_for_status()
            body = response.json()
        except InvalidInput:
            raise
        except Exception as exc:
            raise UpstreamError(f"grader service failed: {exc}") from exc
        try:
            body = {**body, "graded_by": "external_service"}
            return GraderOutput.model_validate(body)
        except Exception as exc:
            raise GraderContractError(f"grader output breaks the contract: {exc}") from exc


class RoutingGrader:
    """Generic course questions go to the local overlap grader, everything else to `primary`."""

    def __init__(self, primary: Grader, generic: Grader) -> None:
        self.primary = primary
        self.generic = generic

    @property
    def name(self) -> str:
        if self.primary is self.generic:
            return getattr(self.primary, "name", "local")
        return f"{getattr(self.primary, 'name', 'primary')}+course_overlap"

    def grade(self, *, question: Question, answer: str, student_id: str, trace_id: str) -> GraderOutput:
        if question.origin == "course_retrieval":
            return self.generic.grade(question=question, answer=answer, student_id=student_id, trace_id=trace_id)
        return self.primary.grade(question=question, answer=answer, student_id=student_id, trace_id=trace_id)


def build_grader(base_url: str, timeout: float) -> Grader:
    generic = LocalGrader()
    if base_url:
        log.info("using HTTP grader at %s", base_url)
        return RoutingGrader(HttpGrader(base_url, timeout), generic)
    log.info("using local rubric grader (set GRADER_BASE_URL for Noureen's service)")
    return RoutingGrader(generic, generic)
