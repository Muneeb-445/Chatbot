"""Startup migrations."""

import shutil

import pytest
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from app.core.config import PROJECT_ROOT
from app.db import migrate
from app.db import session as db_session

NEXT_MIGRATION = '''
import sqlalchemy as sa
from alembic import op

revision = "test_next"
down_revision = "{latest}"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tasks", sa.Column("priority", sa.Integer(), nullable=True))


def downgrade():
    op.drop_column("tasks", "priority")
'''


@pytest.fixture()
def next_migration(isolated_db, tmp_path, monkeypatch):
    """Use a copy of the migrations folder that has one more migration."""
    shutil.copy(PROJECT_ROOT / "alembic.ini", tmp_path)
    shutil.copytree(PROJECT_ROOT / "alembic", tmp_path / "alembic")
    latest = ScriptDirectory(str(PROJECT_ROOT / "alembic")).get_current_head()
    (tmp_path / "alembic" / "versions" / "test_next.py").write_text(
        NEXT_MIGRATION.format(latest=latest)
    )
    monkeypatch.setattr(migrate, "PROJECT_ROOT", tmp_path)


def _state() -> tuple[str, bool]:
    """Return the recorded revision and whether the new column exists."""
    with db_session.engine.connect() as connection:
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    columns = {c["name"] for c in inspect(db_session.engine).get_columns("tasks")}
    return revision, "priority" in columns


def test_existing_database_gets_later_migrations(next_migration):
    migrate.init_db()

    assert _state() == ("test_next", True)
