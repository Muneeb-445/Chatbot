"""Assistant tools for creating, listing, updating, completing, and deleting tasks."""

from __future__ import annotations

import re
from datetime import date, timedelta

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models import Task, utcnow


def resolve_due_date(raw: str | None, today: date | None = None) -> date | None:
    """Resolve ISO dates or relative phrases ('today', 'tomorrow', 'next Friday')."""
    if not raw:
        return None
    text = raw.strip().lower()
    ref = today or date.today()
    if text == "today":
        return ref
    if text == "tomorrow":
        return ref + timedelta(days=1)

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


class CreateTaskArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    due_date: str | None = Field(default=None, max_length=40)


class ListTasksArgs(BaseModel):
    status: str | None = Field(default=None, pattern="^(open|done)$")


class UpdateTaskArgs(BaseModel):
    task_id: int = Field(..., ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    due_date: str | None = Field(default=None, max_length=40)


class CompleteTaskArgs(BaseModel):
    task_id: int = Field(..., ge=1)


class DeleteTaskArgs(BaseModel):
    task_id: int = Field(..., ge=1)


TASK_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "create_task",
            "description": "Create a task for the user. Accepts YYYY-MM-DD or relative dates like 'tomorrow'.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short task title."},
                    "description": {"type": "string", "description": "Optional details."},
                    "due_date": {
                        "type": ["string", "null"],
                        "description": "Due date (YYYY-MM-DD or 'tomorrow'), or null if there is no due date.",
                    },
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tasks",
            "description": "List the user's tasks, optionally filtered by 'open' or 'done'.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["open", "done"]},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_task",
            "description": "Update an existing task's title, description, or due date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "integer"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "due_date": {"type": "string"},
                },
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_task",
            "description": "Mark a task as done.",
            "parameters": {
                "type": "object",
                "properties": {"task_id": {"type": "integer"}},
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_task",
            "description": "Request confirmation to delete a task by ID.",
            "parameters": {
                "type": "object",
                "properties": {"task_id": {"type": "integer"}},
                "required": ["task_id"],
            },
        },
    },
]


def _task_dict(t: Task) -> dict:
    return {
        "id": t.id,
        "title": t.title,
        "description": t.description,
        "due_date": t.due_date.isoformat() if t.due_date else None,
        "status": t.status,
        "source": t.source,
    }


def run_create_task(db: Session, user_id: int, args: CreateTaskArgs) -> dict:
    """Create a chat-sourced task for user_id."""
    parsed_due = resolve_due_date(args.due_date)
    task = Task(
        user_id=user_id,
        title=args.title.strip(),
        description=args.description.strip(),
        due_date=parsed_due,
        status="open",
        source="chat",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"task": _task_dict(task)}


def run_list_tasks(db: Session, user_id: int, args: ListTasksArgs) -> dict:
    """List tasks for user_id."""
    query = db.query(Task).filter(Task.user_id == user_id)
    if args.status:
        query = query.filter(Task.status == args.status)
    rows = query.order_by(Task.due_date.asc().nullslast(), Task.id.desc()).all()
    return {"tasks": [_task_dict(r) for r in rows]}


def run_update_task(db: Session, user_id: int, args: UpdateTaskArgs) -> dict:
    """Update a task owned by user_id."""
    task = db.query(Task).filter(Task.id == args.task_id, Task.user_id == user_id).first()
    if task is None:
        return {"error": f"Task {args.task_id} not found."}
    if args.title is not None:
        task.title = args.title.strip()
    if args.description is not None:
        task.description = args.description.strip()
    if args.due_date is not None:
        task.due_date = resolve_due_date(args.due_date)
    task.updated_at = utcnow()
    db.commit()
    db.refresh(task)
    return {"task": _task_dict(task)}


def run_complete_task(db: Session, user_id: int, args: CompleteTaskArgs) -> dict:
    """Mark a task as done."""
    task = db.query(Task).filter(Task.id == args.task_id, Task.user_id == user_id).first()
    if task is None:
        return {"error": f"Task {args.task_id} not found."}
    task.status = "done"
    task.updated_at = utcnow()
    db.commit()
    db.refresh(task)
    return {"task": _task_dict(task)}


def run_delete_task(db: Session, user_id: int, args: DeleteTaskArgs) -> dict:
    """Return a needs_confirmation response instead of deleting immediately."""
    task = db.query(Task).filter(Task.id == args.task_id, Task.user_id == user_id).first()
    if task is None:
        return {"error": f"Task {args.task_id} not found."}
    return {
        "needs_confirmation": True,
        "action": "delete_task",
        "target_id": task.id,
        "title": task.title,
        "message": f"Confirm deleting task \"{task.title}\"?",
    }
