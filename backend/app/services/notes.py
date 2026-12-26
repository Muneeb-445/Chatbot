"""Note business rules, including keeping embeddings in sync with the text."""

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.db.base import utcnow
from app.db.models import Note
from app.integrations.embeddings import cosine_similarity_score, embed_texts
from app.repositories import notes as note_repo


def _embed_note(title: str, tags: str, body: str) -> list[float]:
    return embed_texts([f"{title}\n{tags}\n{body}".strip()])[0]


def _get_note(db: Session, user_id: int, note_id: int) -> Note:
    note = note_repo.get(db, user_id, note_id)
    if note is None:
        raise NotFoundError("Note not found.")
    return note


def list_notes(db: Session, user_id: int) -> list[Note]:
    return note_repo.list_for_user(db, user_id)


def search_notes(
    db: Session, user_id: int, query: str, limit: int = 10
) -> list[tuple[Note, float]]:
    """Return (note, relevance score) pairs, best match first."""
    matches = note_repo.search(db, user_id, embed_texts([query.strip()])[0], limit)
    return [(note, cosine_similarity_score(distance)) for note, distance in matches]


def create_note(db: Session, user_id: int, *, title: str, body: str = "", tags: str = "") -> Note:
    """Create a note and index it for semantic search."""
    title, tags = title.strip(), tags.strip()
    embedding = _embed_note(title, tags, body)
    note = note_repo.add(
        db, user_id, title=title, body=body, tags=tags, embedding=embedding
    )
    db.commit()
    db.refresh(note)
    return note


def update_note(
    db: Session,
    user_id: int,
    note_id: int,
    *,
    title: str | None = None,
    body: str | None = None,
    tags: str | None = None,
) -> Note:
    """Edit a note and re-index it. None leaves a field unchanged."""
    note = _get_note(db, user_id, note_id)
    if title is not None:
        note.title = title.strip()
    if body is not None:
        note.body = body
    if tags is not None:
        note.tags = tags.strip()
    note.embedding = _embed_note(note.title, note.tags, note.body)
    note.updated_at = utcnow()
    db.commit()
    db.refresh(note)
    return note


def delete_note(db: Session, user_id: int, note_id: int) -> None:
    note_repo.delete(db, _get_note(db, user_id, note_id))
    db.commit()
