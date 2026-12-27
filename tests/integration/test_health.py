"""The health check with PostgreSQL and Redis up and down."""

import socket
import time

import pytest

from app.core.config import get_settings
from app.core.redis_client import get_redis
from app.db import session as db_session


@pytest.fixture()
def silent_port():
    """A server that accepts connections but never answers, like a frozen database."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        yield server.getsockname()[1]


def _break_redis(monkeypatch, port: int = 1) -> None:
    monkeypatch.setenv("REDIS_URL", f"redis://127.0.0.1:{port}/15")
    get_settings.cache_clear()
    get_redis.cache_clear()


def _break_database(monkeypatch, port: int = 1) -> None:
    url = f"postgresql+psycopg://user:hunter2@127.0.0.1:{port}/chatbot_test"
    monkeypatch.setattr(db_session, "engine", db_session._make_engine(url))


def test_everything_works(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "llm_mode": "mock", "database": "ok", "redis": "ok"}


def test_without_redis_the_app_still_works(client, monkeypatch):
    _break_redis(monkeypatch)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert (response.json()["status"], response.json()["redis"]) == ("degraded", "down")


def test_without_the_database_it_does_not(client, monkeypatch):
    _break_database(monkeypatch)

    response = client.get("/api/health")

    assert response.status_code == 503
    assert (response.json()["status"], response.json()["database"]) == ("down", "down")
    assert "hunter2" not in response.text and "127.0.0.1" not in response.text


def test_services_that_never_answer_do_not_block_the_check(client, monkeypatch, silent_port):
    _break_database(monkeypatch, silent_port)
    _break_redis(monkeypatch, silent_port)

    started = time.perf_counter()
    response = client.get("/api/health")

    assert response.status_code == 503
    assert time.perf_counter() - started < 5
