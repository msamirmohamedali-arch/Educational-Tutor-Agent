import json
from types import SimpleNamespace

import pytest

from backend.app.agents.visual_generator import (
    VisualRequest,
    generate_visual
)
from backend.app.errors import UpstreamError


request = VisualRequest(
    topic="new_course",
    query="Explain the process"
)


class Retriever:
    def __init__(self, empty=False):
        self.empty = empty

    def retrieve(self, query, topic=None, k=4):
        assert topic == "new_course"

        if self.empty:
            return []

        return [
            SimpleNamespace(
                doc="new_course/lecture.pdf",
                page=3,
                text="Read the input, then process it."
            )
        ]


class LLM:
    available = True

    def __init__(self, output):
        self.output = output

    def complete(self, *args, **kwargs):
        return self.output


def plan(source_id=1):
    return json.dumps({
        "title": "Processing",
        "steps": [
            {
                "label": "Read input",
                "explanation": "Accept the input.",
                "source_ids": [source_id]
            },
            {
                "label": "Process input",
                "explanation": "Perform the processing.",
                "source_ids": [source_id]
            }
        ]
    })


def test_valid_visual():
    result = generate_visual(
        request, Retriever(), LLM(plan())
    )

    assert result.status == "ok"
    assert len(result.steps) == 2
    assert result.sources[0].page == 3


def test_invalid_source():
    with pytest.raises(UpstreamError):
        generate_visual(
            request, Retriever(), LLM(plan(99))
        )


def test_empty_retrieval():
    result = generate_visual(
        request, Retriever(empty=True), LLM("")
    )

    assert result.status == "insufficient"


def test_insufficient_evidence():
    result = generate_visual(
        request,
        Retriever(),
        LLM('{"status":"insufficient"}')
    )

    assert result.status == "insufficient"


def test_invalid_json():
    with pytest.raises(UpstreamError):
        generate_visual(
            request, Retriever(), LLM("invalid JSON")
        )


def test_invalid_schema():
    with pytest.raises(UpstreamError):
        generate_visual(
            request, Retriever(), LLM('{"title":"test","steps":[]}')
        )
