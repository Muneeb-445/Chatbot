"""Stage 4 tests: notes CRUD, semantic search, and cross-user isolation."""

from fastapi.testclient import TestClient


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
