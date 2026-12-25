"""Document ingestion: chunk -> embed -> store in the vector database."""

from typing import Any

from app.ingestion.chunker import chunk_words
from app.ingestion.loaders.base import LoadedDocument
from app.integrations import vector_store
from app.integrations.embeddings import embed_texts


def index_document(
    loaded: LoadedDocument, *, user_id: int, document_id: int, filename: str
) -> int:
    """Index a loaded document and return the number of chunks stored.

    Returns 0, without storing anything, when the document has no readable text.
    """
    texts: list[str] = []
    metadatas: list[dict[str, Any]] = []
    ids: list[str] = []

    for page_number, page_text in enumerate(loaded.pages, start=1):
        for chunk_index, chunk in enumerate(chunk_words(page_text)):
            texts.append(chunk)
            metadatas.append(
                {
                    "user_id": user_id,
                    "document_id": document_id,
                    "filename": filename,
                    "page": page_number,
                }
            )
            ids.append(f"doc_{document_id}_p{page_number}_c{chunk_index}")

    if texts:
        vector_store.upsert_document_chunks(ids, texts, embed_texts(texts), metadatas)
    return len(texts)
