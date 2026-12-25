"""ChromaDB access. The only module that talks to the vector database."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb

from app.core.config import get_settings
from app.integrations.embeddings import embed_texts


def _get_collection(name: str):
    """Return a persistent collection using cosine similarity."""
    chroma_path = Path(get_settings().CHROMA_PATH)
    chroma_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_path))
    return client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})


def _notes():
    return _get_collection("notes")


def _documents():
    return _get_collection("documents")


def _similarity(distance: float) -> float:
    return round(max(0.0, 1.0 - float(distance)), 4)


def _document_filter(user_id: int, document_id: int | None) -> dict[str, Any]:
    if document_id is None:
        return {"user_id": user_id}
    return {"$and": [{"user_id": user_id}, {"document_id": document_id}]}


def _chunk_dict(text: str, meta: Any) -> dict[str, Any]:
    return {
        "document_id": int(meta["document_id"]),
        "filename": meta["filename"],
        "page": int(meta["page"]),
        "text": text,
    }


# Notes


def upsert_note(user_id: int, note_id: int, text: str, embedding: list[float]) -> None:
    """Store or replace a note's vector."""
    _notes().upsert(
        ids=[f"note_{note_id}"],
        embeddings=[embedding],
        documents=[text],
        metadatas=[{"user_id": user_id, "note_id": note_id}],
    )


def delete_note(note_id: int) -> None:
    """Remove a note's vector."""
    collection = _notes()
    try:
        collection.delete(ids=[f"note_{note_id}"])
    except Exception:
        pass


def search_notes(user_id: int, query: str, limit: int = 10) -> list[dict[str, Any]]:
    """Search notes belonging strictly to user_id by semantic similarity."""
    collection = _notes()
    count = collection.count()
    if count == 0:
        return []
    results = collection.query(
        query_embeddings=[embed_texts([query])[0]],
        n_results=min(limit, count),
        where={"user_id": user_id},
    )
    distances = results.get("distances", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    return [
        {"note_id": int(meta["note_id"]), "score": _similarity(dist)}
        for dist, meta in zip(distances, metadatas)
    ]


# Document chunks


def upsert_document_chunks(
    ids: list[str],
    texts: list[str],
    embeddings: list[list[float]],
    metadatas: list[dict[str, Any]],
) -> None:
    """Store document chunks with their vectors."""
    _documents().upsert(ids=ids, embeddings=embeddings, documents=texts, metadatas=metadatas)


def search_document_chunks(
    user_id: int, query: str, document_id: int | None = None, limit: int = 5
) -> list[dict[str, Any]]:
    """Return the closest chunks belonging strictly to user_id, with scores."""
    collection = _documents()
    count = collection.count()
    if count == 0:
        return []
    results = collection.query(
        query_embeddings=[embed_texts([query])[0]],
        n_results=min(limit, count),
        where=_document_filter(user_id, document_id),
    )
    texts = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]
    return [
        {**_chunk_dict(text, meta), "score": _similarity(dist)}
        for text, meta, dist in zip(texts, metadatas, distances)
    ]


def list_document_chunks(user_id: int, document_id: int | None = None) -> list[dict[str, Any]]:
    """Return all stored chunks belonging strictly to user_id."""
    res = _documents().get(where=_document_filter(user_id, document_id))
    texts = res.get("documents") or []
    metadatas = res.get("metadatas") or []
    return [_chunk_dict(text, meta) for text, meta in zip(texts, metadatas)]


def delete_document(document_id: int) -> None:
    """Delete all vectors belonging to a document."""
    try:
        _documents().delete(where={"document_id": document_id})
    except Exception:
        pass


def delete_user(user_id: int) -> None:
    """Delete all note and document vectors owned by user_id."""
    for getter in (_notes, _documents):
        try:
            getter().delete(where={"user_id": user_id})
        except Exception:
            pass
