import pytest

from contracts.models import VisualRequest, VisualResponse
from backend.app.agents import visual_generator


def test_shared_contract_identity():
    assert visual_generator.VisualRequest is VisualRequest
    assert visual_generator.VisualResponse is VisualResponse


def test_uploaded_course_visual_request():
    request = VisualRequest(
        topic="parallel_computing",
        query="Explain parallel execution"
    )
    assert request.topic == "parallel_computing"


@pytest.mark.parametrize("topic,query", [
    ("Invalid Course", "Explain"),
    ("parallel_computing", "   "),
    ("parallel_computing", "")
])
def test_invalid_visual_request(topic, query):
    with pytest.raises(ValueError):
        VisualRequest(topic=topic, query=query)


def test_insufficient_visual_response():
    response = VisualResponse(status="insufficient")
    assert response.steps == []
    assert response.sources == []


def test_valid_visual_response():
    response = VisualResponse(
        status="ok",
        title="Task processing",
        steps=[
            {
                "label": "Divide",
                "explanation": "Divide independent tasks.",
                "source_ids": [1]
            },
            {
                "label": "Execute",
                "explanation": "Execute tasks concurrently.",
                "source_ids": [1]
            }
        ],
        sources=[
            {
                "id": 1,
                "doc": "example.pdf",
                "page": 1
            }
        ]
    )
    assert len(response.steps) == 2

def valid_payload():
    return {
        "status": "ok",
        "title": "Parallel execution",
        "steps": [
            {
                "label": "Divide",
                "explanation": "Divide independent tasks.",
                "source_ids": [1]
            },
            {
                "label": "Execute",
                "explanation": "Execute concurrently.",
                "source_ids": [1]
            }
        ],
        "sources": [
            {"id": 1, "doc": "lecture.pdf", "page": 1}
        ]
    }


@pytest.mark.parametrize("case", [
    "blank_title",
    "missing_steps",
    "single_step",
    "missing_sources",
    "unknown_source",
    "duplicate_sources",
    "unused_source",
    "invalid_page",
    "invalid_document",
    "insufficient_with_content"
])
def test_visual_response_consistency(case):
    data = valid_payload()

    if case == "blank_title":
        data["title"] = " "
    elif case == "missing_steps":
        data["steps"] = []
    elif case == "single_step":
        data["steps"] = data["steps"][:1]
    elif case == "missing_sources":
        data["sources"] = []
    elif case == "unknown_source":
        data["steps"][0]["source_ids"] = [4]
    elif case == "duplicate_sources":
        data["sources"].append(data["sources"][0].copy())
    elif case == "unused_source":
        data["sources"].append(
            {"id": 2, "doc": "other.pdf", "page": 2}
        )
    elif case == "invalid_page":
        data["sources"][0]["page"] = 0
    elif case == "invalid_document":
        data["sources"][0]["doc"] = " "
    elif case == "insufficient_with_content":
        data["status"] = "insufficient"

    with pytest.raises(ValueError):
        VisualResponse.model_validate(data)


def test_valid_visual_response_consistency():
    result = VisualResponse.model_validate(valid_payload())
    assert result.status == "ok"
    assert len(result.steps) == 2

