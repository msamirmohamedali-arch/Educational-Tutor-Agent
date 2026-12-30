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
