"""Database engine, session factory, and Base model."""

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _make_engine(database_url: str):
    """Create a SQLAlchemy engine configured for SQLite or PostgreSQL."""
    if database_url.startswith("sqlite"):
        # Ensure parent directory exists for file-based SQLite databases
        if database_url.startswith("sqlite:///") and not database_url.endswith(":memory:"):
            db_path = Path(database_url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)
        eng = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
        )

        # Enable SQLite foreign key constraints so cascading deletes work reliably
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return eng

    # PostgreSQL or other production databases
    return create_engine(database_url, pool_pre_ping=True)


settings = get_settings()
engine = _make_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all database tables if they do not exist."""
    from app import models  # noqa: F401 - ensures models are registered on Base

    Base.metadata.create_all(bind=engine)
