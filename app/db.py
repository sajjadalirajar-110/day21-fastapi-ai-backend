from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.errors import InternalServerError
from app.models import Base


def create_database_engine(database_url: str) -> Engine:
    kwargs: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool

    return create_engine(database_url, **kwargs)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def initialize_database(engine: Engine) -> None:
    database_path = engine.url.database
    if (
        engine.url.drivername.startswith("sqlite")
        and database_path
        and database_path != ":memory:"
    ):
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)

    Base.metadata.create_all(bind=engine)

    if engine.url.drivername.startswith("sqlite"):
        columns = {
            column["name"]
            for column in inspect(engine).get_columns("qa_records")
        }
        if "user_id" not in columns:
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "ALTER TABLE qa_records ADD COLUMN user_id INTEGER",
                )


def get_db(request: Request) -> Iterator[Session]:
    session_factory = getattr(request.app.state, "db_session_factory", None)
    if session_factory is None:
        raise InternalServerError(detail="Database unavailable")

    try:
        session = session_factory()
    except SQLAlchemyError as exc:
        raise InternalServerError(detail="Database unavailable") from exc

    try:
        yield session
    finally:
        session.close()
