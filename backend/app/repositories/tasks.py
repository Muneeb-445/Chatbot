"""Queries for tasks."""

from datetime import date

from sqlalchemy.orm import Session

from app.db.models import Task


def list_for_user(db: Session, user_id: int, status: str | None = None) -> list[Task]:
    """Return tasks ordered by due date (undated last), then newest first."""
    query = db.query(Task).filter(Task.user_id == user_id)
    if status:
        query = query.filter(Task.status == status)
    return query.order_by(Task.due_date.asc().nullslast(), Task.id.desc()).all()


def get(db: Session, user_id: int, task_id: int) -> Task | None:
    return db.query(Task).filter(Task.id == task_id, Task.user_id == user_id).first()


def find(db: Session, user_id: int, task_ids: list[int] | None = None) -> list[Task]:
    """Return the given tasks, or all of the user's tasks when task_ids is None."""
    query = db.query(Task).filter(Task.user_id == user_id)
    if task_ids is not None:
        query = query.filter(Task.id.in_(task_ids))
    return query.order_by(Task.id).all()


def find_open(db: Session, user_id: int, *, only_missing_due_date: bool = False) -> list[Task]:
    query = db.query(Task).filter(Task.user_id == user_id, Task.status == "open")
    if only_missing_due_date:
        query = query.filter(Task.due_date.is_(None))
    return query.order_by(Task.id).all()


def add(
    db: Session,
    user_id: int,
    *,
    title: str,
    description: str,
    due_date: date | None,
    source: str,
) -> Task:
    task = Task(
        user_id=user_id,
        title=title,
        description=description,
        due_date=due_date,
        status="open",
        source=source,
    )
    db.add(task)
    return task


def delete(db: Session, task: Task) -> None:
    db.delete(task)


def delete_many(db: Session, user_id: int, task_ids: list[int]) -> int:
    """Delete the given tasks owned by user_id and return how many were removed."""
    return (
        db.query(Task)
        .filter(Task.user_id == user_id, Task.id.in_(task_ids))
        .delete(synchronize_session=False)
    )
