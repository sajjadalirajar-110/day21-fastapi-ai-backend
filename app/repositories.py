from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import QARecord


def save_qa_record(
    db: Session,
    *,
    question: str,
    answer: str,
    sources: list[str],
    model: str,
    usage: dict[str, Any] | None,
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
    )
    db.add(record)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(record)
    return record


def get_recent_qa_records(db: Session, limit: int) -> list[QARecord]:
    statement = (
        select(QARecord)
        .order_by(desc(QARecord.created_at), desc(QARecord.id))
        .limit(limit)
    )
    return list(db.scalars(statement).all())
