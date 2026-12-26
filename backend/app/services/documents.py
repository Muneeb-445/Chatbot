"""Document upload, background processing, search, and deletion."""

import logging
import time
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import InvalidInputError, NotFoundError, PayloadTooLargeError
from app.core.logging_config import log_event
from app.db import session as db_session
from app.db.models import Document
from app.ingestion.loaders.pdf import has_pdf_signature, is_readable_pdf
from app.ingestion.loaders.registry import load_document
from app.ingestion.pipeline import build_chunks
from app.integrations import file_storage
from app.integrations.embeddings import cosine_similarity_score, embed_texts
from app.repositories import documents as document_repo

logger = logging.getLogger("chatbot.rag")

MIN_RELEVANCE_SCORE = 0.15


def list_documents(db: Session, user_id: int) -> list[Document]:
    return document_repo.list_for_user(db, user_id)


def get_document(db: Session, user_id: int, document_id: int) -> Document:
    document = document_repo.get(db, user_id, document_id)
    if document is None:
        raise NotFoundError("Document not found.")
    return document


def _validate_pdf(filename: str, content: bytes) -> None:
    max_mb = get_settings().MAX_UPLOAD_MB
    if not filename.lower().endswith(".pdf"):
        raise InvalidInputError("Only PDF files (.pdf) are supported.")
    if len(content) == 0:
        raise InvalidInputError("The uploaded file is empty.")
    if len(content) > max_mb * 1024 * 1024:
        raise PayloadTooLargeError(f"File exceeds the {max_mb} MB limit.")
    if not has_pdf_signature(content):
        raise InvalidInputError("This file does not appear to be a valid PDF.")
    if not is_readable_pdf(content):
        raise InvalidInputError(
            "Could not open this PDF. The file may be corrupted or encrypted."
        )


def upload_document(db: Session, user_id: int, filename: str | None, content: bytes) -> Document:
    """Validate and store a PDF. The caller then schedules process_document."""
    name = Path(filename or "document.pdf").name
    _validate_pdf(name, content)
    key = file_storage.save(user_id, name, content)
    document = document_repo.add(
        db, user_id, filename=name, file_path=key, file_size=len(content)
    )
    db.commit()
    db.refresh(document)
    return document


def process_document(document_id: int) -> None:
    """Background job: ingest a stored document and record the outcome."""
    db = db_session.SessionLocal()
    started = time.perf_counter()
    try:
        document = document_repo.get_for_processing(db, document_id)
        if document is None:
            return

        document.status = "processing"
        db.commit()

        loaded = load_document(file_storage.resolve(document.file_path))
        document.page_count = loaded.page_count
        chunks = build_chunks(loaded)
        if not chunks:
            document.status = "failed"
            document.error_message = "This PDF seems to be a scan with no readable text."
            db.commit()
            return

        for chunk in chunks:
            document_repo.add_chunk(
                db,
                document,
                page=chunk.page,
                chunk_index=chunk.index,
                text=chunk.text,
                embedding=chunk.embedding,
            )
        document.status = "ready"
        document.error_message = ""
        db.commit()
        log_event(
            logger,
            "info",
            "document_processed",
            "PDF document processing completed",
            document_id=document.id,
            user_id=document.user_id,
            chunk_count=len(chunks),
            page_count=document.page_count,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
    except Exception:
        db.rollback()
        logger.exception(
            "Failed processing PDF document",
            extra={"event": "document_processing_failed", "document_id": document_id},
        )
        document = document_repo.get_for_processing(db, document_id)
        if document is not None:
            document.status = "failed"
            document.error_message = "Could not read this PDF file."
            db.commit()
    finally:
        db.close()


def delete_document(db: Session, user_id: int, document_id: int) -> None:
    """Delete a document and its stored file. The database removes its chunks."""
    document = get_document(db, user_id, document_id)
    file_key = document.file_path
    document_repo.delete(db, document)
    db.commit()
    file_storage.delete(file_key)


def search_chunks(
    db: Session, user_id: int, query: str, document_id: int | None = None, limit: int = 5
) -> list[dict[str, Any]]:
    """Return the most relevant chunks owned by user_id, dropping weak matches."""
    matches = document_repo.search_chunks(
        db, user_id, embed_texts([query.strip()])[0], document_id, limit
    )
    results = [
        {
            "document_id": chunk.document_id,
            "filename": filename,
            "page": chunk.page,
            "text": chunk.text,
            "score": cosine_similarity_score(distance),
        }
        for chunk, filename, distance in matches
    ]
    return [r for r in results if r["score"] >= MIN_RELEVANCE_SCORE]


def summarize_documents(
    db: Session, user_id: int, document_id: int | None = None
) -> tuple[str, int]:
    """Build an extractive summary with page citations.

    Combines the opening text of each group of three chunks. Returns the summary
    and the number of chunks it covers; ("", 0) when there is nothing to read.
    """
    rows = document_repo.list_chunks(db, user_id, document_id)
    if not rows:
        return "", 0
    lines: list[str] = []
    for i in range(0, len(rows), 3):
        group = rows[i : i + 3]
        (first, filename), (last, _) = group[0], group[-1]
        page_span = (
            f"p. {first.page}" if first.page == last.page else f"pp. {first.page}-{last.page}"
        )
        excerpt = " ".join(chunk.text[:220].strip() for chunk, _ in group)
        lines.append(f"- [{filename}, {page_span}] {excerpt}...")
    return "Here is a summary of your document:\n" + "\n".join(lines), len(rows)
