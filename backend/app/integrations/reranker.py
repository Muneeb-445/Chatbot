"""Local model that scores how well a text answers a question.

It reads the question and the text together, so it judges better than embeddings, but it is
too slow to run on every chunk.
"""

from __future__ import annotations

import logging
import time
from functools import lru_cache

import torch
from sentence_transformers import CrossEncoder

from app.core.config import get_settings
from app.core.logging_config import log_event

logger = logging.getLogger("chatbot.reranker")

RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L6-v2"
MAX_TOKENS = 512  # question and text together; the model's limit


@lru_cache(maxsize=1)
def _get_model() -> CrossEncoder | None:
    """Load the model once. None when it cannot be loaded, until the app restarts."""
    try:
        model = CrossEncoder(RERANKER_MODEL_NAME, max_length=MAX_TOKENS)
    except Exception:
        logger.exception(
            "Reranker could not be loaded; search continues without it",
            extra={"event": "reranker_load_failed", "model": RERANKER_MODEL_NAME},
        )
        return None
    log_event(
        logger, "info", "reranker_loaded", "Reranker loaded", model=RERANKER_MODEL_NAME
    )
    return model


def score_texts(question: str, texts: list[str]) -> list[float] | None:
    """Score each text for the question, higher is better. None when scoring is not possible."""
    model = _get_model()
    if model is None:
        return None
    started = time.perf_counter()
    # Set on every call: the limit only applies to the current thread
    torch.set_num_threads(get_settings().MAX_CPU_THREADS)
    try:
        scores = model.predict(
            [(question, text) for text in texts], batch_size=16, show_progress_bar=False
        )
    except Exception:
        logger.exception("Reranking failed", extra={"event": "reranking_failed"})
        return None
    log_event(
        logger,
        "info",
        "reranking_completed",
        "Search results reranked",
        text_count=len(texts),
        duration_ms=round((time.perf_counter() - started) * 1000, 2),
    )
    return [float(score) for score in scores]
