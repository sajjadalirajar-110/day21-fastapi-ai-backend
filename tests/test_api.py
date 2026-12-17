from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app import auth, main
from app.auth import create_access_token, hash_password
from app.config import Settings, get_settings
from app.main import app
from app.repositories import create_or_update_user
from app.services.qa_service import OfflineQAProvider, QAProviderError


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    database_path = tmp_path / "test.db"
    database_url = f"sqlite:///{database_path}"
    settings = Settings(
        database_url=database_url,
        auth_secret_key="test-secret-key-that-is-at-least-32-bytes",
    )
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(auth, "get_settings", lambda: settings)
    app.state.qa_provider = OfflineQAProvider()

    with TestClient(app) as test_client:
        session_factory = app.state.db_session_factory
        with session_factory() as db:
            create_or_update_user(
                db,
                username="alice",
                password_hash=hash_password("alice-password"),
                role="user",
            )
            create_or_update_user(
                db,
                username="bob",
                password_hash=hash_password("bob-password"),
                role="user",
            )
            create_or_update_user(
                db,
                username="admin",
                password_hash=hash_password("admin-password"),
                role="admin",
            )
        yield test_client

    database_path.unlink(missing_ok=True)


def login(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/auth/token",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ask_and_history_require_authentication(client: TestClient) -> None:
    ask_response = client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
    )
    history_response = client.get("/history")

    assert ask_response.status_code == 401
    assert history_response.status_code == 401


def test_login_returns_token_and_authenticated_ask(
    client: TestClient,
) -> None:
    token = login(client, "alice", "alice-password")

    response = client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert "FastAPI" in response.json()["answer"]


def test_ask_known_question(client: TestClient) -> None:
    token = login(client, "alice", "alice-password")
    response = client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
        headers=auth_headers(token),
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
    token = login(client, "alice", "alice-password")
    response = client.post(
        "/ask",
        json={"question": question},
        headers=auth_headers(token),
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid request"
    assert response.json()["request_id"]


def test_service_failure_is_safe(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingProvider:
        def answer(self, question: str) -> None:
            del question
            raise QAProviderError("sensitive provider internals")

    token = login(client, "alice", "alice-password")
    monkeypatch.setattr(app.state, "qa_provider", FailingProvider())

    response = client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
        headers=auth_headers(token),
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "AI service unavailable"
    assert response.json()["request_id"]
    assert "sensitive" not in response.text


def test_ask_persists_record_and_history_is_newest_first(
    client: TestClient,
) -> None:
    token = login(client, "alice", "alice-password")
    headers = auth_headers(token)
    first_response = client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
        headers=headers,
    )
    second_response = client.post(
        "/ask",
        json={"question": "What is RAG?"},
        headers=headers,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    history_response = client.get("/history", headers=headers)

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
    assert history[0]["user_id"] is not None


@pytest.mark.parametrize("limit", [0, 101, "invalid"])
def test_history_limit_validation(
    client: TestClient,
    limit: str | int,
) -> None:
    token = login(client, "alice", "alice-password")
    response = client.get(
        "/history",
        params={"limit": limit},
        headers=auth_headers(token),
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid request"
    assert response.json()["request_id"]


def test_history_is_scoped_to_current_user(client: TestClient) -> None:
    alice_token = login(client, "alice", "alice-password")
    client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
        headers=auth_headers(alice_token),
    )
    bob_token = login(client, "bob", "bob-password")

    response = client.get("/history", headers=auth_headers(bob_token))

    assert response.status_code == 200
    assert response.json() == []


def test_normal_user_cannot_access_admin_stats(client: TestClient) -> None:
    token = login(client, "alice", "alice-password")

    response = client.get(
        "/admin/stats",
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_admin_can_access_admin_stats(client: TestClient) -> None:
    token = login(client, "admin", "admin-password")

    response = client.get(
        "/admin/stats",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total_records"] == 0
    assert response.json()["per_user_counts"] == [
        {"username": "admin", "count": 0},
        {"username": "alice", "count": 0},
        {"username": "bob", "count": 0},
    ]


@pytest.mark.parametrize("token", ["invalid", ""])
def test_invalid_token_returns_401(
    client: TestClient,
    token: str,
) -> None:
    response = client.get(
        "/history",
        headers=auth_headers(token),
    )

    assert response.status_code == 401


def test_expired_token_returns_401(client: TestClient) -> None:
    expired_token = create_access_token(
        "alice",
        "user",
        expires_delta=timedelta(seconds=-1),
        secret_key="test-secret-key-that-is-at-least-32-bytes",
    )

    response = client.get(
        "/history",
        headers=auth_headers(expired_token),
    )

    assert response.status_code == 401


def test_database_failure_is_safe(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingSessionFactory:
        def __call__(self) -> None:
            raise SQLAlchemyError("sensitive database internals")

    token = login(client, "alice", "alice-password")
    monkeypatch.setattr(
        app.state,
        "db_session_factory",
        FailingSessionFactory(),
    )

    response = client.post(
        "/ask",
        json={"question": "What is FastAPI?"},
        headers=auth_headers(token),
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Database unavailable"
    assert response.json()["request_id"]
    assert "sensitive" not in response.text
