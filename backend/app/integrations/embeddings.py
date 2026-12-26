"""Local sentence-transformers embedding model."""

from __future__ import annotations

import logging
from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.core.logging_config import log_event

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


def cosine_similarity_score(distance: float) -> float:
    """Convert a cosine distance into a 0-1 relevance score."""
    return round(max(0.0, 1.0 - float(distance)), 4)
