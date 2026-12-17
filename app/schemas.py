from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import get_settings


class AskRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=get_settings().max_question_chars,
    )

    @field_validator("question")
    @classmethod
    def reject_blank_question(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("question cannot be empty")
        return stripped


class AskResponse(BaseModel):
    answer: str
    sources: list[str]
    model: str
    usage: dict[str, Any] | None = None


class HealthResponse(BaseModel):
    status: str


class QARecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    answer: str
    sources: list[str]
    model: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    user_id: int | None
    created_at: datetime


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=4096)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCount(BaseModel):
    username: str
    count: int


class AdminStatsResponse(BaseModel):
    total_records: int
    per_user_counts: list[UserCount]


class ErrorResponse(BaseModel):
    detail: str
    request_id: str | None = None
