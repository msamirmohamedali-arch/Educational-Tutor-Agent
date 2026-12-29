"""Every endpoint must answer with the document contracts/models.py defines."""
from __future__ import annotations

from contracts.models import (
    AskResponse,
    GraderOutput,
    NextActivityResponse,
    ProgressResponse,
    QuizGenerateResponse,
    StudentQuestion,
)

API = "/api/v1"


def test_health_matches_contract(client):
    response = client.get(f"{API}/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Trace-Id"].startswith("t_")


def test_ask_returns_answer_sources_and_trace(client):
    response = client.post(
        f"{API}/ask",
        json={"student_id": "s_ask", "topic": "sorting", "message": "How does bubble sort work?"},
    )
    assert response.status_code == 200
    body = AskResponse.model_validate(response.json())
    assert body.answer.strip()
    assert body.trace_id == response.headers["X-Trace-Id"]
    assert body.sources, "the demo fixtures should ground the answer"
    assert all(source.doc and source.page >= 1 for source in body.sources)


def test_ask_without_a_topic_still_answers(client):
    response = client.post(
        f"{API}/ask", json={"student_id": "s_ask2", "message": "what is a queue used for in graph traversal?"}
    )
    assert response.status_code == 200
    assert AskResponse.model_validate(response.json()).answer.strip()


def test_ask_reports_when_nothing_is_retrieved(client):
    response = client.post(
        f"{API}/ask",
        json={"student_id": "s_ask3", "topic": "sorting", "message": "zzzz qqqq"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["sources"] == []
    assert "could not find" in body["answer"].lower()


def test_generate_returns_student_views_only(client):
    response = client.post(
        f"{API}/quiz/generate",
        json={"student_id": "s_gen", "topic": "graph_traversal", "difficulty": "medium", "count": 4},
    )
    assert response.status_code == 200
    body = QuizGenerateResponse.model_validate(response.json())
    assert len(body.questions) == 4
    for question in body.questions:
        payload = question.model_dump()
        assert set(payload) == set(StudentQuestion.model_fields)
        assert "reference_answer" not in payload and "rubric" not in payload
        assert question.topic == "graph_traversal" and question.difficulty == "medium"
    assert len({q.question_id for q in body.questions}) == 4


def test_mcq_questions_carry_options_and_others_do_not(client):
    for topic in ("sorting", "graph_traversal", "gradient_descent"):
        response = client.post(
            f"{API}/quiz/generate",
            json={"student_id": f"s_opt_{topic}", "topic": topic, "difficulty": "easy", "count": 6},
        )
        assert response.status_code == 200
        for question in response.json()["questions"]:
            if question["type"] == "mcq":
                assert question["options"] and len(question["options"]) >= 2
            else:
                assert question["options"] is None


def test_submit_grades_and_satisfies_the_grader_rules(client):
    generated = client.post(
        f"{API}/quiz/generate",
        json={"student_id": "s_sub", "topic": "sorting", "difficulty": "easy", "count": 3},
    ).json()
    question = generated["questions"][0]
    response = client.post(
        f"{API}/quiz/submit",
        json={"student_id": "s_sub", "question_id": question["question_id"], "answer": "The largest element moves to the end."},
    )
    assert response.status_code == 200
    body = GraderOutput.model_validate(response.json())
    assert body.score == sum(c.points_awarded for c in body.criteria_results)
    assert body.is_correct == (body.score >= 0.7 * body.max_score)
    assert body.student_id == "s_sub" and body.question_id == question["question_id"]
    assert body.trace_id == response.headers["X-Trace-Id"]


def test_submit_unknown_question_uses_the_error_shape(client):
    response = client.post(
        f"{API}/quiz/submit",
        json={"student_id": "s_sub", "question_id": "q_does_not_exist", "answer": "anything"},
    )
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "QUESTION_NOT_FOUND"
    assert body["error"]["message"]


def test_invalid_body_uses_the_error_shape(client):
    response = client.post(f"{API}/quiz/generate", json={"student_id": "s_bad", "topic": "nope"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_INPUT"


def test_progress_and_next_activity_follow_a_submitted_attempt(client):
    student = "s_journey"
    before = ProgressResponse.model_validate(client.get(f"{API}/students/{student}/progress").json())
    assert before.topics == []
    first_activity = NextActivityResponse.model_validate(
        client.get(f"{API}/students/{student}/next-activity").json()
    )
    assert first_activity.activity.type == "explain"

    question = client.post(
        f"{API}/quiz/generate",
        json={"student_id": student, "topic": "sorting", "difficulty": "easy", "count": 1},
    ).json()["questions"][0]
    client.post(
        f"{API}/quiz/submit",
        json={"student_id": student, "question_id": question["question_id"], "answer": "I do not know"},
    )

    after = ProgressResponse.model_validate(client.get(f"{API}/students/{student}/progress").json())
    assert [topic.topic for topic in after.topics] == ["sorting"]
    assert after.topics[0].attempts == 1
    assert 0 <= after.topics[0].mastery <= 1

    activity = NextActivityResponse.model_validate(
        client.get(f"{API}/students/{student}/next-activity").json()
    )
    assert activity.activity.topic == "sorting"
    assert activity.reason


# -- CORS: the student UI is a browser app on another origin -----------------
def test_cors_preflight_from_the_vite_dev_server(client):
    response = client.options(
        f"{API}/ask",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "content-type" in response.headers["access-control-allow-headers"].lower()


def test_cors_allows_the_loopback_variant_and_exposes_the_trace_header(client):
    response = client.get(f"{API}/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    assert "x-trace-id" in response.headers.get("access-control-expose-headers", "").lower()


def test_cors_does_not_open_up_to_unknown_origins(client):
    response = client.get(f"{API}/health", headers={"Origin": "http://not-the-ui.example"})
    assert "access-control-allow-origin" not in response.headers
