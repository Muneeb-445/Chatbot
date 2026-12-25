"""Local sentence-transformers embeddings and persistent ChromaDB collections."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

import chromadb
from sentence_transformers import SentenceTransformer

from app.config import get_settings
from app.logging_config import log_event

logger = logging.getLogger("chatbot.embeddings")

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    """Load the local sentence-transformers model once and cache it."""
    log_event(
        logger,
        "info",
        "embedding_model_loading",
        "Loading embedding model",
        model=EMBEDDING_MODEL_NAME,
    )
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    log_event(
        logger,
        "info",
        "embedding_model_loaded",
        "Embedding model loaded",
        model=EMBEDDING_MODEL_NAME,
    )
    return model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Compute normalized dense embeddings for a list of strings."""
    if not texts:
        return []
    model = _get_model()
    vectors = model.encode(texts, normalize_embeddings=True)
    return [v.tolist() for v in vectors]


def get_chroma_client() -> chromadb.ClientAPI:
    """Return a persistent ChromaDB client for the configured CHROMA_PATH."""
    chroma_path = Path(get_settings().CHROMA_PATH)
    chroma_path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(chroma_path))


def get_notes_collection():
    """Return the Chroma collection for user notes using cosine similarity."""
    client = get_chroma_client()
    return client.get_or_create_collection(
        name="notes",
        metadata={"hnsw:space": "cosine"},
    )


def get_documents_collection():
    """Return the Chroma collection for PDF document chunks using cosine similarity."""
    client = get_chroma_client()
    return client.get_or_create_collection(
        name="documents",
        metadata={"hnsw:space": "cosine"},
    )


def upsert_note_vector(user_id: int, note_id: int, title: str, body: str, tags: str) -> None:
    """Embed and upsert a note into ChromaDB with user_id and note_id metadata."""
    text = f"{title}\n{tags}\n{body}".strip()
    embedding = embed_texts([text])[0]
    collection = get_notes_collection()
    collection.upsert(
        ids=[f"note_{note_id}"],
        embeddings=[embedding],
        documents=[text],
        metadatas=[{"user_id": user_id, "note_id": note_id}],
    )


def delete_note_vector(note_id: int) -> None:
    """Remove a note's vector from ChromaDB."""
    collection = get_notes_collection()
    try:
        collection.delete(ids=[f"note_{note_id}"])
    except Exception:
        pass


def search_note_vectors(user_id: int, query: str, limit: int = 10) -> list[dict[str, Any]]:
    """Search notes belonging strictly to user_id by semantic similarity."""
    collection = get_notes_collection()
    count = collection.count()
    if count == 0:
        return []
    q_emb = embed_texts([query])[0]
    results = collection.query(
        query_embeddings=[q_emb],
        n_results=min(limit, count),
        where={"user_id": user_id},
    )
    ids = results.get("ids", [[]])[0]
    distances = results.get("distances", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    hits = []
    for _id, dist, meta in zip(ids, distances, metadatas):
        score = round(max(0.0, 1.0 - float(dist)), 4)
        hits.append({"note_id": int(meta["note_id"]), "score": score})
    return hits


def delete_user_vectors(user_id: int) -> None:
    """Delete all note and document vectors owned by user_id."""
    for getter in (get_notes_collection, get_documents_collection):
        try:
            getter().delete(where={"user_id": user_id})
        except Exception:
            pass
