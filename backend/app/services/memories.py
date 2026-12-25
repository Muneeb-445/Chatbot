"""Long-term memory rules, including the sensitive-data filter."""

import re

from sqlalchemy.orm import Session

from app.core.exceptions import InvalidInputError, NotFoundError
from app.db.models import Memory
from app.repositories import memories as memory_repo

_SENSITIVE_PATTERNS = [
    re.compile(r"\b(?:\d[ -]*?){13,19}\b"),  # Credit/debit card numbers
    re.compile(r"(?i)\b(password|passwd|pin\s*code|cvv|secret\s*key|api\s*key)\s*[:=is]+\s*\S+"),
    re.compile(r"\b(sk-|gsk_)[A-Za-z0-9_-]{10,}\b"),  # API keys
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # SSN
]


def contains_sensitive_secret(text: str) -> bool:
    """Return True if text appears to contain passwords, card numbers, or API keys."""
    return any(p.search(text) for p in _SENSITIVE_PATTERNS)


def list_memories(db: Session, user_id: int) -> list[Memory]:
    return memory_repo.list_for_user(db, user_id)


def create_memory(db: Session, user_id: int, content: str) -> Memory:
    """Save a memory unless it appears to contain a secret."""
    text = content.strip()
    if contains_sensitive_secret(text):
        raise InvalidInputError(
            "For your security, I cannot store passwords, card numbers, or API keys in memory."
        )
    memory = memory_repo.add(db, user_id, text)
    db.commit()
    db.refresh(memory)
    return memory


def delete_memory(db: Session, user_id: int, memory_id: int) -> None:
    memory = memory_repo.get(db, user_id, memory_id)
    if memory is None:
        raise NotFoundError("Memory not found.")
    memory_repo.delete(db, memory)
    db.commit()


def clear_memories(db: Session, user_id: int) -> None:
    memory_repo.delete_all(db, user_id)
    db.commit()
