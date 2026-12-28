"""Queries for uploaded documents and their text chunks."""

from sqlalchemy import text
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


def restart_failed(db: Session, user_id: int, document_id: int) -> bool:
    """Set a failed document back to processing. False when it is not failed (any more).

    One statement, so of two requests at the same time only one gets True.
    """
    changed = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.user_id == user_id,
            Document.status == "failed",
        )
        .update({"status": "processing", "error_message": ""}, synchronize_session=False)
    )
    return changed == 1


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
    is_reference: bool = False,
) -> None:
    db.add(
        DocumentChunk(
            document_id=document.id,
            user_id=document.user_id,
            page=page,
            chunk_index=chunk_index,
            text=text,
            embedding=embedding,
            is_reference=is_reference,
        )
    )


def search_chunks(
    db: Session,
    user_id: int,
    embedding: list[float],
    document_id: int | None,
    limit: int,
    include_references: bool = False,
) -> list[tuple[DocumentChunk, str, float]]:
    """Search by meaning. Return (chunk, filename, cosine distance) rows, closest first."""
    distance = DocumentChunk.embedding.cosine_distance(embedding)
    query = (
        db.query(DocumentChunk, Document.filename, distance)
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(DocumentChunk.user_id == user_id)
    )
    if document_id is not None:
        query = query.filter(DocumentChunk.document_id == document_id)
    if not include_references:
        query = query.filter(DocumentChunk.is_reference.is_(False))
    rows = query.order_by(distance, DocumentChunk.id).limit(limit).all()
    return [(chunk, filename, dist) for chunk, filename, dist in rows]


# BM25: a word counts more when few chunks have it, which PostgreSQL's ts_rank ignores.
# Coverage is the share of the question's total word weight that a chunk contains.
_KEYWORD_SEARCH = text(
    """
    WITH terms AS (
        SELECT unnest(tsvector_to_array(to_tsvector('english', :query))) AS word
    ),
    scope AS (
        SELECT id, search_vector, length(search_vector) AS size
        FROM document_chunks
        WHERE user_id = :user_id
          AND (CAST(:document_id AS integer) IS NULL OR document_id = :document_id)
          AND (:include_references OR NOT is_reference)
    ),
    totals AS (
        SELECT count(*) AS chunks, avg(size) AS size FROM scope
    ),
    hits AS (
        SELECT scope.id, scope.size, terms.word, cardinality(entry.positions) AS times
        FROM scope
        CROSS JOIN LATERAL unnest(scope.search_vector) AS entry
        JOIN terms ON terms.word = entry.lexeme
    ),
    weights AS (
        SELECT terms.word,
               ln(1 + (totals.chunks - count(hits.id) + 0.5) / (count(hits.id) + 0.5)) AS weight
        FROM terms
        CROSS JOIN totals
        LEFT JOIN hits ON hits.word = terms.word
        GROUP BY terms.word, totals.chunks
    )
    SELECT hits.id
    FROM hits
    JOIN weights ON weights.word = hits.word
    CROSS JOIN totals
    GROUP BY hits.id
    HAVING sum(weight) >= :min_coverage * (SELECT sum(weight) FROM weights)
    ORDER BY sum(
        weight * times * 2.2 / (times + 1.2 * (0.25 + 0.75 * hits.size / totals.size))
    ) DESC, hits.id
    LIMIT :limit
    """
)


def search_chunks_by_keyword(
    db: Session,
    user_id: int,
    query: str,
    embedding: list[float],
    document_id: int | None,
    limit: int,
    min_coverage: float,
    include_references: bool = False,
) -> list[tuple[DocumentChunk, str, float]]:
    """Search by the words of the query. Same rows as search_chunks, best match first."""
    ids = list(
        db.scalars(
            _KEYWORD_SEARCH,
            {
                "query": query,
                "user_id": user_id,
                "document_id": document_id,
                "include_references": include_references,
                "min_coverage": min_coverage,
                "limit": limit,
            },
        )
    )
    rows = (
        db.query(
            DocumentChunk, Document.filename, DocumentChunk.embedding.cosine_distance(embedding)
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(DocumentChunk.user_id == user_id, DocumentChunk.id.in_(ids))
        .all()
    )
    return sorted(
        [(chunk, filename, dist) for chunk, filename, dist in rows],
        key=lambda row: ids.index(row[0].id),
    )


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
