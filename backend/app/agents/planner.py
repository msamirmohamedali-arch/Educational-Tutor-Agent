"""Planner agent: mastery, progress and the next activity.

Mastery follows contracts/mastery.py exactly (0.3 exponential weighting, a new
student-topic pair starts at 0.5). The next-activity policy is written down in
docs/backend.md so the UI and the team can read what the numbers mean.

A topic is either one of the three taught topics or a course ID from the Course
Library, so progress and next-activity read whatever topics the student actually
has mastery rows for instead of assuming the fixed three.
"""
from __future__ import annotations

import logging

from contracts.mastery import INITIAL, update_mastery
from contracts.models import (
    Activity,
    GraderOutput,
    MisconceptionCount,
    NextActivityResponse,
    ProgressResponse,
    Question,
    TopicProgress,
)

from ..store.base import Store

log = logging.getLogger("tutor.planner")

TOPIC_ORDER = ("sorting", "graph_traversal", "gradient_descent")


class Planner:
    name = "planner"

    def __init__(self, store: Store) -> None:
        self.store = store

    # -- mastery -------------------------------------------------------------
    def record_graded_attempt(self, *, student_id: str, question: Question, answer: str,
                              grading: GraderOutput) -> dict:
        """Write the attempt, then move mastery for that topic."""
        attempt_id = self.store.record_attempt(
            student_id=student_id, question=question, answer=answer, grading=grading
        )
        rows = self.store.mastery(student_id)
        old = rows.get(question.topic)
        new_mastery = update_mastery(old.mastery if old else None, grading.score, grading.max_score)
        attempts = (old.attempts if old else 0) + 1
        self.store.set_mastery(student_id, question.topic, new_mastery, attempts)
        log.info(
            "student=%s topic=%s score=%s/%s mastery %s -> %s (attempt %s)",
            student_id, question.topic, grading.score, grading.max_score,
            round(old.mastery, 4) if old else INITIAL, new_mastery, attempts,
        )
        return {
            "attempt_id": attempt_id,
            "topic": question.topic,
            "mastery": new_mastery,
            "previous_mastery": old.mastery if old else None,
            "attempts": attempts,
        }

    # -- topic ordering ------------------------------------------------------
    @staticmethod
    def _ordered_topics(rows: dict) -> list[str]:
        """Taught topics first in their fixed order, then course topics alphabetically."""
        taught = [topic for topic in TOPIC_ORDER if topic in rows]
        return taught + sorted(topic for topic in rows if topic not in TOPIC_ORDER)

    # -- progress ------------------------------------------------------------
    def progress(self, student_id: str, trace_id: str) -> ProgressResponse:
        rows = self.store.mastery(student_id)
        topics = [
            TopicProgress(topic=topic, mastery=round(rows[topic].mastery, 4), attempts=rows[topic].attempts)
            for topic in self._ordered_topics(rows)
        ]
        counts = self.store.misconception_counts(student_id, limit=5)
        return ProgressResponse(
            student_id=student_id,
            topics=topics,
            top_misconceptions=[MisconceptionCount(tag=tag, count=count) for tag, count in counts],
            trace_id=trace_id,
        )

    # -- next activity -------------------------------------------------------
    def next_activity(self, student_id: str, trace_id: str) -> NextActivityResponse:
        rows = self.store.mastery(student_id)
        # Work on the weakest topic the student has actually attempted; with no
        # attempts at all, start with an explanation of the first taught topic.
        attempted_topics = self._ordered_topics(rows)
        if attempted_topics:
            topic = min(attempted_topics, key=lambda t: (rows[t].mastery, attempted_topics.index(t)))
        else:
            topic = TOPIC_ORDER[0]
        mastery = rows[topic].mastery if topic in rows else INITIAL
        attempted = topic in rows

        recent = [a for a in self.store.recent_attempts(student_id, limit=20) if a.topic == topic]
        tag_counts: dict[str, int] = {}
        for attempt in recent:
            for tag in attempt.tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
        dominant = max(tag_counts.items(), key=lambda kv: (kv[1], kv[0]))[0] if tag_counts else None

        if not attempted:
            activity = Activity(type="explain", topic=topic, difficulty="easy")
            reason = f"No attempts yet on {topic}; start with an explanation before practising it."
        elif mastery < 0.5:
            activity = Activity(type="practice", topic=topic, difficulty="easy")
            reason = f"Mastery on {topic} is {mastery:.2f}; short easy questions rebuild the basics."
        elif mastery < 0.75:
            activity = Activity(type="practice", topic=topic, difficulty="medium")
            reason = f"Mastery on {topic} is {mastery:.2f}; medium questions close the remaining gaps."
        elif mastery < 0.9:
            activity = Activity(type="practice", topic=topic, difficulty="hard")
            reason = f"Mastery on {topic} is {mastery:.2f}; hard questions test whether it holds."
        else:
            activity = Activity(type="review", topic=topic, difficulty="hard")
            reason = f"Mastery on {topic} is {mastery:.2f}; a review keeps it from slipping."

        if dominant:
            reason += f" Most frequent misconception: {dominant}."
        return NextActivityResponse(activity=activity, reason=reason, trace_id=trace_id)
