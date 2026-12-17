from pathlib import Path

import pytest

from app.config import Settings
from app.db import create_database_engine, initialize_database


def test_settings_load_runtime_values_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./custom/app.db")
    monkeypatch.setenv("AUTH_SECRET_KEY", "environment-secret-key")

    settings = Settings()

    assert settings.database_url == "sqlite:///./custom/app.db"
    assert settings.auth_secret_key == "environment-secret-key"


def test_database_startup_creates_data_directory(tmp_path: Path) -> None:
    database_path = tmp_path / "data" / "app.db"
    engine = create_database_engine(f"sqlite:///{database_path}")

    initialize_database(engine)

    assert database_path.parent.is_dir()
    assert database_path.is_file()
    engine.dispose()
