"""Stage 4 tests: notes CRUD, semantic search, and cross-user isolation."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import create_app
from app.security import login_rate_limiter


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_notes.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-12345")

    get_settings.cache_clear()
    login_rate_limiter._attempts.clear()

    import app.database as db_mod
    from sqlalchemy.orm import sessionmaker

    db_mod.engine = db_mod._make_engine(f"sqlite:///{db_file.as_posix()}")
    db_mod.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_mod.engine)
    init_db()

    app = create_app()
    with TestClient(app) as tc:
        yield tc

    get_settings.cache_clear()


def test_note_semantic_search_and_user_isolation(client: TestClient):
    u1 = client.post("/api/auth/register", json={"email": "n1@example.com", "password": "Password1"}).json()
    u2 = client.post("/api/auth/register", json={"email": "n2@example.com", "password": "Password1"}).json()
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}
    h2 = {"Authorization": f"Bearer {u2['access_token']}"}

    # User 1 creates notes
    r1 = client.post(
        "/api/notes",
        json={"title": "Q3 Review", "body": "We had a significant budget overspend on cloud hosting.", "tags": "finance"},
        headers=h1,
    )
    assert r1.status_code == 201
    note_id = r1.json()["id"]

    client.post(
        "/api/notes",
        json={"title": "Grocery List", "body": "Milk, eggs, bread, apples.", "tags": "personal"},
        headers=h1,
    )

    # Semantic search: "money problems" should rank "budget overspend" first
    search = client.get("/api/notes/search", params={"q": "money problems"}, headers=h1)
    assert search.status_code == 200
    hits = search.json()
    assert len(hits) >= 1
    assert hits[0]["title"] == "Q3 Review"
    assert "score" in hits[0]

    # User 2 cannot see User 1's notes or vector search results
    assert client.get("/api/notes", headers=h2).json() == []
    search2 = client.get("/api/notes/search", params={"q": "budget overspend"}, headers=h2)
    assert search2.status_code == 200
    assert search2.json() == []

    # Delete removes note and vector
    assert client.delete(f"/api/notes/{note_id}", headers=h1).status_code == 200
    after_del = client.get("/api/notes/search", params={"q": "budget overspend"}, headers=h1).json()
    assert all(h["id"] != note_id for h in after_del)
