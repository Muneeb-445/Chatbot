"""Read side of RAG: find and summarize stored document chunks."""

from __future__ import annotations

from typing import Any

from app.integrations import vector_store

MIN_RELEVANCE_SCORE = 0.15


def search_document_chunks(
    user_id: int, query: str, document_id: int | None = None, limit: int = 5
) -> list[dict[str, Any]]:
    """Retrieve the top matching chunks strictly for user_id, dropping weak matches."""
    chunks = vector_store.search_document_chunks(user_id, query, document_id, limit)
    return [c for c in chunks if c["score"] >= MIN_RELEVANCE_SCORE]


def get_document_chunks(user_id: int, document_id: int | None = None) -> list[dict[str, Any]]:
    """Fetch stored chunks in reading order, scoped strictly to user_id."""
    chunks = vector_store.list_document_chunks(user_id, document_id)
    return sorted(chunks, key=lambda c: (c["document_id"], c["page"]))


def build_extractive_summary(chunks: list[dict[str, Any]]) -> str:
    """Combine the opening text of each group of three chunks, with page citations."""
    lines: list[str] = []
    for i in range(0, len(chunks), 3):
        group = chunks[i : i + 3]
        first, last = group[0], group[-1]
        page_span = (
            f"p. {first['page']}"
            if first["page"] == last["page"]
            else f"pp. {first['page']}-{last['page']}"
        )
        excerpt = " ".join(c["text"][:220].strip() for c in group)
        lines.append(f"- [{first['filename']}, {page_span}] {excerpt}...")
    return "Here is a summary of your document:\n" + "\n".join(lines)
