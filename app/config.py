from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    max_question_chars: int = Field(default=1000, gt=0)
    api_timeout_seconds: int = Field(default=30, gt=0)
    database_url: str = "sqlite:///./data/app.db"
    auth_secret_key: str = "dev-only-change-me-32-byte-secret"
    auth_token_expire_minutes: int = Field(default=60, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
