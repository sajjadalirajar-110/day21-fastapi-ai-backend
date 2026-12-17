from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app import main
from app.config import Settings, get_settings
from app.main import app
from app.services.qa_service import OfflineQAProvider, QAProviderError


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    database_path = tmp_path / "test.db"
    database_url = f"sqlite:///{database_path}"
    settings = Settings(database_url=database_url)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    app.state.qa_provider = OfflineQAProvider()

    with TestClient(app) as test_client:
        yield test_client

    database_path.unlink(missing_ok=True)


def test_health(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ask_known_question(client: TestClient) -> None:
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
def test_ask_rejects_invalid_question(
    client: TestClient,
    question: str,
) -> None:
    response = client.post("/ask", json={"question": question})

    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid request"}


def test_service_failure_is_safe(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingProvider:
        def answer(self, question: str) -> None:
            del question
            raise QAProviderError("sensitive provider internals")

    monkeypatch.setattr(app.state, "qa_provider", FailingProvider())

    response = client.post("/ask", json={"question": "What is FastAPI?"})

    assert response.status_code == 503
    assert response.json() == {"detail": "AI service unavailable"}
    assert "sensitive" not in response.text


def test_ask_persists_record_and_history_is_newest_first(
    client: TestClient,
) -> None:
    first_response = client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
    )
    second_response = client.post(
        "/ask",
        json={"question": "What is RAG?"},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    history_response = client.get("/history")

    assert history_response.status_code == 200
    history = history_response.json()
    assert [record["question"] for record in history] == [
        "What is RAG?",
        "What is FastAPI?",
    ]
    assert history[0]["answer"] == second_response.json()["answer"]
    assert history[0]["sources"] == second_response.json()["sources"]
    assert history[0]["model"] == "offline-mock-v1"
    assert history[0]["prompt_tokens"] == 0
    assert history[0]["completion_tokens"] == 0
    assert history[0]["total_tokens"] == 0


@pytest.mark.parametrize("limit", [0, 101, "invalid"])
def test_history_limit_validation(
    client: TestClient,
    limit: str | int,
) -> None:
    response = client.get("/history", params={"limit": limit})

    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid request"}


def test_database_failure_is_safe(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingSessionFactory:
        def __call__(self) -> None:
            raise SQLAlchemyError("sensitive database internals")

    monkeypatch.setattr(
        app.state,
        "db_session_factory",
        FailingSessionFactory(),
    )

    response = client.post("/ask", json={"question": "What is FastAPI?"})

    assert response.status_code == 500
    assert response.json() == {"detail": "Database unavailable"}
    assert "sensitive" not in response.text
