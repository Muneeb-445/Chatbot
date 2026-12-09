"""Notes router: CRUD and semantic search scoped strictly to the current user."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Note, User, utcnow
from app.schemas import NoteCreateRequest, NoteOut, NoteSearchHitOut, NoteUpdateRequest
from app.security import get_current_user
from app.services.embeddings import (
    delete_note_vector,
    search_note_vectors,
    upsert_note_vector,
)

router = APIRouter(prefix="/api/notes", tags=["notes"])


@router.get("/search", response_model=list[NoteSearchHitOut])
def search_notes(
    q: str = Query(..., min_length=1, max_length=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search the current user's notes by meaning and return relevance scores."""
    hits = search_note_vectors(current_user.id, q.strip(), limit=10)
    if not hits:
        return []

    note_ids = [h["note_id"] for h in hits]
    notes_by_id = {
        n.id: n
        for n in db.query(Note)
        .filter(Note.user_id == current_user.id, Note.id.in_(note_ids))
        .all()
    }

    results: list[NoteSearchHitOut] = []
    for h in hits:
        note = notes_by_id.get(h["note_id"])
        if note is None:
            continue
        results.append(
            NoteSearchHitOut(
                id=note.id,
                title=note.title,
                body=note.body,
                tags=note.tags,
                created_at=note.created_at,
                updated_at=note.updated_at,
                score=h["score"],
            )
        )
    return results


@router.get("", response_model=list[NoteOut])
def list_notes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all notes owned by the current user."""
    return (
        db.query(Note)
        .filter(Note.user_id == current_user.id)
        .order_by(Note.updated_at.desc(), Note.id.desc())
        .all()
    )


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: NoteCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a note and index it in ChromaDB."""
    note = Note(
        user_id=current_user.id,
        title=payload.title,
        body=payload.body,
        tags=payload.tags.strip(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    upsert_note_vector(current_user.id, note.id, note.title, note.body, note.tags)
    return note


@router.patch("/{note_id}", response_model=NoteOut)
def update_note(
    note_id: int,
    payload: NoteUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Edit a note owned by the current user and re-index its vector."""
    note = db.query(Note).filter(Note.id == note_id, Note.user_id == current_user.id).first()
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")

    if payload.title is not None:
        note.title = payload.title.strip()
    if payload.body is not None:
        note.body = payload.body
    if payload.tags is not None:
        note.tags = payload.tags.strip()
    note.updated_at = utcnow()
    db.commit()
    db.refresh(note)

    upsert_note_vector(current_user.id, note.id, note.title, note.body, note.tags)
    return note


@router.delete("/{note_id}")
def delete_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a note and remove its vector from ChromaDB."""
    note = db.query(Note).filter(Note.id == note_id, Note.user_id == current_user.id).first()
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")
    db.delete(note)
    db.commit()
    delete_note_vector(note_id)
    return {"message": "Note deleted."}
