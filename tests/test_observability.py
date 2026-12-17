from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app import auth, main, middleware
from app.config import Settings
from app.evaluation import evaluate
from app.main import app
from app.services.qa_service import OfflineQAProvider


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    database_url = f"sqlite:///{tmp_path / 'observability.db'}"
    settings = Settings(
        database_url=database_url,
        auth_secret_key="test-secret-key-that-is-at-least-32-bytes",
    )
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(auth, "get_settings", lambda: settings)
    app.state.qa_provider = OfflineQAProvider()

    with TestClient(app) as test_client:
        yield test_client


def test_request_ids_are_unique_and_returned_in_headers(
    client: TestClient,
) -> None:
    first = client.get("/health")
    second = client.get("/health")

    first_request_id = first.headers["X-Request-ID"]
    second_request_id = second.headers["X-Request-ID"]
    assert UUID(first_request_id)
    assert UUID(second_request_id)
    assert first_request_id != second_request_id


def test_error_response_contains_request_id(client: TestClient) -> None:
    response = client.get("/history")

    assert response.status_code == 401
    body = response.json()
    assert body["detail"] == "Missing bearer token"
    assert UUID(body["request_id"])
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_logging_failure_does_not_fail_request(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_logging(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise RuntimeError("logging unavailable")

    monkeypatch.setattr(middleware.logger, "info", fail_logging)

    response = client.get("/health")

    assert response.status_code == 200


def test_logs_do_not_include_bearer_token(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_token = "sensitive-test-bearer-token"
    caplog.set_level("INFO", logger="app")

    response = client.get(
        "/history",
        headers={"Authorization": f"Bearer {secret_token}"},
    )

    assert response.status_code == 401
    assert secret_token not in caplog.text


def test_offline_evaluation_passes() -> None:
    report = evaluate()

    assert report.total == 3
    assert report.passed == 3
    assert report.pass_rate == 1.0
