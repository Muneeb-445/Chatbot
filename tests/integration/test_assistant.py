"""The assistant status for the settings page, with a fake Groq client."""

import logging
from types import SimpleNamespace

import httpx2 as httpx  # what the openai library uses
import pytest
from fastapi.testclient import TestClient
from openai import APITimeoutError, AuthenticationError, RateLimitError

from app.ai.llm import openai_compatible
from app.core.config import get_settings
from app.services import assistant as assistant_service

REQUEST = httpx.Request("GET", "https://api.groq.com/openai/v1/models")


@pytest.fixture()
def status(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """Ask for the status. Groq answers what is set in status.groq."""
    user = client.post(
        "/api/auth/register", json={"email": "a@example.com", "password": "Password1"}
    ).json()
    headers = {"Authorization": f"Bearer {user['access_token']}"}

    def ask() -> str:
        response = client.get("/api/assistant/status", headers=headers)
        assert response.status_code == 200
        assert list(response.json()) == ["status"]  # no key and no error text
        return response.json()["status"]

    def list_models(timeout: float):
        ask.calls += 1
        assert timeout <= 5
        if isinstance(ask.groq, Exception):
            raise ask.groq
        return SimpleNamespace(data=[SimpleNamespace(id=name) for name in ask.groq])

    ask.calls = 0
    ask.choose = lambda model: client.patch(
        "/api/models/preferences", json={"model": model}, headers=headers
    )
    ask.groq = ["openai/gpt-oss-20b"]
    fake = SimpleNamespace(models=SimpleNamespace(list=list_models))
    monkeypatch.setattr(openai_compatible, "OpenAI", lambda **kwargs: fake)
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-20b")
    get_settings.cache_clear()
    assistant_service.forget_status()
    yield ask
    assistant_service.forget_status()


def _refusal(cls, code: int, message: str):
    return cls(
        message,
        response=httpx.Response(code, request=REQUEST),
        body={"error": {"message": message}},
    )


def test_needs_a_signed_in_user(client: TestClient):
    assert client.get("/api/assistant/status").status_code == 401


def test_mock_mode(status, monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")
    get_settings.cache_clear()

    assert status() == "mock"
    assert status.calls == 0


def test_connected_is_remembered_for_a_minute(status, monkeypatch):
    now = 1000.0
    monkeypatch.setattr(assistant_service.time, "monotonic", lambda: now)

    assert [status(), status()] == ["connected", "connected"]
    assert status.calls == 1
    now += 61
    assert status() == "connected"
    assert status.calls == 2


def test_a_wrong_key_is_not_connected_and_can_be_checked_again_soon(status, monkeypatch, caplog):
    now = 1000.0
    monkeypatch.setattr(assistant_service.time, "monotonic", lambda: now)
    status.groq = _refusal(AuthenticationError, 401, "Invalid API Key")

    with caplog.at_level(logging.WARNING, "chatbot.llm"):
        assert status() == "not_connected"
    assert caplog.records[-1].reason == "Invalid API Key"

    status.groq = [get_settings().GROQ_MODEL]
    now += 6
    assert status() == "connected"


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (APITimeoutError(REQUEST), "not_connected"),
        (["another-model"], "not_connected"),  # GROQ_MODEL is misspelled or was removed
        (_refusal(RateLimitError, 429, "busy"), "connected"),
    ],
)
def test_other_answers(status, answer, expected):
    status.groq = answer

    assert status() == expected


def test_without_a_key(status, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    get_settings.cache_clear()

    assert status() == "not_connected"
    assert status.calls == 0


def test_every_model_is_checked_by_itself(status):
    assert status() == "connected"

    status.choose("openai/gpt-oss-120b")

    assert status() == "not_connected"  # the fake Groq only has the default model
    assert status.calls == 2
