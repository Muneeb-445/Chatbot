"""Note business rules, including keeping the search index in sync."""

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.db.base import utcnow
from app.db.models import Note
from app.integrations import vector_store
from app.integrations.embeddings import embed_texts
from app.repositories import notes as note_repo


def _index_note(note: Note) -> None:
    text = f"{note.title}\n{note.tags}\n{note.body}".strip()
    vector_store.upsert_note(note.user_id, note.id, text, embed_texts([text])[0])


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
    hits = vector_store.search_notes(user_id, query.strip(), limit=limit)
    if not hits:
        return []
    notes = note_repo.get_many(db, user_id, [h["note_id"] for h in hits])
    notes_by_id = {n.id: n for n in notes}
    return [(notes_by_id[h["note_id"]], h["score"]) for h in hits if h["note_id"] in notes_by_id]


def create_note(db: Session, user_id: int, *, title: str, body: str = "", tags: str = "") -> Note:
    """Create a note and index it for semantic search."""
    note = note_repo.add(db, user_id, title=title.strip(), body=body, tags=tags.strip())
    db.commit()
    db.refresh(note)
    _index_note(note)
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
    note.updated_at = utcnow()
    db.commit()
    db.refresh(note)
    _index_note(note)
    return note


def delete_note(db: Session, user_id: int, note_id: int) -> None:
    """Delete a note and its search vector."""
    note_repo.delete(db, _get_note(db, user_id, note_id))
    db.commit()
    vector_store.delete_note(note_id)
