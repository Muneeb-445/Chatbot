"""Shared fixtures. Tests run on the chatbot_test database in the Docker container."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.core.rate_limit import chat_rate_limiter, login_rate_limiter
from app.db import session as db_session
from app.db.migrate import init_db
from app.db.testing import erase_database, get_test_database_url


@pytest.fixture(scope="session")
def test_database_url() -> str:
    database_url = get_test_database_url()
    try:
        erase_database(database_url)
    except OperationalError as exc:
        pytest.exit(f"Test database unavailable. Run: docker compose up -d\n{exc}", returncode=1)
    return database_url


@pytest.fixture()
def isolated_db(test_database_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Point the app at an empty, freshly migrated database and a new upload folder."""
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-12345")

    get_settings.cache_clear()
    login_rate_limiter._attempts.clear()
    chat_rate_limiter._hits.clear()

    db_session.bind_database(test_database_url)
    erase_database(test_database_url)
    init_db()
    yield
    db_session.engine.dispose()
    get_settings.cache_clear()


@pytest.fixture()
def db(isolated_db):
    """A session on the isolated database, for service-level tests."""
    session = db_session.SessionLocal()
    yield session
    session.close()


@pytest.fixture()
def client(isolated_db):
    """An API client backed by the isolated database."""
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client
