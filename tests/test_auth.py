"""Stage 1 tests: authentication, validation, rate limiting, and account deletion."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import create_app
from app.security import login_rate_limiter


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Provide an isolated TestClient with a fresh SQLite database per test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-12345")

    get_settings.cache_clear()
    login_rate_limiter._attempts.clear()

    # Re-bind database engine to temp db for this test
    import app.database as db_mod
    from sqlalchemy.orm import sessionmaker

    db_mod.engine = db_mod._make_engine(f"sqlite:///{db_file.as_posix()}")
    db_mod.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_mod.engine)
    init_db()

    app = create_app()
    with TestClient(app) as tc:
        yield tc

    get_settings.cache_clear()


def test_register_and_login_flow(client: TestClient):
    res = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "Password1"},
    )
    assert res.status_code == 201
    data = res.json()
    assert data["email"] == "alice@example.com"
    assert "access_token" in data

    # /me works with returned token
    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "alice@example.com"

    # Login works
    login_res = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Password1"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["email"] == "alice@example.com"


def test_register_validation_and_duplicate(client: TestClient):
    # Invalid email
    r1 = client.post("/api/auth/register", json={"email": "not-an-email", "password": "Password1"})
    assert r1.status_code == 422

    # Short password
    r2 = client.post("/api/auth/register", json={"email": "a@example.com", "password": "Pass1"})
    assert r2.status_code == 422

    # Missing number
    r3 = client.post("/api/auth/register", json={"email": "a@example.com", "password": "PasswordOnly"})
    assert r3.status_code == 422

    # Valid registration
    r4 = client.post("/api/auth/register", json={"email": "a@example.com", "password": "Password1"})
    assert r4.status_code == 201

    # Duplicate email
    r5 = client.post("/api/auth/register", json={"email": "a@example.com", "password": "Password1"})
    assert r5.status_code == 400
    assert "already exists" in r5.json()["detail"].lower()


def test_wrong_password_and_rate_limit(client: TestClient):
    client.post("/api/auth/register", json={"email": "bob@example.com", "password": "Password1"})

    for _ in range(5):
        res = client.post(
            "/api/auth/login",
            json={"email": "bob@example.com", "password": "WrongPassword1"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/auth/login",
        json={"email": "bob@example.com", "password": "Password1"},
    )
    assert blocked.status_code == 429


def test_protected_routes_require_token_and_logout_revokes(client: TestClient):
    assert client.get("/api/auth/me").status_code == 401

    reg = client.post("/api/auth/register", json={"email": "c@example.com", "password": "Password1"})
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_delete_account_requires_password(client: TestClient):
    reg = client.post("/api/auth/register", json={"email": "d@example.com", "password": "Password1"})
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    bad = client.request("DELETE", "/api/auth/account", json={"password": "Wrong123"}, headers=headers)
    assert bad.status_code == 400

    ok = client.request("DELETE", "/api/auth/account", json={"password": "Password1"}, headers=headers)
    assert ok.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401
