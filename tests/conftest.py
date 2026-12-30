"""Shared fixtures. Tests use the chatbot_test database and Redis database 15 in Docker."""

import os
from pathlib import Path

os.environ["LOG_FILE"] = ""  # before the app is imported: tests never write the real log file

import pytest
from fastapi.testclient import TestClient
from redis import ConnectionError as RedisConnectionError
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.core.redis_client import get_redis
from app.db import session as db_session
from app.db.migrate import init_db
from app.db.testing import (
    erase_database,
    erase_redis,
    get_test_database_url,
    get_test_redis_url,
)


@pytest.fixture(scope="session")
def test_database_url() -> str:
    database_url = get_test_database_url()
    try:
        erase_database(database_url)
    except OperationalError as exc:
        pytest.exit(f"Test database unavailable. Run: docker compose up -d\n{exc}", returncode=1)
    return database_url


@pytest.fixture()
def isolated_redis(monkeypatch: pytest.MonkeyPatch):
    """Point the app at an empty Redis database."""
    redis_url = get_test_redis_url()
    try:
        erase_redis(redis_url)
    except RedisConnectionError as exc:
        pytest.exit(f"Test Redis unavailable. Run: docker compose up -d\n{exc}", returncode=1)
    monkeypatch.setenv("REDIS_URL", redis_url)
    get_settings.cache_clear()
    get_redis.cache_clear()
    yield
    get_settings.cache_clear()
    get_redis.cache_clear()


@pytest.fixture()
def isolated_db(
    isolated_redis, test_database_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Point the app at an empty, freshly migrated database and a new upload folder."""
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("GROQ_API_KEY", "")  # tests never call a real AI service
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("RERANK_ENABLED", "false")  # tests that need it use a fake model
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-12345")

    get_settings.cache_clear()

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
