from typing import Any

from pydantic import BaseModel, Field, field_validator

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


class ErrorResponse(BaseModel):
    detail: str
