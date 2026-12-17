import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import router
from app.auth import get_auth_secret_key
from app.config import get_settings
from app.db import create_database_engine, create_session_factory, initialize_database
from app.errors import AppError
from app.schemas import ErrorResponse
from app.services.qa_service import OfflineQAProvider

logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    get_auth_secret_key()
    engine = None
    logger.info(
        "startup env=%s max_question_chars=%s api_timeout_seconds=%s",
        settings.app_env,
        settings.max_question_chars,
        settings.api_timeout_seconds,
    )
    try:
        engine = create_database_engine(settings.database_url)
        app.state.db_session_factory = create_session_factory(engine)
        initialize_database(engine)
    except (OSError, SQLAlchemyError):
        logger.exception("Database startup failed")
        app.state.db_session_factory = None

    try:
        yield
    finally:
        if engine is not None:
            engine.dispose()


app = FastAPI(
    title="Offline AI Question-Answering API",
    version="1.0.0",
    lifespan=lifespan,
)
app.state.qa_provider = OfflineQAProvider()


@app.middleware("http")
async def log_requests(request: Request, call_next):
    response = await call_next(request)
    logger.info(
        "request method=%s path=%s status=%s",
        request.method,
        request.url.path,
        response.status_code,
    )
    return response


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    del request
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(detail=exc.detail).model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    del request, exc
    return JSONResponse(
        status_code=422,
        content=ErrorResponse(detail="Invalid request").model_dump(),
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    del request, exc
    logger.exception("Unhandled application error")
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(detail="Internal server error").model_dump(),
    )


app.include_router(router)
