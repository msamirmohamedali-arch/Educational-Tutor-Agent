from backend.app.agents.explainer import Explainer
from backend.app.rag.client import Chunk


class FakeRetriever:
    def retrieve(self, query, topic=None, k=4):
        return [
            Chunk(
                doc="lecture3.pdf",
                page=16,
                text="A large learning rate may cause divergence.",
                score=0.9
            )
        ]


class FakeLLM:
    available = True

    def __init__(self, answer):
        self.response = answer

    def complete(self, system, prompt):
        return self.response


def ask(response):
    agent = Explainer(FakeRetriever(), FakeLLM(response))
    return agent.answer(
        student_id="test_student",
        message="What happens with a large learning rate?",
        topic="gradient_descent"
    )


def test_valid_citation():
    answer, sources = ask("A large learning rate may cause divergence. [S1]")
    assert "[lecture3.pdf p.16]" in answer
    assert "[S1]" not in answer
    assert sources[0].page == 16


def test_invalid_citation_fallback():
    answer, _ = ask("Explanation [S99]")
    assert "[S99]" not in answer
    assert "Here is what the course material says" in answer


def test_missing_citation_fallback():
    answer, _ = ask("Unsupported answer")
    assert "Here is what the course material says" in answer


def test_insufficient_evidence():
    answer, _ = ask("INSUFFICIENT_COURSE_MATERIAL")
    assert "does not contain enough information" in answer
