"""Startup migrations for new databases and for those created before Alembic."""

import shutil

import pytest
from sqlalchemy import inspect, text

from app.core.config import PROJECT_ROOT
from app.db import migrate
from app.db import session as db_session

SECOND_MIGRATION = '''
import sqlalchemy as sa
from alembic import op

revision = "test_002"
down_revision = "20261214_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tasks", sa.Column("priority", sa.Integer(), nullable=True))


def downgrade():
    op.drop_column("tasks", "priority")
'''


@pytest.fixture()
def second_migration(isolated_db, tmp_path, monkeypatch):
    """Use a copy of the migrations folder that has one more migration."""
    shutil.copy(PROJECT_ROOT / "alembic.ini", tmp_path)
    shutil.copytree(PROJECT_ROOT / "alembic", tmp_path / "alembic")
    (tmp_path / "alembic" / "versions" / "test_002.py").write_text(SECOND_MIGRATION)
    monkeypatch.setattr(migrate, "PROJECT_ROOT", tmp_path)


def _state() -> tuple[str, bool]:
    """Return the recorded revision and whether the new column exists."""
    with db_session.engine.connect() as connection:
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    columns = {c["name"] for c in inspect(db_session.engine).get_columns("tasks")}
    return revision, "priority" in columns


def test_pre_alembic_database_gets_later_migrations(second_migration):
    with db_session.engine.begin() as connection:
        connection.execute(text("INSERT INTO users (email, hashed_password, created_at) "
                                "VALUES ('old@example.com', 'x', '2026-01-01')"))
        connection.execute(text("DROP TABLE alembic_version"))

    migrate.init_db()

    assert _state() == ("test_002", True)
    with db_session.engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM users")).scalar() == 1


def test_already_migrated_database_gets_later_migrations(second_migration):
    migrate.init_db()

    assert _state() == ("test_002", True)
