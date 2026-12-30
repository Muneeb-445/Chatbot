"""Task business rules, shared by the API and the AI tools."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import InvalidInputError, NotFoundError
from app.db.base import utcnow
from app.db.models import Task
from app.repositories import tasks as task_repo


def resolve_due_date(raw: str | None, today: date | None = None) -> date | None:
    """Resolve ISO dates or relative phrases ('tomorrow', 'next Friday', 'in 10 days')."""
    if not raw:
        return None
    text = raw.strip().lower()
    ref = today or date.today()
    if text == "today":
        return ref
    if text == "tomorrow":
        return ref + timedelta(days=1)
    if text in ("day after tomorrow", "the day after tomorrow"):
        return ref + timedelta(days=2)
    # At most 3 digits, so that the date stays valid
    after = re.fullmatch(r"in (a|one|\d{1,3}) (day|week)s?", text)
    if after:
        count = int(after[1]) if after[1].isdigit() else 1
        return ref + timedelta(days=count * (7 if after[2] == "week" else 1))

    weekdays = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6,
    }
    for name, wd in weekdays.items():
        if name in text:
            delta = (wd - ref.weekday()) % 7
            if delta == 0 or f"next {name}" in text:
                delta = delta + 7 if delta == 0 else delta
            return ref + timedelta(days=delta)

    match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if match:
        try:
            return date.fromisoformat(match.group(1))
        except ValueError:
            return None
    return None


def list_tasks(db: Session, user_id: int, status: str | None = None) -> list[Task]:
    """List tasks, optionally by status. Unknown statuses are ignored."""
    return task_repo.list_for_user(db, user_id, status if status in ("open", "done") else None)


def get_task(db: Session, user_id: int, task_id: int) -> Task:
    task = task_repo.get(db, user_id, task_id)
    if task is None:
        raise NotFoundError("Task not found.")
    return task


def find_tasks(db: Session, user_id: int, task_ids: list[int] | None = None) -> list[Task]:
    """Return the given tasks owned by user_id, or all of them when task_ids is None."""
    return task_repo.find(db, user_id, task_ids)


def create_task(
    db: Session,
    user_id: int,
    *,
    title: str,
    description: str = "",
    due_date: date | None = None,
    source: str = "manual",
) -> Task:
    item = {"title": title, "description": description, "due_date": due_date}
    return create_tasks(db, user_id, [item], source=source)[0]


def create_tasks(
    db: Session, user_id: int, items: list[dict[str, Any]], *, source: str
) -> list[Task]:
    """Create several tasks in one transaction."""
    created = [
        task_repo.add(
            db,
            user_id,
            title=item["title"].strip(),
            description=item["description"].strip(),
            due_date=item["due_date"],
            source=source,
        )
        for item in items
    ]
    db.commit()
    for task in created:
        db.refresh(task)
    return created


def _apply_changes(task: Task, changes: dict[str, Any]) -> None:
    """Apply changes to a task. A None value clears due_date and is ignored elsewhere."""
    if changes.get("title") is not None:
        task.title = changes["title"].strip()
    if changes.get("description") is not None:
        task.description = changes["description"].strip()
    if "due_date" in changes:
        task.due_date = changes["due_date"]
    if changes.get("status") is not None:
        task.status = changes["status"]
    task.updated_at = utcnow()


def update_task(db: Session, user_id: int, task_id: int, changes: dict[str, Any]) -> Task:
    task = get_task(db, user_id, task_id)
    _apply_changes(task, changes)
    db.commit()
    db.refresh(task)
    return task


def update_tasks(
    db: Session,
    user_id: int,
    changes: dict[str, Any],
    *,
    task_ids: list[int] | None = None,
    update_all: bool = False,
    only_missing_due_date: bool = False,
) -> list[Task]:
    """Update the given tasks, or all open ones (optionally only those without a due date)."""
    if task_ids:
        tasks = task_repo.find(db, user_id, task_ids)
    elif only_missing_due_date or update_all:
        tasks = task_repo.find_open(db, user_id, only_missing_due_date=only_missing_due_date)
    else:
        raise InvalidInputError(
            "Provide task_ids, update_all=true, or only_missing_due_date=true."
        )

    for task in tasks:
        _apply_changes(task, changes)
    db.commit()
    for task in tasks:
        db.refresh(task)
    return tasks


def delete_task(db: Session, user_id: int, task_id: int) -> None:
    task_repo.delete(db, get_task(db, user_id, task_id))
    db.commit()


def delete_tasks(db: Session, user_id: int, task_ids: list[int]) -> int:
    """Delete several tasks and return how many were removed."""
    deleted = task_repo.delete_many(db, user_id, task_ids)
    db.commit()
    return deleted
