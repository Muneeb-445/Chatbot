"""Note endpoints: CRUD and semantic search."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import User
from app.schemas.notes import (
    BulkDeleteNotesRequest,
    NoteCreateRequest,
    NoteOut,
    NoteSearchHitOut,
    NoteUpdateRequest,
)
from app.services import notes as note_service

router = APIRouter(prefix="/api/notes", tags=["notes"])


@router.get("/search", response_model=list[NoteSearchHitOut])
def search_notes(
    q: str = Query(..., min_length=1, max_length=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search the current user's notes by meaning and return relevance scores."""
    return [
        NoteSearchHitOut(**NoteOut.model_validate(note).model_dump(), score=score)
        for note, score in note_service.search_notes(db, current_user.id, q)
    ]


@router.get("", response_model=list[NoteOut])
def list_notes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all notes owned by the current user."""
    return note_service.list_notes(db, current_user.id)


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: NoteCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a note and index it for semantic search."""
    return note_service.create_note(
        db, current_user.id, title=payload.title, body=payload.body, tags=payload.tags
    )


@router.patch("/{note_id}", response_model=NoteOut)
def update_note(
    note_id: int,
    payload: NoteUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Edit a note owned by the current user and refresh its embedding."""
    return note_service.update_note(
        db, current_user.id, note_id, title=payload.title, body=payload.body, tags=payload.tags
    )


@router.delete("/{note_id}")
def delete_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a note."""
    note_service.delete_note(db, current_user.id, note_id)
    return {"message": "Note deleted."}


@router.post("/bulk-delete")
def bulk_delete_notes(
    payload: BulkDeleteNotesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete multiple notes owned by the current user in one request."""
    return {"deleted_count": note_service.delete_notes(db, current_user.id, payload.note_ids)}
