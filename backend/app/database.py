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
    """Apply Alembic migrations to the configured database."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    from app.config import PROJECT_ROOT

    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    database_url = get_settings().DATABASE_URL.replace("%", "%%")
    config.set_main_option("sqlalchemy.url", database_url)

    inspector = inspect(engine)
    has_alembic_table = inspector.has_table("alembic_version")
    has_existing_tables = inspector.has_table("users")

    # Databases created by an earlier version used Base.metadata.create_all().
    # Stamp those databases with the baseline migration because their schema
    # predates Alembic and already represents the initial model state.
    if not has_alembic_table and has_existing_tables:
        command.stamp(config, "head")
    else:
        command.upgrade(config, "head")
