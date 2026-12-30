"""Choosing the AI model that answers."""

import json
from types import SimpleNamespace

import pytest

from app.ai.llm import factory, openai_compatible
from app.ai.llm.base import BaseLLM, LLMChunk, Model, Provider, ToolCallDelta
from app.core.config import get_settings
from app.main import create_app
from app.services import chat as chat_service
from app.services import models as model_service

LARGE, SMALL = "openai/gpt-oss-120b", "openai/gpt-oss-20b"


@pytest.fixture()
def live(client, monkeypatch):
    """Real models are on, with a fake service. Returns what the service was asked."""
    asked: list[dict] = []

    def open_client(**settings):
        def create(**request):
            asked.append({**settings, **request})
            delta = SimpleNamespace(content="Hello", tool_calls=None)
            return [SimpleNamespace(choices=[SimpleNamespace(delta=delta, finish_reason="stop")], usage=None)]

        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    monkeypatch.setattr(openai_compatible, "OpenAI", open_client)
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GROQ_MODEL", SMALL)
    get_settings.cache_clear()
    return asked


@pytest.fixture()
def sign_up(client):
    def run(email: str) -> dict[str, str]:
        body = {"email": email, "password": "Password1"}
        token = client.post("/api/auth/register", json=body).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return run


@pytest.fixture()
def headers(sign_up):
    return sign_up("models@example.com")


def _choose(client, headers, model):
    return client.patch("/api/models/preferences", json={"model": model}, headers=headers)


def _ask(client, headers, **body):
    return client.post("/api/chat", json={"message": "Hi", **body}, headers=headers)


def test_needs_a_signed_in_user(client):
    assert client.get("/api/models").status_code == 401
    assert client.patch("/api/models/preferences", json={"model": SMALL}).status_code == 401


def test_the_list_starts_with_the_default_model_selected(client, live, headers):
    choice = client.get("/api/models", headers=headers).json()

    assert [model["id"] for model in choice["models"]] == [LARGE, SMALL]
    assert choice["models"][0] == {
        "id": LARGE,
        "name": "GPT-OSS 120B",
        "description": "Careful answers and long documents",
        "provider_id": "groq",
    }
    assert choice["selected"] == SMALL


def test_gemini_models_need_their_own_key(client, live, headers, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    get_settings.cache_clear()

    models = client.get("/api/models", headers=headers).json()["models"]
    assert [(model["id"], model["provider_id"]) for model in models] == [
        (LARGE, "groq"),
        (SMALL, "groq"),
        ("gemini-3.5-flash-lite", "gemini"),
        ("gemini-3.1-flash-lite", "gemini"),
    ]


def test_mock_mode_has_only_the_mock_model(client, headers):
    choice = client.get("/api/models", headers=headers).json()

    assert [model["id"] for model in choice["models"]] == ["mock"]
    assert choice["selected"] == "mock"


def test_the_chosen_model_answers_and_belongs_to_one_user(client, live, headers, sign_up):
    assert _choose(client, headers, LARGE).json()["selected"] == LARGE

    _ask(client, headers)
    _ask(client, sign_up("other@example.com"))

    assert [call["model"] for call in live] == [LARGE, SMALL]
    assert client.get("/api/models", headers=headers).json()["selected"] == LARGE


def test_one_question_can_use_another_model(client, live, headers):
    _ask(client, headers, model=LARGE)
    _ask(client, headers)

    assert [call["model"] for call in live] == [LARGE, SMALL]


def test_a_retry_can_use_another_model(client, live, headers, monkeypatch):
    # The first try fails, so the question stays without an answer
    working = openai_compatible.OpenAI
    monkeypatch.setattr(openai_compatible, "OpenAI", lambda **settings: None)
    _ask(client, headers)
    monkeypatch.setattr(openai_compatible, "OpenAI", working)
    chat_id = client.get("/api/conversations", headers=headers).json()[0]["id"]

    body = {"conversation_id": chat_id, "retry": True, "model": LARGE}
    client.post("/api/chat", json=body, headers=headers)

    assert [call["model"] for call in live] == [LARGE]


def test_the_saved_answer_knows_its_model(client, live, headers):
    _ask(client, headers, model=LARGE)

    chat_id = client.get("/api/conversations", headers=headers).json()[0]["id"]
    messages = client.get(f"/api/conversations/{chat_id}", headers=headers).json()["messages"]
    assert json.loads(messages[1]["metadata_json"])["model"] == LARGE


@pytest.mark.parametrize("model", ["unknown", "mock"])
def test_an_unknown_model_is_refused_and_nothing_is_saved(client, live, headers, model):
    assert _choose(client, headers, model).status_code == 400
    assert _ask(client, headers, model=model).status_code == 400

    assert live == []
    assert client.get("/api/conversations", headers=headers).json() == []
    assert client.get("/api/models", headers=headers).json()["selected"] == SMALL


def test_a_model_that_was_removed_is_replaced_by_the_default(client, live, headers, monkeypatch):
    _choose(client, headers, LARGE)
    monkeypatch.setattr(factory, "MODELS", [m for m in factory.MODELS if m.id != LARGE])

    assert client.get("/api/models", headers=headers).json()["selected"] == SMALL
    _ask(client, headers)
    assert live[0]["model"] == SMALL


def test_a_new_service_needs_only_list_entries(client, live, headers, monkeypatch):
    service = Provider(
        id="new", name="New", base_url="https://new.test/v1", key_setting="SECRET_KEY"
    )
    model = Model(id="new-1", provider_id="new", name="New 1", description="Made up")
    monkeypatch.setattr(factory, "PROVIDERS", [*factory.PROVIDERS, service])
    monkeypatch.setattr(factory, "MODELS", [*factory.MODELS, model])

    assert _choose(client, headers, "new-1").status_code == 200
    answer = _ask(client, headers)

    assert "Hello" in answer.text
    assert (live[0]["model"], live[0]["base_url"]) == ("new-1", "https://new.test/v1")


def test_models_without_a_key_are_left_out(client, live, headers, monkeypatch):
    service = Provider(id="new", name="New", base_url="", key_setting="GROQ_API_KEY")
    monkeypatch.setattr(factory, "PROVIDERS", [service])
    monkeypatch.setattr(factory, "MODELS", [Model("new-1", "new", "New 1", "")])
    assert len(client.get("/api/models", headers=headers).json()["models"]) == 1

    monkeypatch.setenv("GROQ_API_KEY", " ")
    get_settings.cache_clear()

    response = client.get("/api/models", headers=headers)
    assert response.status_code == 500
    assert "GROQ_API_KEY" in response.json()["detail"]


def test_startup_fails_with_an_unknown_default_model(live, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-20")
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="is not one of: openai/gpt-oss-120b"):
        with TestClient(create_app()):
            pass


# --- A model whose daily limit is reached -----------------------------------


@pytest.fixture()
def used_up(client, live, headers, monkeypatch):
    """Ask models that refuse because of their daily limit. Returns the events of the answer."""
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    get_settings.cache_clear()
    model_service.forget_used_up()

    class UsedUpLLM(BaseLLM):
        def __init__(self, model_id: str, tools: list[str], seconds: float | None) -> None:
            self.model = model_id
            self.tools = tools
            self.seconds = seconds

        def stream_chat(self, messages, tools=None):
            if self.tools:
                arguments = json.dumps({"title": "Milk", "query": "milk"})
                yield LLMChunk("tool_calls", tool_calls=[ToolCallDelta("a", self.tools.pop(0), arguments)])
            else:
                yield LLMChunk(
                    "error", error_message="Limit.", used_up=True, free_in_seconds=self.seconds
                )

    def run(model_id: str, *tools: str, seconds: float | None = 1140) -> list[tuple[str, dict]]:
        llm = UsedUpLLM(model_id, list(tools), seconds)
        monkeypatch.setattr(chat_service, "get_llm", lambda _: llm)
        frames = _ask(client, headers).text.strip().split("\n\n")
        lines = [frame.split("\n") for frame in frames]
        return [(event[7:], json.loads(data[6:])) for event, data in lines]

    yield run
    model_service.forget_used_up()


def test_a_used_up_model_offers_one_of_the_other_service(used_up):
    events = used_up(LARGE)

    assert events[-2:] == [
        (
            "model_used_up",
            {
                "model": {"id": LARGE, "name": "GPT-OSS 120B"},
                "free_in_seconds": 1140,
                "other": {"id": "gemini-3.5-flash-lite", "name": "Gemini 3.5 Flash-Lite"},
            },
        ),
        ("error", {"message": "Limit."}),
    ]


def test_used_up_models_are_not_offered(used_up):
    order = [LARGE, "gemini-3.5-flash-lite", SMALL, "gemini-3.1-flash-lite"]

    others = [dict(used_up(model, seconds=None))["model_used_up"]["other"] for model in order]

    assert [other and other["id"] for other in others] == [*order[1:], None]


def test_a_model_is_offered_again_after_its_time(used_up, monkeypatch):
    now = 1000.0
    monkeypatch.setattr(model_service.time, "monotonic", lambda: now)
    used_up("gemini-3.5-flash-lite", seconds=60)
    assert dict(used_up(LARGE))["model_used_up"]["other"]["id"] == "gemini-3.1-flash-lite"

    now += 61

    assert dict(used_up(LARGE))["model_used_up"]["other"]["id"] == "gemini-3.5-flash-lite"


def _last_message(client, headers) -> dict:
    chat_id = client.get("/api/conversations", headers=headers).json()[0]["id"]
    return client.get(f"/api/conversations/{chat_id}", headers=headers).json()["messages"][-1]


def test_after_reading_only_the_question_can_be_asked_again(used_up, client, headers):
    events = used_up(LARGE, "list_tasks", "search_notes")

    assert events[-1][0] == "error"
    assert _last_message(client, headers)["role"] == "user"


def test_after_a_change_the_answer_is_saved_so_nothing_happens_twice(used_up, client, headers):
    names = [name for name, _ in used_up(LARGE, "list_tasks", "create_task")]

    assert "model_used_up" in names
    assert names[-1] == "done"
    assert _last_message(client, headers)["role"] == "assistant"
