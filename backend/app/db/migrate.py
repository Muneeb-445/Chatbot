"""Apply Alembic migrations at startup."""

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.core.config import PROJECT_ROOT, get_settings
from app.db import session as db_session


def init_db() -> None:
    """Apply Alembic migrations to the configured database."""
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    database_url = get_settings().DATABASE_URL.replace("%", "%%")
    config.set_main_option("sqlalchemy.url", database_url)

    inspector = inspect(db_session.engine)
    has_alembic_table = inspector.has_table("alembic_version")
    has_existing_tables = inspector.has_table("users")

    # Databases created by an earlier version used Base.metadata.create_all().
    # Stamp those databases with the baseline migration because their schema
    # predates Alembic and already represents the initial model state.
    if not has_alembic_table and has_existing_tables:
        command.stamp(config, "head")
    else:
        command.upgrade(config, "head")
