"""Queries for uploaded documents and their text chunks."""

from sqlalchemy.orm import Session

from app.db.models import Document, DocumentChunk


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


def list_ready_ids(db: Session) -> list[int]:
    """Return the IDs of all users' processed documents. Only for maintenance scripts."""
    rows = db.query(Document.id).filter(Document.status == "ready").order_by(Document.id)
    return [document_id for (document_id,) in rows]


def delete_chunks(db: Session, document: Document) -> int:
    """Delete a document's chunks and return how many there were."""
    return (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document.id)
        .delete(synchronize_session=False)
    )


def add_chunk(
    db: Session,
    document: Document,
    *,
    page: int,
    chunk_index: int,
    text: str,
    embedding: list[float],
) -> None:
    db.add(
        DocumentChunk(
            document_id=document.id,
            user_id=document.user_id,
            page=page,
            chunk_index=chunk_index,
            text=text,
            embedding=embedding,
        )
    )


def search_chunks(
    db: Session, user_id: int, embedding: list[float], document_id: int | None, limit: int
) -> list[tuple[DocumentChunk, str, float]]:
    """Return (chunk, filename, cosine distance) rows, closest first."""
    distance = DocumentChunk.embedding.cosine_distance(embedding)
    query = (
        db.query(DocumentChunk, Document.filename, distance)
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(DocumentChunk.user_id == user_id)
    )
    if document_id is not None:
        query = query.filter(DocumentChunk.document_id == document_id)
    rows = query.order_by(distance, DocumentChunk.id).limit(limit).all()
    return [(chunk, filename, dist) for chunk, filename, dist in rows]


def list_chunks(
    db: Session, user_id: int, document_id: int | None = None
) -> list[tuple[DocumentChunk, str]]:
    """Return (chunk, filename) rows in reading order."""
    query = (
        db.query(DocumentChunk, Document.filename)
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(DocumentChunk.user_id == user_id)
    )
    if document_id is not None:
        query = query.filter(DocumentChunk.document_id == document_id)
    rows = query.order_by(
        DocumentChunk.document_id, DocumentChunk.page, DocumentChunk.chunk_index
    ).all()
    return [(chunk, filename) for chunk, filename in rows]
