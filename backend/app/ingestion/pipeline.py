"""Document ingestion: loaded text -> clean text -> chunks -> embeddings.

Storing the result is up to the caller, so this layer needs no database access.
"""

from dataclasses import dataclass

from app.ingestion.chunker import chunk_text
from app.ingestion.cleaner import clean_pages
from app.ingestion.loaders.base import LoadedDocument
from app.ingestion.references import find_references
from app.integrations.embeddings import embed_texts


@dataclass
class EmbeddedChunk:
    page: int
    index: int  # position within the page
    text: str
    embedding: list[float]
    is_reference: bool = False


def build_chunks(loaded: LoadedDocument) -> list[EmbeddedChunk]:
    """Clean, chunk and embed a document. Empty when it has no readable text."""
    pieces = [
        (page_number, chunk_index, text)
        for page_number, page_text in enumerate(clean_pages(loaded.pages), start=1)
        for chunk_index, text in enumerate(chunk_text(page_text))
    ]
    texts = [text for _, _, text in pieces]
    return [
        EmbeddedChunk(page, index, text, embedding, is_reference)
        for (page, index, text), embedding, is_reference in zip(
            pieces, embed_texts(texts), find_references(texts)
        )
    ]
