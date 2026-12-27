"""Database engine and session factory.

Import this module (not its attributes) where the engine or SessionLocal is used,
so tests and scripts can rebind them to another database.
"""

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


def _make_engine(database_url: str) -> Engine:
    # pool_pre_ping replaces connections lost when the database restarts
    # hide_parameters keeps notes, messages and PDF text out of the logs when a query fails
    return create_engine(database_url, pool_pre_ping=True, hide_parameters=True)


engine = _make_engine(get_settings().DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def bind_database(database_url: str) -> None:
    """Point the application at another database (used by tests and scripts)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _make_engine(database_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def is_available() -> bool:
    """Tell within about two seconds if PostgreSQL answers.

    Uses its own connection: waiting for a free one could take much longer.
    """
    probe = create_engine(
        engine.url,
        poolclass=NullPool,
        connect_args={"connect_timeout": 2, "options": "-c statement_timeout=2000"},
    )
    try:
        with probe.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
