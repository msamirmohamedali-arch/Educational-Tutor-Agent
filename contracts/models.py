"""Animus CS shared contracts (v1.4). Single source of truth for API and Grader formats.
Change via pull request, announce in the group chat, and bump SCHEMA_VERSION.

v1.1 widened AskRequest.topic from the three fixed topics to any course ID, so /ask can answer on a
course a student uploaded.

v1.2 finishes that move for the rest of the pipeline: Question, StudentQuestion, QuizGenerateRequest,
TopicProgress and Activity accept a course ID as well as a taught topic, so a quiz, its grading and
the mastery update work for a course added through the Course Library. Two provenance fields make
the difference between a real generator or grader and the generic fallback visible in every payload:
Question.origin and GraderOutput.graded_by. Both default to what the v1.1 pipeline produced, so older
payloads and stored questions stay valid."""
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, Field, model_validator, ConfigDict, field_validator

SCHEMA_VERSION = "1.4"
PASS_THRESHOLD = 0.7  # is_correct is true when score >= 70% of max_score

# A course ID is the folder name of an indexed course (rag_service/course_upload.py), so it is also
# the topic a question, an attempt and a mastery row are keyed by.
COURSE_TOPIC_PATTERN = r"^[a-z0-9][a-z0-9_-]{0,79}$"
CourseTopic = Annotated[str, Field(pattern=COURSE_TOPIC_PATTERN)]

Topic = Literal["sorting", "graph_traversal", "gradient_descent"]
TAUGHT_TOPICS: tuple[str, ...] = ("sorting", "graph_traversal", "gradient_descent")
Difficulty = Literal["easy", "medium", "hard"]
QuestionType = Literal["mcq", "short_answer", "explain", "trace_steps"]
# Where a question came from: the local template bank, Noureen's service, or the generic
# retrieval-grounded path used for a course that has no template bank.
QuestionOrigin = Literal["template_bank", "external_service", "course_retrieval"]
# Who scored an answer: the local rubric grader, Noureen's service, or the generic overlap grader
# that scores against the retrieved course passage.
GraderSource = Literal["local_rubric", "external_service", "course_retrieval_overlap"]


def is_taught_topic(topic: str) -> bool:
    """True for the three topics that have a template bank and hand-written rubrics."""
    return topic in TAUGHT_TOPICS

TAGS_BY_TOPIC = {
    "sorting": ["wrong_pass_count", "confuses_best_worst_case", "swaps_vs_comparisons", "confuses_merge_and_quick"],
    "graph_traversal": ["queue_stack_mixup", "wrong_visit_order", "assumes_dfs_shortest_path", "ignores_visited_set"],
    "gradient_descent": ["wrong_lr_effect", "wrong_gradient_direction", "momentum_misunderstood", "sgd_vs_batch_confused"],
    "any": ["other"],
}
ALL_TAGS = tuple(t for tags in TAGS_BY_TOPIC.values() for t in tags)
MisconceptionTag = Literal[ALL_TAGS]


class SourceRef(BaseModel):
    doc: str
    page: int


# ---------- Question and rubric (stored, full version) ----------
class Criterion(BaseModel):
    id: str
    description: str
    points: int = Field(ge=0)


class Rubric(BaseModel):
    max_score: int = Field(default=10, ge=1)
    criteria: list[Criterion] = Field(min_length=1)

    @model_validator(mode="after")
    def points_match_max(self):
        if sum(c.points for c in self.criteria) != self.max_score:
            raise ValueError("criteria points must add up to max_score")
        return self


class Question(BaseModel):
    question_id: str
    topic: CourseTopic  # a taught topic or a course ID from the Course Library
    subtopic: str
    difficulty: Difficulty
    type: QuestionType
    prompt: str
    options: Optional[list[str]] = None  # required for mcq, otherwise null
    reference_answer: str
    rubric: Rubric
    misconception_hints: list[MisconceptionTag] = []
    source_refs: list[SourceRef] = []
    origin: QuestionOrigin = "template_bank"
    schema_version: str = SCHEMA_VERSION

    @model_validator(mode="after")
    def options_rule(self):
        if self.type == "mcq" and (not self.options or len(self.options) < 2):
            raise ValueError("mcq questions need at least 2 options")
        if self.type != "mcq" and self.options is not None:
            raise ValueError("options must be null unless type is mcq")
        return self


class StudentQuestion(BaseModel):
    """What the UI receives: no reference answer, rubric or hints."""
    question_id: str
    topic: CourseTopic
    subtopic: str
    difficulty: Difficulty
    type: QuestionType
    prompt: str
    options: Optional[list[str]] = None
    origin: QuestionOrigin = "template_bank"


def to_student_view(q: Question) -> StudentQuestion:
    return StudentQuestion(**q.model_dump(include=set(StudentQuestion.model_fields)))


# ---------- Grader output ----------
class CriterionResult(BaseModel):
    id: str
    points_awarded: int = Field(ge=0)
    max_points: int = Field(ge=0)
    comment: str


class GraderOutput(BaseModel):
    question_id: str
    student_id: str
    score: int = Field(ge=0)
    max_score: int = Field(ge=1)
    is_correct: bool
    criteria_results: list[CriterionResult]
    feedback: str
    misconception_tags: list[MisconceptionTag] = []
    graded_by: GraderSource = "local_rubric"
    trace_id: str
    schema_version: str = SCHEMA_VERSION

    @model_validator(mode="after")
    def consistent(self):
        if any(c.points_awarded > c.max_points for c in self.criteria_results):
            raise ValueError("points_awarded cannot exceed max_points")
        if self.score != sum(c.points_awarded for c in self.criteria_results):
            raise ValueError("score must equal the sum of points_awarded")
        if self.score > self.max_score:
            raise ValueError("score cannot exceed max_score")
        if self.is_correct != (self.score >= PASS_THRESHOLD * self.max_score):
            raise ValueError("is_correct must be true when score >= 70% of max_score")
        return self


# ---------- API requests and responses ----------
class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class AskRequest(BaseModel):
    student_id: str
    topic: Optional[Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,79}$")]] = None
    message: str


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceRef] = []
    trace_id: str


class QuizGenerateRequest(BaseModel):
    student_id: str
    topic: CourseTopic
    difficulty: Difficulty
    count: int = Field(default=3, ge=1, le=10)


class QuizGenerateResponse(BaseModel):
    questions: list[StudentQuestion]
    trace_id: str


class QuizSubmitRequest(BaseModel):
    student_id: str
    question_id: str
    answer: str


# response of POST /quiz/submit is GraderOutput

class TopicProgress(BaseModel):
    topic: CourseTopic
    mastery: float = Field(ge=0, le=1)  # computed by the Planner
    attempts: int = Field(ge=0)


class MisconceptionCount(BaseModel):
    tag: MisconceptionTag
    count: int = Field(ge=1)


class ProgressResponse(BaseModel):
    student_id: str
    topics: list[TopicProgress]
    top_misconceptions: list[MisconceptionCount] = []
    trace_id: str


class Activity(BaseModel):
    type: Literal["explain", "practice", "review"]
    topic: CourseTopic
    difficulty: Difficulty


class NextActivityResponse(BaseModel):
    activity: Activity
    reason: str
    trace_id: str


class HealthResponse(BaseModel):
    status: Literal["ok"]


# ---------- Visual learning contracts ----------

class VisualRequest(BaseModel):
    topic: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,79}$")
    query: str = Field(min_length=1, max_length=1000)

    @field_validator("query")
    @classmethod
    def clean_query(cls, value):
        if not value.strip():
            raise ValueError("Query must not be blank")
        return value.strip()


class VisualStep(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    label: str = Field(min_length=1, max_length=100)
    explanation: str = Field(min_length=1, max_length=400)
    source_ids: list[int] = Field(min_length=1, max_length=4)


class VisualSource(BaseModel):
    id: int
    doc: str
    page: int


class VisualResponse(BaseModel):
    status: Literal["ok", "insufficient"]
    type: Literal["flowchart"] = "flowchart"
    title: str = ""
    steps: list[VisualStep] = Field(default_factory=list)
    sources: list[VisualSource] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_visual_response(self):
        if self.status == "insufficient":
            if self.title or self.steps or self.sources:
                raise ValueError("Insufficient responses must contain no visual content")
            return self

        if not self.title.strip() or len(self.title) > 150:
            raise ValueError("Invalid visual title")

        if not 2 <= len(self.steps) <= 6:
            raise ValueError("A flowchart must contain 2 to 6 steps")

        ids = [source.id for source in self.sources]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate source IDs")

        for source in self.sources:
            if not 1 <= source.id <= 4:
                raise ValueError("Invalid source ID")
            if source.page < 1 or not source.doc.strip():
                raise ValueError("Invalid source metadata")

        used = {
            sid
            for step in self.steps
            for sid in step.source_ids
        }

        if used != set(ids):
            raise ValueError("Step citations must match the listed sources")

        return self

