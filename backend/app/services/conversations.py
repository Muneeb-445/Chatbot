"""Conversation business rules."""

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.db.models import Conversation, Message
from app.repositories import conversations as conversation_repo


def list_conversations(db: Session, user_id: int) -> list[Conversation]:
    return conversation_repo.list_for_user(db, user_id)


def get_conversation(db: Session, user_id: int, conversation_id: int) -> Conversation:
    conversation = conversation_repo.get(db, user_id, conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found.")
    return conversation


def list_messages(db: Session, user_id: int, conversation_id: int) -> list[Message]:
    return conversation_repo.list_messages(db, user_id, conversation_id)


def rename_conversation(
    db: Session, user_id: int, conversation_id: int, title: str
) -> Conversation:
    conversation = get_conversation(db, user_id, conversation_id)
    conversation.title = title
    db.commit()
    db.refresh(conversation)
    return conversation


def delete_conversation(db: Session, user_id: int, conversation_id: int) -> None:
    """Delete a conversation and all its messages."""
    conversation_repo.delete(db, get_conversation(db, user_id, conversation_id))
    db.commit()
