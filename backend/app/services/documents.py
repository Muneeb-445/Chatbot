"""Document upload, background processing, and deletion."""

import logging
import time
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import InvalidInputError, NotFoundError, PayloadTooLargeError
from app.core.logging_config import log_event
from app.db import session as db_session
from app.db.models import Document
from app.ingestion.loaders.pdf import has_pdf_signature, is_readable_pdf
from app.ingestion.loaders.registry import load_document
from app.ingestion.pipeline import index_document
from app.integrations import file_storage, vector_store
from app.repositories import documents as document_repo

logger = logging.getLogger("chatbot.rag")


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
        chunk_count = index_document(
            loaded,
            user_id=document.user_id,
            document_id=document.id,
            filename=document.filename,
        )
        if chunk_count == 0:
            document.status = "failed"
            document.error_message = "This PDF seems to be a scan with no readable text."
            db.commit()
            return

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
            chunk_count=chunk_count,
            page_count=document.page_count,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
    except Exception:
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
    """Delete a document's database row, vectors, and stored file."""
    document = get_document(db, user_id, document_id)
    file_key = document.file_path
    document_repo.delete(db, document)
    db.commit()
    vector_store.delete_document(document_id)
    file_storage.delete(file_key)
