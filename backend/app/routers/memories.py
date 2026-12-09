"""Long-term memory router and sensitive-data filter."""

import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Memory, User
from app.schemas import MemoryCreateRequest, MemoryOut
from app.security import get_current_user

router = APIRouter(prefix="/api/memories", tags=["memories"])

_SENSITIVE_PATTERNS = [
    re.compile(r"\b(?:\d[ -]*?){13,19}\b"),  # Credit/debit card numbers
    re.compile(r"(?i)\b(password|passwd|pin\s*code|cvv|secret\s*key|api\s*key)\s*[:=is]+\s*\S+"),
    re.compile(r"\b(sk-|gsk_)[A-Za-z0-9_-]{10,}\b"),  # API keys
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # SSN
]


def contains_sensitive_secret(text: str) -> bool:
    """Return True if text appears to contain passwords, card numbers, or API keys."""
    return any(p.search(text) for p in _SENSITIVE_PATTERNS)


@router.get("", response_model=list[MemoryOut])
def list_memories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all saved memories for the current user."""
    return (
        db.query(Memory)
        .filter(Memory.user_id == current_user.id)
        .order_by(Memory.created_at.desc(), Memory.id.desc())
        .all()
    )


@router.post("", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
def create_memory(
    payload: MemoryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save a long-term memory after checking for sensitive secrets."""
    if contains_sensitive_secret(payload.content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="For your security, I cannot store passwords, card numbers, or API keys in memory.",
        )
    mem = Memory(user_id=current_user.id, content=payload.content)
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return mem


@router.delete("/{memory_id}")
def delete_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a single memory owned by the current user."""
    mem = (
        db.query(Memory)
        .filter(Memory.id == memory_id, Memory.user_id == current_user.id)
        .first()
    )
    if mem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    db.delete(mem)
    db.commit()
    return {"message": "Memory deleted."}


@router.delete("")
def clear_all_memories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete all memories belonging to the current user."""
    db.query(Memory).filter(Memory.user_id == current_user.id).delete()
    db.commit()
    return {"message": "All memories cleared."}
