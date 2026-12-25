"""Pick a loader by file extension. Register new file types here."""

from collections.abc import Callable
from pathlib import Path

from app.ingestion.loaders.base import LoadedDocument
from app.ingestion.loaders.pdf import load_pdf

_LOADERS: dict[str, Callable[[Path], LoadedDocument]] = {
    ".pdf": load_pdf,
}


def load_document(path: Path) -> LoadedDocument:
    """Load a stored file with the loader registered for its extension."""
    loader = _LOADERS.get(path.suffix.lower())
    if loader is None:
        raise ValueError(f"Unsupported file type: {path.suffix}")
    return loader(path)
