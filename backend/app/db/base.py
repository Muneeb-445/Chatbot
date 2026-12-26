"""Declarative base shared by all ORM models."""

from datetime import datetime, timezone

from sqlalchemy.orm import DeclarativeBase

# Output size of the all-MiniLM-L6-v2 embedding model. Changing it needs a migration.
EMBEDDING_DIMENSIONS = 384


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def utcnow() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)
