"""Conversation endpoints: list, open, rename, and delete."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import User
from app.schemas.conversations import (
    ConversationDetailOut,
    ConversationOut,
    ConversationRenameRequest,
)
from app.services import conversations as conversation_service

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List the current user's conversations, most recently updated first."""
    return conversation_service.list_conversations(db, current_user.id)


@router.get("/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Open a single conversation and its messages (owned by current user)."""
    conv = conversation_service.get_conversation(db, current_user.id, conversation_id)
    return ConversationDetailOut(
        id=conv.id,
        title=conv.title,
        summary=conv.summary,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=conversation_service.list_messages(db, current_user.id, conv.id),
    )


@router.patch("/{conversation_id}", response_model=ConversationOut)
def rename_conversation(
    conversation_id: int,
    payload: ConversationRenameRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Rename a conversation owned by the current user."""
    return conversation_service.rename_conversation(
        db, current_user.id, conversation_id, payload.title
    )


@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a conversation and all its messages."""
    conversation_service.delete_conversation(db, current_user.id, conversation_id)
    return {"message": "Conversation deleted."}
