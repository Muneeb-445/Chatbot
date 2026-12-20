"""Tasks router: CRUD endpoints scoped strictly to the current user."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Task, User, utcnow
from app.schemas import BulkDeleteTasksRequest, TaskCreateRequest, TaskOut, TaskUpdateRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskOut])
def list_tasks(
    task_status: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List tasks belonging to the current user."""
    query = db.query(Task).filter(Task.user_id == current_user.id)
    if task_status in ("open", "done"):
        query = query.filter(Task.status == task_status)
    return query.order_by(Task.due_date.asc().nullslast(), Task.id.desc()).all()


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a task manually."""
    task = Task(
        user_id=current_user.id,
        title=payload.title,
        description=payload.description.strip(),
        due_date=payload.due_date,
        status="open",
        source="manual",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    payload: TaskUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a task owned by the current user."""
    task = db.query(Task).filter(Task.id == task_id, Task.user_id == current_user.id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")

    data = payload.model_dump(exclude_unset=True)
    if "title" in data and data["title"] is not None:
        task.title = data["title"].strip()
    if "description" in data and data["description"] is not None:
        task.description = data["description"].strip()
    if "due_date" in data:
        task.due_date = data["due_date"]
    if "status" in data and data["status"] is not None:
        task.status = data["status"]
    task.updated_at = utcnow()
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a task owned by the current user."""
    task = db.query(Task).filter(Task.id == task_id, Task.user_id == current_user.id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    db.delete(task)
    db.commit()
    return {"message": "Task deleted."}


@router.post("/bulk-delete")
def bulk_delete_tasks(
    payload: BulkDeleteTasksRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete multiple tasks owned by the current user in one request."""
    deleted = (
        db.query(Task)
        .filter(Task.user_id == current_user.id, Task.id.in_(payload.task_ids))
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"deleted_count": deleted}
