"""Assistant tools for creating, listing, updating, completing, and deleting tasks."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidInputError, NotFoundError
from app.db.models import Task
from app.services import tasks as task_service


class CreateTaskArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    due_date: str | None = Field(default=None, max_length=40)


class CreateTasksArgs(BaseModel):
    tasks: list[CreateTaskArgs] = Field(..., min_length=1, max_length=20)


class ListTasksArgs(BaseModel):
    status: str | None = Field(default=None, pattern="^(open|done)$")


class UpdateTaskArgs(BaseModel):
    task_id: int = Field(..., ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    due_date: str | None = Field(default=None, max_length=40)


class UpdateTasksArgs(BaseModel):
    task_ids: list[int] = Field(default_factory=list, max_length=1000)
    update_all: bool = False
    only_missing_due_date: bool = False
    due_date: str | None = Field(default=None, max_length=40)
    status: str | None = Field(default=None, pattern="^(open|done)$")


class CompleteTaskArgs(BaseModel):
    task_id: int = Field(..., ge=1)


class DeleteTaskArgs(BaseModel):
    task_id: int = Field(..., ge=1)


class DeleteTasksArgs(BaseModel):
    task_ids: list[int] = Field(default_factory=list, max_length=1000)
    delete_all: bool = False


# Models often calculate weekdays wrongly, so the server does it (resolve_due_date)
_DUE_DATE = (
    "'today', 'tomorrow', a weekday such as 'friday', or 'in 10 days': never calculate the date of a "
    "weekday yourself. Any other day as YYYY-MM-DD."
)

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
                        "description": _DUE_DATE + " Null if there is no due date.",
                    },
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_tasks",
            "description": "Create multiple tasks at once in a single call. Use this whenever the user asks for 2 or more tasks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tasks": {
                        "type": "array",
                        "description": "List of concrete tasks to create.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string", "description": "Concrete, non-placeholder task title."},
                                "description": {"type": "string", "description": "Optional details."},
                                "due_date": {
                                    "type": ["string", "null"],
                                    "description": _DUE_DATE + " Null if there is no due date.",
                                },
                            },
                            "required": ["title"],
                        },
                    }
                },
                "required": ["tasks"],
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
            "name": "update_tasks",
            "description": (
                "Update multiple or all open tasks at once. "
                "Set update_all=true to update all open tasks, or only_missing_due_date=true "
                "to update only open tasks that currently have no due date."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Optional specific task IDs to update.",
                    },
                    "update_all": {
                        "type": "boolean",
                        "description": "Set true to update all open tasks.",
                    },
                    "only_missing_due_date": {
                        "type": "boolean",
                        "description": "Set true to update only open tasks that have no due date.",
                    },
                    "due_date": {
                        "type": ["string", "null"],
                        "description": _DUE_DATE,
                    },
                    "status": {"type": "string", "enum": ["open", "done"]},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_task",
            "description": "ONLY for updating a single task by ID. For 2+ or all tasks, ALWAYS use update_tasks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "integer"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "due_date": {"type": "string", "description": _DUE_DATE},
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
            "name": "delete_tasks",
            "description": (
                "Request UI confirmation to delete multiple or all tasks at once. "
                "Does NOT delete immediately—shows a Confirm button in the UI. "
                "Pass delete_all=true to delete all tasks, or pass task_ids=[...]."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "List of specific task IDs to delete.",
                    },
                    "delete_all": {
                        "type": "boolean",
                        "description": "Set to true to delete all of the user's tasks.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_task",
            "description": "ONLY for deleting a single task by ID. For 2+ or all tasks, ALWAYS use delete_tasks instead.",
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
    task = task_service.create_task(
        db,
        user_id,
        title=args.title,
        description=args.description,
        due_date=task_service.resolve_due_date(args.due_date),
        source="chat",
    )
    return {"task": _task_dict(task)}


def run_create_tasks(db: Session, user_id: int, args: CreateTasksArgs) -> dict:
    """Create multiple chat-sourced tasks in one database transaction."""
    items = [
        {
            "title": item.title,
            "description": item.description,
            "due_date": task_service.resolve_due_date(item.due_date),
        }
        for item in args.tasks
    ]
    created = task_service.create_tasks(db, user_id, items, source="chat")
    return {"created_tasks": [_task_dict(t) for t in created]}


def run_list_tasks(db: Session, user_id: int, args: ListTasksArgs) -> dict:
    """List tasks for user_id."""
    return {"tasks": [_task_dict(t) for t in task_service.list_tasks(db, user_id, args.status)]}


def run_update_task(db: Session, user_id: int, args: UpdateTaskArgs) -> dict:
    """Update a task owned by user_id."""
    changes: dict[str, Any] = {"title": args.title, "description": args.description}
    if args.due_date is not None:
        changes["due_date"] = task_service.resolve_due_date(args.due_date)
    return _apply_update(db, user_id, args.task_id, changes)


def run_update_tasks(db: Session, user_id: int, args: UpdateTasksArgs) -> dict:
    """Update multiple or all open tasks (or only those missing a due date) in one commit."""
    changes: dict[str, Any] = {"status": args.status}
    if args.due_date is not None:
        changes["due_date"] = task_service.resolve_due_date(args.due_date)
    try:
        tasks = task_service.update_tasks(
            db,
            user_id,
            changes,
            task_ids=args.task_ids,
            update_all=args.update_all,
            only_missing_due_date=args.only_missing_due_date,
        )
    except InvalidInputError as exc:
        return {"error": exc.message}
    return {"updated_tasks": [_task_dict(t) for t in tasks], "updated_count": len(tasks)}


def run_complete_task(db: Session, user_id: int, args: CompleteTaskArgs) -> dict:
    """Mark a task as done."""
    return _apply_update(db, user_id, args.task_id, {"status": "done"})


def _apply_update(db: Session, user_id: int, task_id: int, changes: dict[str, Any]) -> dict:
    try:
        task = task_service.update_task(db, user_id, task_id, changes)
    except NotFoundError:
        return {"error": f"Task {task_id} not found."}
    return {"updated_task": _task_dict(task)}


def run_delete_task(db: Session, user_id: int, args: DeleteTaskArgs) -> dict:
    """Return a needs_confirmation response instead of deleting immediately."""
    try:
        task = task_service.get_task(db, user_id, args.task_id)
    except NotFoundError:
        return {"error": f"Task {args.task_id} not found."}
    return {
        "needs_confirmation": True,
        "action": "delete_task",
        "target_id": task.id,
        "title": task.title,
        "message": f"Confirm deleting task \"{task.title}\"?",
    }


def run_delete_tasks(db: Session, user_id: int, args: DeleteTasksArgs) -> dict:
    """Return a single needs_confirmation response for a batch of task IDs or all tasks."""
    if not args.task_ids and not args.delete_all:
        return {"error": "Provide task_ids or set delete_all=true."}

    tasks = task_service.find_tasks(db, user_id, args.task_ids or None)
    if not tasks:
        return {"error": "No matching tasks found to delete."}
    return {
        "needs_confirmation": True,
        "action": "delete_tasks",
        "target_ids": [t.id for t in tasks],
        "titles": [t.title for t in tasks],
        "message": f"Confirm deleting {len(tasks)} tasks?",
    }
