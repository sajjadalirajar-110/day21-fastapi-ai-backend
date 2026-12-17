import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.services.qa_service import QAProviderError

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ask_known_question() -> None:
    response = client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert "FastAPI" in body["answer"]
    assert body["sources"]
    assert body["model"] == "offline-mock-v1"


@pytest.mark.parametrize(
    "question",
    [
        "",
        "   ",
        "x" * (get_settings().max_question_chars + 1),
    ],
)
def test_ask_rejects_invalid_question(question: str) -> None:
    response = client.post("/ask", json={"question": question})

    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid request"}


def test_service_failure_is_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingProvider:
        def answer(self, question: str) -> None:
            del question
            raise QAProviderError("sensitive provider internals")

    monkeypatch.setattr(app.state, "qa_provider", FailingProvider())

    response = client.post("/ask", json={"question": "What is FastAPI?"})

    assert response.status_code == 503
    assert response.json() == {"detail": "AI service unavailable"}
    assert "sensitive" not in response.text
