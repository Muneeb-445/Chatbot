"""Queries for conversations and messages."""

from sqlalchemy.orm import Session

from app.db.models import Conversation, Message


def list_for_user(db: Session, user_id: int) -> list[Conversation]:
    """Return conversations, most recently updated first."""
    return (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .all()
    )


def get(db: Session, user_id: int, conversation_id: int) -> Conversation | None:
    return (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == user_id)
        .first()
    )


def add(db: Session, user_id: int, title: str) -> Conversation:
    conversation = Conversation(user_id=user_id, title=title)
    db.add(conversation)
    return conversation


def delete(db: Session, conversation: Conversation) -> None:
    db.delete(conversation)


def list_messages(db: Session, user_id: int, conversation_id: int) -> list[Message]:
    """Return a conversation's messages, oldest first."""
    return (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id, Message.user_id == user_id)
        .order_by(Message.id.asc())
        .all()
    )


def add_message(
    db: Session,
    user_id: int,
    conversation_id: int,
    role: str,
    content: str,
    metadata_json: str = "{}",
) -> Message:
    message = Message(
        conversation_id=conversation_id,
        user_id=user_id,
        role=role,
        content=content,
        metadata_json=metadata_json,
    )
    db.add(message)
    return message
