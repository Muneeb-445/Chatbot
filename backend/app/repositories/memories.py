"""Queries for long-term memories."""

from sqlalchemy.orm import Session

from app.db.models import Memory


def list_for_user(db: Session, user_id: int) -> list[Memory]:
    """Return memories, newest first."""
    return (
        db.query(Memory)
        .filter(Memory.user_id == user_id)
        .order_by(Memory.created_at.desc(), Memory.id.desc())
        .all()
    )


def list_contents(db: Session, user_id: int) -> list[str]:
    """Return memory texts, oldest first."""
    rows = db.query(Memory).filter(Memory.user_id == user_id).order_by(Memory.id.asc()).all()
    return [m.content for m in rows]


def get(db: Session, user_id: int, memory_id: int) -> Memory | None:
    return db.query(Memory).filter(Memory.id == memory_id, Memory.user_id == user_id).first()


def add(db: Session, user_id: int, content: str) -> Memory:
    memory = Memory(user_id=user_id, content=content)
    db.add(memory)
    return memory


def delete(db: Session, memory: Memory) -> None:
    db.delete(memory)


def delete_all(db: Session, user_id: int) -> None:
    db.query(Memory).filter(Memory.user_id == user_id).delete()
