"""Queries for notes."""

from sqlalchemy.orm import Session

from app.db.models import Note


def list_for_user(db: Session, user_id: int) -> list[Note]:
    """Return notes, most recently updated first."""
    return (
        db.query(Note)
        .filter(Note.user_id == user_id)
        .order_by(Note.updated_at.desc(), Note.id.desc())
        .all()
    )


def get(db: Session, user_id: int, note_id: int) -> Note | None:
    return db.query(Note).filter(Note.id == note_id, Note.user_id == user_id).first()


def get_many(db: Session, user_id: int, note_ids: list[int]) -> list[Note]:
    return db.query(Note).filter(Note.user_id == user_id, Note.id.in_(note_ids)).all()


def add(db: Session, user_id: int, *, title: str, body: str, tags: str) -> Note:
    note = Note(user_id=user_id, title=title, body=body, tags=tags)
    db.add(note)
    return note


def delete(db: Session, note: Note) -> None:
    db.delete(note)
