"""Long-term memory endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import User
from app.schemas.memories import MemoryCreateRequest, MemoryOut
from app.services import memories as memory_service

router = APIRouter(prefix="/api/memories", tags=["memories"])


@router.get("", response_model=list[MemoryOut])
def list_memories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all saved memories for the current user."""
    return memory_service.list_memories(db, current_user.id)


@router.post("", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
def create_memory(
    payload: MemoryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save a long-term memory after checking for sensitive secrets."""
    return memory_service.create_memory(db, current_user.id, payload.content)


@router.delete("/{memory_id}")
def delete_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a single memory owned by the current user."""
    memory_service.delete_memory(db, current_user.id, memory_id)
    return {"message": "Memory deleted."}


@router.delete("")
def clear_all_memories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete all memories belonging to the current user."""
    memory_service.clear_memories(db, current_user.id)
    return {"message": "All memories cleared."}
