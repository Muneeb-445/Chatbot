"""Database engine and session factory.

Import this module (not its attributes) where the engine or SessionLocal is used,
so tests and scripts can rebind them to another database.
"""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings


def _make_engine(database_url: str) -> Engine:
    # pool_pre_ping replaces connections lost when the database restarts
    return create_engine(database_url, pool_pre_ping=True)


engine = _make_engine(get_settings().DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def bind_database(database_url: str) -> None:
    """Point the application at another database (used by tests and scripts)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _make_engine(database_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
