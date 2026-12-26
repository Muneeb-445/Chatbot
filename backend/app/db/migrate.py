"""Apply Alembic migrations at startup."""

from alembic import command
from alembic.config import Config

from app.core.config import PROJECT_ROOT


def init_db() -> None:
    """Upgrade the configured database to the latest migration."""
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    command.upgrade(config, "head")
