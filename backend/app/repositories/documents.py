"""Queries for uploaded documents."""

from sqlalchemy.orm import Session

from app.db.models import Document


def list_for_user(db: Session, user_id: int) -> list[Document]:
    """Return documents, newest first."""
    return (
        db.query(Document)
        .filter(Document.user_id == user_id)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .all()
    )


def get(db: Session, user_id: int, document_id: int) -> Document | None:
    return (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == user_id)
        .first()
    )


def get_for_processing(db: Session, document_id: int) -> Document | None:
    """Fetch by ID without an owner check. Only for trusted background processing."""
    return db.query(Document).filter(Document.id == document_id).first()


def add(db: Session, user_id: int, *, filename: str, file_path: str, file_size: int) -> Document:
    document = Document(
        user_id=user_id,
        filename=filename,
        file_path=file_path,
        file_size=file_size,
        status="uploading",
    )
    db.add(document)
    return document


def delete(db: Session, document: Document) -> None:
    db.delete(document)
