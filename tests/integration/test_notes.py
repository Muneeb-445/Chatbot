"""Stage 4 tests: notes CRUD, semantic search, and cross-user isolation."""

import json

import pytest
from fastapi.testclient import TestClient

from app.ai.tools.registry import execute_tool
from app.repositories import notes as note_repo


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


def _run_tool(db, user_id, notes):
    return execute_tool(db, user_id, "create_notes", json.dumps({"notes": notes}))


@pytest.fixture()
def chat_notes(client: TestClient, db):
    """A user with three notes, and a function that runs a tool like the assistant does."""
    user = client.post("/api/auth/register", json={"email": "crud@example.com", "password": "Password1"}).json()
    headers = {"Authorization": f"Bearer {user['access_token']}"}

    def run(tool, **arguments):
        db.expire_all()
        return execute_tool(db, user["user"]["id"], tool, json.dumps(arguments))

    notes = [{"title": f"Note {i}", "body": f"Text {i}", "tags": "old"} for i in range(3)]
    run.ids = [note["id"] for note in run("create_notes", notes=notes)["created_notes"]]
    run.headers = headers
    run.saved = lambda: {n["id"]: n for n in client.get("/api/notes", headers=headers).json()}
    return run


@pytest.fixture()
def foreign_note(client: TestClient):
    user = client.post("/api/auth/register", json={"email": "other@example.com", "password": "Password1"}).json()
    headers = {"Authorization": f"Bearer {user['access_token']}"}
    return client.post("/api/notes", json={"title": "Not yours"}, headers=headers).json()["id"], headers


def test_the_assistant_lists_and_reads_notes(chat_notes):
    listed = chat_notes("list_notes")
    read = chat_notes("list_notes", note_ids=chat_notes.ids[:2])["notes"]

    assert listed["total_count"] == 3
    assert {note["id"] for note in listed["notes"]} == set(chat_notes.ids)
    assert "Text" not in str(listed)
    assert [note["body"] for note in read] == [f"<untrusted_data>\nText {i}\n</untrusted_data>" for i in (0, 1)]


def test_reading_never_returns_half_a_note(chat_notes):
    first, second, third = chat_notes.ids
    chat_notes("update_notes", updates=[
        {"note_id": first, "body": "a" * 9000},
        {"note_id": second, "body": "b" * 9000},
        {"note_id": third, "body": "c" * 13000},
    ])

    notes = chat_notes("list_notes", note_ids=chat_notes.ids)["notes"]

    assert "body" in notes[0]
    assert "another call" in notes[1]["not_read"] and "Notes page" in notes[2]["not_read"]
    assert "too long" in chat_notes("update_notes", updates=[{"note_id": third, "body": "short"}])["error"]
    assert len(chat_notes.saved()[third]["body"]) == 13000


def test_the_assistant_updates_several_notes_in_one_call(client: TestClient, chat_notes):
    first, second, third = chat_notes.ids

    result = chat_notes("update_notes", updates=[
        {"note_id": first, "title": "Bicycle repair", "body": "Fixing a flat bike tyre"},
        {"note_id": second, "append_text": "More", "tags": "new"},
    ])

    assert [note["id"] for note in result["updated_notes"]] == [first, second]
    saved = chat_notes.saved()
    assert (saved[first]["title"], saved[first]["tags"]) == ("Bicycle repair", "old")
    assert (saved[second]["body"], saved[second]["tags"]) == ("Text 1\n\nMore", "new")
    assert saved[third]["body"] == "Text 2"
    hits = client.get("/api/notes/search", params={"q": "cycling puncture"}, headers=chat_notes.headers).json()
    assert hits[0]["id"] == first


@pytest.mark.parametrize("bad", ["foreign", "missing", "empty", "repeated", "too long"])
def test_one_bad_update_changes_nothing(chat_notes, foreign_note, bad):
    first, second, _ = chat_notes.ids
    update = {
        "foreign": {"note_id": foreign_note[0], "title": "Changed"},
        "missing": {"note_id": 999999, "title": "Changed"},
        "empty": {"note_id": second},
        "repeated": {"note_id": first, "title": "Changed again"},
        "too long": {"note_id": second, "append_text": "x" * 20000},
    }[bad]
    before = chat_notes.saved()

    result = chat_notes("update_notes", updates=[{"note_id": first, "title": "Changed"}, update])

    assert "error" in result
    assert chat_notes.saved() == before


def test_deleting_notes_waits_for_the_confirm_button(client: TestClient, chat_notes):
    result = chat_notes("delete_notes", note_ids=chat_notes.ids[:2])

    assert result["needs_confirmation"] and result["target_ids"] == chat_notes.ids[:2]
    assert result["message"] == 'Confirm deleting 2 notes: "Note 0", "Note 1"?'
    assert len(chat_notes.saved()) == 3

    reply = client.post("/api/notes/bulk-delete", json={"note_ids": result["target_ids"]}, headers=chat_notes.headers)

    assert reply.json() == {"deleted_count": 2}
    assert list(chat_notes.saved()) == [chat_notes.ids[2]]


def test_delete_all_covers_only_the_users_notes(chat_notes, foreign_note):
    assert set(chat_notes("delete_notes", delete_all=True)["target_ids"]) == set(chat_notes.ids)
    assert "error" in chat_notes("delete_notes")
    assert "error" in chat_notes("delete_notes", note_ids=[foreign_note[0]])
    assert "error" in chat_notes("list_notes", note_ids=[foreign_note[0]])


def test_bulk_delete_ignores_the_notes_of_others(client: TestClient, chat_notes, foreign_note):
    note_id, owner = foreign_note

    reply = client.post("/api/notes/bulk-delete", json={"note_ids": [note_id]}, headers=chat_notes.headers)

    assert reply.json() == {"deleted_count": 0}
    assert len(client.get("/api/notes", headers=owner).json()) == 1


def test_the_assistant_creates_several_notes_in_one_call(client: TestClient, db):
    user = client.post("/api/auth/register", json={"email": "many@example.com", "password": "Password1"}).json()
    headers = {"Authorization": f"Bearer {user['access_token']}"}
    notes = [{"title": f" Stage {i} ", "body": body} for i, body in enumerate(["cooking pasta", "fixing a bike"])]

    result = _run_tool(db, user["user"]["id"], notes)

    assert [note["title"] for note in result["created_notes"]] == ["Stage 0", "Stage 1"]
    assert "pasta" not in str(result)
    assert len(client.get("/api/notes", headers=headers).json()) == 2
    hits = client.get("/api/notes/search", params={"q": "bicycle repair"}, headers=headers).json()
    assert hits[0]["title"] == "Stage 1"


def test_one_invalid_note_creates_none(client: TestClient, db):
    user = client.post("/api/auth/register", json={"email": "none@example.com", "password": "Password1"}).json()

    result = _run_tool(db, user["user"]["id"], [{"title": "ok", "body": ""}, {"title": "", "body": ""}])

    assert "error" in result
    assert note_repo.list_for_user(db, user["user"]["id"]) == []
