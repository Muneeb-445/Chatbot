"""Task endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import User
from app.schemas.tasks import (
    BulkDeleteTasksRequest,
    TaskCreateRequest,
    TaskOut,
    TaskUpdateRequest,
)
from app.services import tasks as task_service

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskOut])
def list_tasks(
    task_status: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List tasks belonging to the current user."""
    return task_service.list_tasks(db, current_user.id, task_status)


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a task manually."""
    return task_service.create_task(
        db,
        current_user.id,
        title=payload.title,
        description=payload.description,
        due_date=payload.due_date,
        source="manual",
    )


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    payload: TaskUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a task owned by the current user."""
    return task_service.update_task(
        db, current_user.id, task_id, payload.model_dump(exclude_unset=True)
    )


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a task owned by the current user."""
    task_service.delete_task(db, current_user.id, task_id)
    return {"message": "Task deleted."}


@router.post("/bulk-delete")
def bulk_delete_tasks(
    payload: BulkDeleteTasksRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete multiple tasks owned by the current user in one request."""
    return {"deleted_count": task_service.delete_tasks(db, current_user.id, payload.task_ids)}
