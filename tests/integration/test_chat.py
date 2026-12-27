"""Stage 2 tests: streaming chat endpoint and authentication guard."""

from fastapi.testclient import TestClient

from app.ai.prompts import build_system_prompt


def test_chat_requires_auth(client: TestClient):
    res = client.post("/api/chat", json={"message": "Hello"})
    assert res.status_code == 401


def test_system_prompt_requires_a_search_for_document_questions():
    prompt = build_system_prompt()

    assert "ALWAYS call it before answering" in prompt
    assert "Never present general knowledge as if it came from a document" in prompt


def test_system_prompt_requests_markdown_structure():
    prompt = build_system_prompt()

    assert "Format every substantial answer clearly using Markdown" in prompt
    assert "descriptive headings" in prompt
    assert "<br>" in prompt
    assert "Use ## for main sections" in prompt
    assert "Never use the '•' character" in prompt
    assert "Table rules:" in prompt
    assert "### Stage N: Title" in prompt
    assert "end with one concise suggested next step" in prompt


def test_chat_streams_sse_in_mock_mode(client: TestClient):
    reg = client.post("/api/auth/register", json={"email": "chat@example.com", "password": "Password1"})
    token = reg.json()["access_token"]

    with client.stream(
        "POST",
        "/api/chat",
        json={"message": "Hello assistant"},
        headers={"Authorization": f"Bearer {token}"},
    ) as res:
        assert res.status_code == 200
        assert "text/event-stream" in res.headers["content-type"]
        body = "".join(res.iter_text())

    assert "event: status" in body
    assert "event: token" in body
    assert "event: done" in body
    assert "Hello" in body
    assert "assistant" in body


def test_conversation_persistence_and_user_isolation(client: TestClient):
    u1 = client.post("/api/auth/register", json={"email": "u1@example.com", "password": "Password1"}).json()
    u2 = client.post("/api/auth/register", json={"email": "u2@example.com", "password": "Password1"}).json()
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}
    h2 = {"Authorization": f"Bearer {u2['access_token']}"}

    # User 1 sends a chat message
    with client.stream("POST", "/api/chat", json={"message": "Plan my week ahead"}, headers=h1) as res:
        assert res.status_code == 200
        _ = "".join(res.iter_text())

    convs1 = client.get("/api/conversations", headers=h1).json()
    assert len(convs1) == 1
    conv_id = convs1[0]["id"]
    assert "Plan my week ahead" in convs1[0]["title"]

    # User 1 can open and rename it
    detail = client.get(f"/api/conversations/{conv_id}", headers=h1)
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 2

    renamed = client.patch(f"/api/conversations/{conv_id}", json={"title": "Weekly Plan"}, headers=h1)
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Weekly Plan"

    # User 2 cannot see or open User 1's conversation
    assert client.get("/api/conversations", headers=h2).json() == []
    assert client.get(f"/api/conversations/{conv_id}", headers=h2).status_code == 404


def test_long_term_memory_and_secret_rejection(client: TestClient):
    u1 = client.post("/api/auth/register", json={"email": "mem@example.com", "password": "Password1"}).json()
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}

    # Sensitive secret is rejected
    bad = client.post("/api/memories", json={"content": "My password is SecretPassword123"}, headers=h1)
    assert bad.status_code == 400

    # Save memory via chat tool
    with client.stream(
        "POST",
        "/api/chat",
        json={"message": "Remember that I drink black coffee"},
        headers=h1,
    ) as res:
        assert res.status_code == 200
        _ = "".join(res.iter_text())

    mems = client.get("/api/memories", headers=h1).json()
    assert len(mems) == 1
    assert "black coffee" in mems[0]["content"]

    # Recall memory in a brand new conversation
    with client.stream(
        "POST",
        "/api/chat",
        json={"message": "What do you remember about me?"},
        headers=h1,
    ) as res:
        body = "".join(res.iter_text())
    assert "black" in body
    assert "coffee" in body
