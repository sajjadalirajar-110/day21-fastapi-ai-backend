import logging
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth import (
    AuthenticatedUser,
    Role,
    create_access_token,
    get_current_user,
    require_role,
    verify_password,
)
from app.db import get_db
from app.errors import InternalServerError, ServiceUnavailableError
from app.repositories import (
    get_qa_stats,
    get_recent_qa_records,
    get_user_by_username,
    save_qa_record,
)
from app.schemas import (
    AdminStatsResponse,
    AskRequest,
    AskResponse,
    HealthResponse,
    LoginRequest,
    QARecordResponse,
    TokenResponse,
    UserCount,
)
from app.services.qa_service import QAProvider, QAProviderError

router = APIRouter()
logger = logging.getLogger("app")
CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
AdminUser = Annotated[AuthenticatedUser, Depends(require_role("admin"))]


def get_qa_provider(request: Request) -> QAProvider:
    return request.app.state.qa_provider


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/auth/token", response_model=TokenResponse)
def auth_token(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    user = get_user_by_username(db, payload.username)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.role not in {"admin", "user"}:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        user.username,
        cast(Role, user.role),
    )
    return TokenResponse(access_token=access_token)


@router.post("/ask", response_model=AskResponse)
def ask(
    request: Request,
    payload: AskRequest,
    current_user: CurrentUser,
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
            user_id=current_user.id,
        )
    except SQLAlchemyError as exc:
        logger.exception("Failed to persist QA interaction")
        raise InternalServerError(detail="Database unavailable") from exc

    return response


@router.get("/history", response_model=list[QARecordResponse])
def history(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> list[QARecordResponse]:
    try:
        user_id = None if current_user.role == "admin" else current_user.id
        records = get_recent_qa_records(db, limit, user_id=user_id)
    except SQLAlchemyError as exc:
        logger.exception("Failed to read QA history")
        raise InternalServerError(detail="Database unavailable") from exc

    return [QARecordResponse.model_validate(record) for record in records]


@router.get("/admin/stats", response_model=AdminStatsResponse)
def admin_stats(
    _current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminStatsResponse:
    try:
        total_records, per_user_counts = get_qa_stats(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to read admin statistics")
        raise InternalServerError(detail="Database unavailable") from exc

    return AdminStatsResponse(
        total_records=total_records,
        per_user_counts=[
            UserCount(username=username, count=count)
            for username, count in per_user_counts
        ],
    )
