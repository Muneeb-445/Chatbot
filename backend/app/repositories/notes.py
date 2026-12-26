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


def add(
    db: Session, user_id: int, *, title: str, body: str, tags: str, embedding: list[float]
) -> Note:
    note = Note(user_id=user_id, title=title, body=body, tags=tags, embedding=embedding)
    db.add(note)
    return note


def delete(db: Session, note: Note) -> None:
    db.delete(note)
