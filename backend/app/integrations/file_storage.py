"""Uploaded file storage on local disk."""

import uuid
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings


def save(user_id: int, filename: str, content: bytes) -> str:
    """Store a file and return its key, relative to UPLOAD_DIR."""
    key = f"{user_id}/{uuid.uuid4().hex}_{filename}"
    path = resolve(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return key


def resolve(key: str) -> Path:
    """Return the full path for a key.

    Two older formats are still found in the database: absolute paths, and
    paths relative to backend/ such as "data/uploads/1/file.pdf".
    """
    path = Path(key)
    if path.is_absolute():
        return path
    if path.parts[:2] == ("data", "uploads"):
        return BACKEND_DIR / path
    return Path(get_settings().UPLOAD_DIR) / path


def delete(key: str) -> None:
    """Remove a stored file if it exists."""
    try:
        resolve(key).unlink(missing_ok=True)
    except Exception:
        pass
