import json, pathlib, pytest
from contracts.models import (AskRequest, Question, GraderOutput, ProgressResponse, NextActivityResponse,
                             to_student_view)

EX = pathlib.Path(__file__).parent.parent / "contracts" / "examples"
MAP = {"question.json": Question, "grader_output.json": GraderOutput,
       "progress_response.json": ProgressResponse, "next_activity_response.json": NextActivityResponse,
       "ask_request.json": AskRequest}


def load(name):
    return json.loads((EX / name).read_text())


@pytest.mark.parametrize("fname,model", MAP.items())
def test_examples_are_valid(fname, model):
    model.model_validate(load(fname))


def test_student_view_hides_answers():
    view = to_student_view(Question.model_validate(load("question.json"))).model_dump()
    assert not {"rubric", "reference_answer", "misconception_hints"} & set(view)


def test_rubric_points_must_add_up():
    bad = load("question.json")
    bad["rubric"]["criteria"][0]["points"] = 5
    with pytest.raises(ValueError):
        Question.model_validate(bad)


def test_mcq_needs_options():
    bad = load("question.json")
    bad["type"] = "mcq"
    with pytest.raises(ValueError):
        Question.model_validate(bad)


def test_score_must_match_criteria():
    bad = load("grader_output.json")
    bad["score"] = 9
    with pytest.raises(ValueError):
        GraderOutput.model_validate(bad)


def test_unknown_tag_rejected():
    bad = load("grader_output.json")
    bad["misconception_tags"] = ["made_up_tag"]
    with pytest.raises(ValueError):
        GraderOutput.model_validate(bad)


def test_ask_accepts_an_uploaded_course_topic():
    # v1.1: any course ID that could be an indexed course folder is a valid ask topic.
    assert AskRequest.model_validate({"student_id": "s_001", "topic": "optimization", "message": "hi"}).topic == "optimization"
    with pytest.raises(ValueError):
        AskRequest.model_validate({"student_id": "s_001", "topic": "Optimization Course", "message": "hi"})


# ---- v1.2: quiz, grading and mastery for a course added to the library ----
from contracts.models import QuizGenerateRequest, TAUGHT_TOPICS  # noqa: E402


def test_quiz_accepts_an_uploaded_course_topic():
    request = QuizGenerateRequest.model_validate(
        {"student_id": "s_001", "topic": "ml_foundations", "difficulty": "medium", "count": 3}
    )
    assert request.topic == "ml_foundations"
    for taught in TAUGHT_TOPICS:
        assert QuizGenerateRequest.model_validate(
            {"student_id": "s_001", "topic": taught, "difficulty": "easy"}
        ).topic == taught
    with pytest.raises(ValueError):
        QuizGenerateRequest.model_validate(
            {"student_id": "s_001", "topic": "ML Foundations", "difficulty": "easy"}
        )


def test_question_accepts_a_course_topic_and_labels_its_origin():
    payload = load("question.json")
    payload["topic"] = "ml_foundations"
    question = Question.model_validate(payload)
    assert question.topic == "ml_foundations"
    assert question.origin == "template_bank", "v1.1 payloads keep the old default"
    payload["origin"] = "course_retrieval"
    assert Question.model_validate(payload).origin == "course_retrieval"
    payload["origin"] = "made_up_origin"
    with pytest.raises(ValueError):
        Question.model_validate(payload)


def test_student_view_keeps_the_origin_label():
    payload = load("question.json")
    payload["topic"] = "ml_foundations"
    payload["origin"] = "course_retrieval"
    view = to_student_view(Question.model_validate(payload))
    assert view.origin == "course_retrieval" and view.topic == "ml_foundations"


def test_grader_output_says_which_grader_scored_it():
    payload = load("grader_output.json")
    assert GraderOutput.model_validate(payload).graded_by == "local_rubric"
    payload["graded_by"] = "course_retrieval_overlap"
    assert GraderOutput.model_validate(payload).graded_by == "course_retrieval_overlap"
    payload["graded_by"] = "made_up_grader"
    with pytest.raises(ValueError):
        GraderOutput.model_validate(payload)


def test_progress_and_next_activity_report_course_topics():
    progress = ProgressResponse.model_validate(
        {
            "student_id": "s_001",
            "topics": [{"topic": "ml_foundations", "mastery": 0.42, "attempts": 2}],
            "trace_id": "t1",
        }
    )
    assert progress.topics[0].topic == "ml_foundations"
    activity = NextActivityResponse.model_validate(
        {
            "activity": {"type": "practice", "topic": "ml_foundations", "difficulty": "easy"},
            "reason": "weakest topic",
            "trace_id": "t1",
        }
    )
    assert activity.activity.topic == "ml_foundations"
