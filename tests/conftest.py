"""Shared fixtures."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.rate_limit import chat_rate_limiter, login_rate_limiter
from app.db import session as db_session
from app.db.migrate import init_db


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Point the app at a fresh database, vector store, and upload folder."""
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-12345")

    get_settings.cache_clear()
    login_rate_limiter._attempts.clear()
    chat_rate_limiter._hits.clear()

    db_session.bind_database(database_url)
    init_db()
    yield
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
