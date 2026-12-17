import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import InternalServerError, ServiceUnavailableError
from app.repositories import get_recent_qa_records, save_qa_record
from app.schemas import AskRequest, AskResponse, HealthResponse, QARecordResponse
from app.services.qa_service import QAProvider, QAProviderError

router = APIRouter()
logger = logging.getLogger("app")


def get_qa_provider(request: Request) -> QAProvider:
    return request.app.state.qa_provider


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/ask", response_model=AskResponse)
def ask(
    request: Request,
    payload: AskRequest,
    db: Annotated[Session, Depends(get_db)],
) -> AskResponse:
    provider = get_qa_provider(request)

    try:
        response = provider.answer(payload.question)
    except QAProviderError as exc:
        raise ServiceUnavailableError(
            detail="AI service unavailable",
        ) from exc

    try:
        save_qa_record(
            db,
            question=payload.question,
            answer=response.answer,
            sources=response.sources,
            model=response.model,
            usage=response.usage,
        )
    except SQLAlchemyError as exc:
        logger.exception("Failed to persist QA interaction")
        raise InternalServerError(detail="Database unavailable") from exc

    return response


@router.get("/history", response_model=list[QARecordResponse])
def history(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> list[QARecordResponse]:
    try:
        records = get_recent_qa_records(db, limit)
    except SQLAlchemyError as exc:
        logger.exception("Failed to read QA history")
        raise InternalServerError(detail="Database unavailable") from exc

    return [QARecordResponse.model_validate(record) for record in records]
