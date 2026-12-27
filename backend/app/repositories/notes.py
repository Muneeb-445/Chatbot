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


def find(db: Session, user_id: int, note_ids: list[int]) -> list[Note]:
    """Return the given notes that belong to the user."""
    return (
        db.query(Note)
        .filter(Note.user_id == user_id, Note.id.in_(note_ids))
        .order_by(Note.id)
        .all()
    )


def search(
    db: Session, user_id: int, embedding: list[float], limit: int
) -> list[tuple[Note, float]]:
    """Return (note, cosine distance) pairs, closest first."""
    distance = Note.embedding.cosine_distance(embedding)
    rows = (
        db.query(Note, distance)
        .filter(Note.user_id == user_id, Note.embedding.is_not(None))
        .order_by(distance, Note.id)
        .limit(limit)
        .all()
    )
    return [(note, dist) for note, dist in rows]


def add(db: Session, user_id: int, *, title: str, body: str, tags: str) -> Note:
    note = Note(user_id=user_id, title=title, body=body, tags=tags)
    db.add(note)
    return note


def delete(db: Session, note: Note) -> None:
    db.delete(note)


def delete_many(db: Session, user_id: int, note_ids: list[int]) -> int:
    """Delete the given notes owned by user_id and return how many were removed."""
    return (
        db.query(Note)
        .filter(Note.user_id == user_id, Note.id.in_(note_ids))
        .delete(synchronize_session=False)
    )
