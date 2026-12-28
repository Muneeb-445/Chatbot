"""Document upload, background processing, search, and deletion."""

import logging
import time
from itertools import zip_longest
from pathlib import Path
from threading import Lock
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import InvalidInputError, NotFoundError, PayloadTooLargeError
from app.core.logging_config import log_event
from app.db import session as db_session
from app.db.models import Document, DocumentChunk
from app.ingestion.loaders.base import LoadedDocument
from app.ingestion.loaders.pdf import has_pdf_signature, is_readable_pdf, needs_password
from app.ingestion.loaders.registry import load_document
from app.ingestion.pipeline import EmbeddedChunk, build_chunks
from app.integrations import file_storage
from app.integrations.embeddings import cosine_similarity_score, embed_texts
from app.integrations.reranker import score_texts
from app.repositories import documents as document_repo

logger = logging.getLogger("chatbot.rag")

MIN_RELEVANCE_SCORE = 0.15  # vector search
MIN_KEYWORD_COVERAGE = 0.15  # drops chunks that only share a common word with the question
SEARCH_RESULT_LIMIT = 8
RERANK_CANDIDATES = 40  # chunks the reranker chooses from; more takes longer

# A chunk, its file name, and its cosine distance to the question
ChunkMatch = tuple[DocumentChunk, str, float]

# One PDF at a time limits CPU and memory use, and PDFium is not thread-safe
_processing_lock = Lock()
MAX_SUMMARY_EXCERPTS = 30
MAX_SUMMARY_CHARS = 9000  # shared by the excerpts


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
    if needs_password(content):
        raise InvalidInputError(
            "This PDF is protected with a password. Remove the password and upload it again."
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


def retry_document(db: Session, user_id: int, document_id: int) -> Document:
    """Prepare a failed PDF for another try. The caller then schedules process_document."""
    document = get_document(db, user_id, document_id)
    if not document_repo.restart_failed(db, user_id, document_id):
        raise InvalidInputError("Only a PDF that could not be read can be tried again.")
    db.commit()
    db.refresh(document)
    return document


def process_document(document_id: int) -> None:
    """Background job: ingest a stored document and record the outcome.

    Waits while another document is being processed.
    """
    with _processing_lock:
        _process_document(document_id)


def _process_document(document_id: int) -> None:
    db = db_session.SessionLocal()
    started = time.perf_counter()
    try:
        document = document_repo.get_for_processing(db, document_id)
        if document is None:
            return

        document.status = "processing"
        db.commit()

        read_started = time.perf_counter()
        loaded = load_document(file_storage.resolve(document.file_path))
        chunk_started = time.perf_counter()
        chunks = build_chunks(loaded)
        save_started = time.perf_counter()
        document.page_count = loaded.page_count
        if not chunks:
            document.status = "failed"
            document.error_message = "No readable text found"
            db.commit()
            log_event(
                logger,
                "warning",
                "document_processing_failed",
                "PDF document has no readable text",
                document_id=document.id,
                user_id=document.user_id,
                reason="no readable text",
                duration_ms=round((time.perf_counter() - started) * 1000, 2),
            )
            return

        _store_chunks(db, document, loaded, chunks)
        db.commit()
        finished = time.perf_counter()
        stages = {
            "Read text and tables": chunk_started - read_started,
            "Clean, chunk, embed": save_started - chunk_started,
            "Save": finished - save_started,
        }
        log_event(
            logger,
            "info",
            "document_processed",
            "PDF document processing completed",
            document_id=document.id,
            user_id=document.user_id,
            chunk_count=len(chunks),
            page_count=document.page_count,
            duration_ms=round((finished - started) * 1000, 2),
            stages=[
                {"stage": name, "duration_ms": round(seconds * 1000, 2)}
                for name, seconds in stages.items()
            ],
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


def _store_chunks(
    db: Session, document: Document, loaded: LoadedDocument, chunks: list[EmbeddedChunk]
) -> None:
    for chunk in chunks:
        document_repo.add_chunk(
            db,
            document,
            page=chunk.page,
            chunk_index=chunk.index,
            text=chunk.text,
            embedding=chunk.embedding,
            is_reference=chunk.is_reference,
        )
    document.page_count = loaded.page_count
    document.status = "ready"
    document.error_message = _unreadable_pages_message(loaded)


def list_ready_document_ids(db: Session) -> list[int]:
    return document_repo.list_ready_ids(db)


def reprocess_document(document_id: int) -> tuple[int, int]:
    """Replace a document's chunks using the current pipeline.

    Returns the old and new number of chunks. The old chunks stay searchable until the
    new ones are ready, and are kept when anything fails.
    """
    with _processing_lock:
        with db_session.SessionLocal() as db:
            document = document_repo.get_for_processing(db, document_id)
            if document is None:
                raise NotFoundError("Document not found.")
            path = file_storage.resolve(document.file_path)

        loaded = load_document(path)
        chunks = build_chunks(loaded)
        if not chunks:
            raise InvalidInputError("No readable text was found.")

        with db_session.SessionLocal() as db:
            document = document_repo.get_for_processing(db, document_id)
            if document is None:
                raise NotFoundError("Document was deleted in the meantime.")
            old_count = document_repo.delete_chunks(db, document)
            _store_chunks(db, document, loaded, chunks)
            db.commit()
        return old_count, len(chunks)


def _unreadable_pages_message(loaded: LoadedDocument) -> str:
    """Tell the user which scanned pages are missing from search, if any."""
    pages = loaded.unreadable_pages
    if not pages:
        return ""
    listed = ", ".join(map(str, pages[:10])) + (", ..." if len(pages) > 10 else "")
    return f"{len(pages)} of {loaded.page_count} pages could not be read (scanned): {listed}"


def delete_document(db: Session, user_id: int, document_id: int) -> None:
    """Delete a document and its stored file. The database removes its chunks."""
    document = get_document(db, user_id, document_id)
    file_key = document.file_path
    document_repo.delete(db, document)
    db.commit()
    file_storage.delete(file_key)


def search_chunks(
    db: Session,
    user_id: int,
    query: str,
    document_id: int | None = None,
    limit: int = SEARCH_RESULT_LIMIT,
    include_references: bool = False,
) -> list[dict[str, Any]]:
    """Return the most relevant chunks owned by user_id, dropping weak matches.

    Combines keyword search, which is good at names and numbers, with vector search, which
    also finds other wordings. The reranker then picks the best of the combined list.
    Lists of sources are left out unless include_references is set.
    """
    query = query.strip()
    rerank = get_settings().RERANK_ENABLED
    count = max(limit, RERANK_CANDIDATES) if rerank else limit
    embedding = embed_texts([query])[0]
    by_keyword = document_repo.search_chunks_by_keyword(
        db, user_id, query, embedding, document_id, count, MIN_KEYWORD_COVERAGE, include_references
    )
    by_meaning = [
        match
        for match in document_repo.search_chunks(
            db, user_id, embedding, document_id, count, include_references
        )
        if cosine_similarity_score(match[2]) >= MIN_RELEVANCE_SCORE
    ]
    matches = _take_in_turn(by_keyword, by_meaning)[:count]
    if rerank and len(matches) > 1:
        matches = _rerank(query, matches)[:limit]
    return [
        {
            "document_id": chunk.document_id,
            "filename": filename,
            "page": chunk.page,
            "text": chunk.text,
            "score": cosine_similarity_score(distance),
        }
        for chunk, filename, distance in matches
    ]


def _take_in_turn(*lists: list[ChunkMatch]) -> list[ChunkMatch]:
    """Merge ranked lists without duplicates: every first place, then every second, ..."""
    merged: dict[int, ChunkMatch] = {}
    for row in zip_longest(*lists):
        for match in row:
            if match is not None:
                merged.setdefault(match[0].id, match)
    return list(merged.values())


def _rerank(query: str, matches: list[ChunkMatch]) -> list[ChunkMatch]:
    """Put the chunks that answer the question best first. Keeps the order on failure."""
    scores = score_texts(query, [chunk.text for chunk, _, _ in matches])
    if scores is None:
        return matches
    order = sorted(range(len(matches)), key=lambda i: scores[i], reverse=True)
    return [matches[i] for i in order]


def summarize_documents(
    db: Session, user_id: int, document_id: int | None = None
) -> tuple[str, int]:
    """Build an extractive summary with page citations.

    Uses the opening text of up to MAX_SUMMARY_EXCERPTS chunks, spread evenly so long
    documents are covered from start to end. Short documents are included in full: a
    text cut in the middle invites the model to make up the rest. Returns the summary and the total number
    of chunks; ("", 0) when there is nothing to read.
    """
    rows = document_repo.list_chunks(db, user_id, document_id)
    if not rows:
        return "", 0
    count = min(len(rows), MAX_SUMMARY_EXCERPTS)
    lines: list[str] = []
    for i in range(count):
        chunk, filename = rows[i * len(rows) // count]
        excerpt = chunk.text[: MAX_SUMMARY_CHARS // count].strip()
        cut = "... (cut)" if len(excerpt) < len(chunk.text) else ""
        lines.append(f"- [{filename}, p. {chunk.page}] {excerpt}{cut}")
    return "Here is a summary of your document:\n" + "\n".join(lines), len(rows)
