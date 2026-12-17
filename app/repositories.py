from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import QARecord, User


def save_qa_record(
    db: Session,
    *,
    question: str,
    answer: str,
    sources: list[str],
    model: str,
    usage: dict[str, Any] | None,
    user_id: int | None = None,
) -> QARecord:
    usage = usage or {}
    record = QARecord(
        question=question,
        answer=answer,
        sources=sources,
        model=model,
        prompt_tokens=usage.get("prompt_tokens"),
        completion_tokens=usage.get("completion_tokens"),
        total_tokens=usage.get("total_tokens"),
        user_id=user_id,
    )
    db.add(record)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(record)
    return record


def get_recent_qa_records(
    db: Session,
    limit: int,
    user_id: int | None = None,
) -> list[QARecord]:
    statement = (
        select(QARecord)
        .order_by(desc(QARecord.created_at), desc(QARecord.id))
        .limit(limit)
    )
    if user_id is not None:
        statement = statement.where(QARecord.user_id == user_id)
    return list(db.scalars(statement).all())


def get_user_by_username(db: Session, username: str) -> User | None:
    statement = select(User).where(User.username == username)
    return db.scalar(statement)


def create_or_update_user(
    db: Session,
    *,
    username: str,
    password_hash: str,
    role: str,
) -> User:
    user = get_user_by_username(db, username)
    if user is None:
        user = User(
            username=username,
            password_hash=password_hash,
            role=role,
        )
        db.add(user)
    else:
        user.password_hash = password_hash
        user.role = role

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(user)
    return user


def get_qa_stats(db: Session) -> tuple[int, list[tuple[str, int]]]:
    total_records = db.scalar(select(func.count(QARecord.id))) or 0
    statement = (
        select(User.username, func.count(QARecord.id))
        .outerjoin(QARecord, QARecord.user_id == User.id)
        .group_by(User.id, User.username)
        .order_by(User.username)
    )
    rows = db.execute(statement).all()
    return total_records, [(row[0], row[1]) for row in rows]
