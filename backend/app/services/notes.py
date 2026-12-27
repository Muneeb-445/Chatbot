"""Note business rules, including keeping embeddings in sync with the text."""

from sqlalchemy.orm import Session

from app.core.exceptions import InvalidInputError, NotFoundError
from app.db.base import utcnow
from app.db.models import Note
from app.integrations.embeddings import cosine_similarity_score, embed_texts
from app.repositories import notes as note_repo


MAX_BODY_CHARS = 20000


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


def find_notes(db: Session, user_id: int, note_ids: list[int]) -> list[Note]:
    """Return all the given notes, or raise an error that names the missing ones."""
    notes = note_repo.find(db, user_id, note_ids)
    missing = sorted(set(note_ids) - {note.id for note in notes})
    if missing:
        raise NotFoundError(f"Notes not found: {', '.join(map(str, missing))}.")
    return notes


def _index(notes: list[Note]) -> None:
    """Embed the notes together, which is faster than one by one."""
    texts = [f"{note.title}\n{note.tags}\n{note.body}".strip() for note in notes]
    for note, embedding in zip(notes, embed_texts(texts)):
        note.embedding = embedding


def create_note(db: Session, user_id: int, *, title: str, body: str = "", tags: str = "") -> Note:
    """Create a note and index it for semantic search."""
    return create_notes(db, user_id, [{"title": title, "body": body, "tags": tags}])[0]


def create_notes(db: Session, user_id: int, items: list[dict[str, str]]) -> list[Note]:
    """Create several notes in one transaction: all of them, or none."""
    created = [
        note_repo.add(
            db, user_id, title=item["title"].strip(), body=item["body"], tags=item["tags"].strip()
        )
        for item in items
    ]
    _index(created)
    db.commit()
    for note in created:
        db.refresh(note)
    return created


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
    _get_note(db, user_id, note_id)
    changes = {"title": title, "body": body, "tags": tags}
    return update_notes(db, user_id, {note_id: changes})[0]


def update_notes(
    db: Session, user_id: int, changes: dict[int, dict[str, str | None]]
) -> list[Note]:
    """Edit several notes, given as {note ID: changes}: all of them, or none.

    "title", "body" and "tags" replace a field, and "append_text" is added below the body.
    None leaves a field unchanged.
    """
    notes = find_notes(db, user_id, list(changes))
    new_bodies = {note.id: _new_body(note, changes[note.id]) for note in notes}
    for note in notes:
        change = changes[note.id]
        if change.get("title") is not None:
            note.title = change["title"].strip()
        if change.get("tags") is not None:
            note.tags = change["tags"].strip()
        note.body = new_bodies[note.id]
        note.updated_at = utcnow()
    _index(notes)
    db.commit()
    for note in notes:
        db.refresh(note)
    return notes


def _new_body(note: Note, change: dict[str, str | None]) -> str:
    body = note.body if change.get("body") is None else change["body"]
    if change.get("append_text"):
        body = f"{body.rstrip()}\n\n{change['append_text'].strip()}".strip()
    if len(body) > MAX_BODY_CHARS:
        raise InvalidInputError(f"Note {note.id} would be longer than {MAX_BODY_CHARS} characters.")
    return body


def delete_note(db: Session, user_id: int, note_id: int) -> None:
    note_repo.delete(db, _get_note(db, user_id, note_id))
    db.commit()


def delete_notes(db: Session, user_id: int, note_ids: list[int]) -> int:
    """Delete several notes and return how many were removed."""
    deleted = note_repo.delete_many(db, user_id, note_ids)
    db.commit()
    return deleted
