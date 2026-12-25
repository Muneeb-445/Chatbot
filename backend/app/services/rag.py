"""PDF text extraction, chunking, vector indexing, and retrieval (RAG)."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from app import database
from app.models import Document
from app.services.embeddings import embed_texts, get_documents_collection
from app.logging_config import log_event

logger = logging.getLogger("chatbot.rag")

CHUNK_WORDS = 500
CHUNK_OVERLAP = 50


def chunk_words(text: str, chunk_size: int = CHUNK_WORDS, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into word chunks of ~500 words with 50-word overlap."""
    words = text.split()
    if not words:
        return []
    if len(words) <= chunk_size:
        return [" ".join(words)]
    chunks: list[str] = []
    step = max(1, chunk_size - overlap)
    for start in range(0, len(words), step):
        piece = words[start : start + chunk_size]
        if not piece:
            break
        chunks.append(" ".join(piece))
        if start + chunk_size >= len(words):
            break
    return chunks


def process_pdf_document(document_id: int) -> None:
    """Background task: extract text per page, chunk, embed, and store in ChromaDB."""
    db = database.SessionLocal()
    started = time.perf_counter()
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc is None:
            return

        doc.status = "processing"
        db.commit()

        reader = PdfReader(doc.file_path)
        doc.page_count = len(reader.pages)

        all_chunks: list[str] = []
        all_metadatas: list[dict[str, Any]] = []
        all_ids: list[str] = []

        for page_idx, page in enumerate(reader.pages, start=1):
            raw_text = (page.extract_text() or "").strip()
            if not raw_text:
                continue
            page_chunks = chunk_words(raw_text)
            for chunk_idx, chunk_text in enumerate(page_chunks):
                all_chunks.append(chunk_text)
                all_metadatas.append(
                    {
                        "user_id": doc.user_id,
                        "document_id": doc.id,
                        "filename": doc.filename,
                        "page": page_idx,
                    }
                )
                all_ids.append(f"doc_{doc.id}_p{page_idx}_c{chunk_idx}")

        if not all_chunks:
            doc.status = "failed"
            doc.error_message = "This PDF seems to be a scan with no readable text."
            db.commit()
            return

        embeddings = embed_texts(all_chunks)
        collection = get_documents_collection()
        collection.upsert(
            ids=all_ids,
            embeddings=embeddings,
            documents=all_chunks,
            metadatas=all_metadatas,
        )

        doc.status = "ready"
        doc.error_message = ""
        db.commit()
        log_event(
            logger,
            "info",
            "document_processed",
            "PDF document processing completed",
            document_id=doc.id,
            user_id=doc.user_id,
            chunk_count=len(all_chunks),
            page_count=doc.page_count,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
    except Exception:
        logger.exception(
            "Failed processing PDF document",
            extra={"event": "document_processing_failed", "document_id": document_id},
        )
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc is not None:
            doc.status = "failed"
            doc.error_message = "Could not read this PDF file."
            db.commit()
    finally:
        db.close()


def search_document_chunks(
    user_id: int,
    query: str,
    document_id: int | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Retrieve the top matching PDF chunks strictly for user_id."""
    collection = get_documents_collection()
    count = collection.count()
    if count == 0:
        return []

    where_filter: dict[str, Any] = (
        {"$and": [{"user_id": user_id}, {"document_id": document_id}]}
        if document_id is not None
        else {"user_id": user_id}
    )

    q_emb = embed_texts([query])[0]
    results = collection.query(
        query_embeddings=[q_emb],
        n_results=min(limit, count),
        where=where_filter,
    )

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    chunks: list[dict[str, Any]] = []
    for text, meta, dist in zip(docs, metas, dists):
        score = round(max(0.0, 1.0 - float(dist)), 4)
        if score < 0.15:
            continue
        chunks.append(
            {
                "document_id": int(meta["document_id"]),
                "filename": meta["filename"],
                "page": int(meta["page"]),
                "text": text,
                "score": score,
            }
        )
    return chunks


def get_document_chunks(user_id: int, document_id: int | None = None) -> list[dict[str, Any]]:
    """Fetch stored chunks for summarization, scoped strictly to user_id."""
    collection = get_documents_collection()
    where_filter: dict[str, Any] = (
        {"$and": [{"user_id": user_id}, {"document_id": document_id}]}
        if document_id is not None
        else {"user_id": user_id}
    )
    res = collection.get(where=where_filter)
    docs = res.get("documents") or []
    metas = res.get("metadatas") or []
    items = []
    for text, meta in zip(docs, metas):
        items.append(
            {
                "document_id": int(meta["document_id"]),
                "filename": meta["filename"],
                "page": int(meta["page"]),
                "text": text,
            }
        )
    items.sort(key=lambda x: (x["document_id"], x["page"]))
    return items


def delete_document_vectors(document_id: int) -> None:
    """Delete all vectors belonging to a document."""
    try:
        get_documents_collection().delete(where={"document_id": document_id})
    except Exception:
        pass


def delete_document_file(file_path: str) -> None:
    """Remove the uploaded PDF file from disk if it exists."""
    try:
        Path(file_path).unlink(missing_ok=True)
    except Exception:
        pass
