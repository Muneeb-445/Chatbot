"""PDF validation and text extraction."""

import io
from pathlib import Path

from pypdf import PdfReader

from app.ingestion.loaders.base import LoadedDocument


def has_pdf_signature(content: bytes) -> bool:
    return content.startswith(b"%PDF-")


def is_readable_pdf(content: bytes) -> bool:
    try:
        PdfReader(io.BytesIO(content))
    except Exception:
        return False
    return True


def load_pdf(path: Path) -> LoadedDocument:
    """Open a PDF; page text is extracted lazily while iterating."""
    reader = PdfReader(path)
    return LoadedDocument(
        page_count=len(reader.pages),
        # PostgreSQL text cannot contain NUL characters, which some PDFs produce
        pages=((page.extract_text() or "").replace("\x00", "") for page in reader.pages),
    )
