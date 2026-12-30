"""What is logged about a whole chat answer and about a PDF."""

import json
import logging
import time
from typing import Any, Iterator

import pytest
from helpers import make_simple_pdf

from app.ai.llm.base import BaseLLM, LLMChunk, TokenUsage, ToolCallDelta
from app.services import chat as chat_service

QUESTION = "a very private question"


class ScriptedLLM(BaseLLM):
    """Creates a task, then answers."""

    provider = "groq"
    model = "test-model"
    final = LLMChunk(type="done", usage=TokenUsage(2000, 100))

    def stream_chat(self, messages, tools=None) -> Iterator[LLMChunk]:
        if messages[-1]["role"] == "user":
            call = ToolCallDelta("1", "create_task", json.dumps({"title": "private title"}))
            bad = ToolCallDelta("2", "create_task", json.dumps({"titel": "private title"}))
            yield LLMChunk(type="tool_calls", tool_calls=[call, bad], usage=TokenUsage(1000, 50))
            return
        yield LLMChunk(type="text", text="private answer")
        yield self.final


@pytest.fixture()
def headers(client):
    body = {"email": "log@example.com", "password": "Password1"}
    token = client.post("/api/auth/register", json=body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def chat(client, headers, monkeypatch, caplog):
    """Send a message to a model. Returns the logged fields per event."""

    def run(llm: BaseLLM) -> dict[str, list[dict[str, Any]]]:
        monkeypatch.setattr(chat_service, "get_llm", lambda model_id: llm)
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="chatbot"):
            client.post("/api/chat", json={"message": QUESTION}, headers=headers)
        assert "private" not in str([vars(record) for record in caplog.records])
        events: dict[str, list[dict[str, Any]]] = {}
        for record in caplog.records:
            events.setdefault(getattr(record, "event", ""), []).append(vars(record))
        return events

    return run


def test_a_chat_shows_every_step_with_time_and_tokens(chat):
    events = chat(ScriptedLLM())

    done = events["chat_completed"][0]
    assert (done["status"], done["model"]) == ("completed", "test-model")
    assert (done["input_tokens"], done["output_tokens"]) == (3000, 150)
    assert 0 < done["first_word_ms"] <= done["duration_ms"]
    assert [(s["step"], s["name"], s["result"]) for s in done["steps"]] == [
        (1, "groq", "2 tools"),
        (1, "create_task", "ok"),
        (1, "create_task", "failed"),
        (2, "groq", "answer"),
    ]
    assert sum(s["duration_ms"] for s in done["steps"]) <= done["duration_ms"]


def test_waiting_is_a_step_of_its_own_and_the_user_sees_it(chat, client, headers):
    class Limited(ScriptedLLM):
        def stream_chat(self, messages, tools=None):
            time.sleep(0.2)  # stands for the wait announced here
            yield LLMChunk(type="waiting", wait_seconds=0.2, wait_reason="limit")
            yield LLMChunk(type="text", text="private answer")
            yield self.final

    done = chat(Limited())["chat_completed"][0]
    reply = client.post("/api/chat", json={"message": QUESTION}, headers=headers).text

    wait, call = done["steps"]
    assert (wait["kind"], wait["name"], wait["duration_ms"]) == ("wait", "limit", 200)
    assert call["duration_ms"] < 150
    assert "Waiting 0 s for the AI service's usage limit" in reply


def test_tools_are_logged_with_their_time_and_a_safe_reason(chat):
    events = chat(ScriptedLLM())

    assert events["agent_tool_completed"][0]["duration_ms"] > 0
    assert events["agent_tool_failed"][0]["reason"] == "Invalid arguments for create_task"


def test_a_failed_chat_says_so(chat):
    llm = ScriptedLLM()
    llm.final = LLMChunk(type="error", error_message="busy")

    done = chat(llm)["chat_completed"][0]

    assert (done["status"], done["steps"][-1]["result"]) == ("failed", "failed")


def test_a_crash_is_logged_as_failed(chat, caplog):
    class Broken(ScriptedLLM):
        def stream_chat(self, messages, tools=None):
            raise RuntimeError("broken")
            yield

    with pytest.raises(RuntimeError):
        chat(Broken())

    done = next(r for r in caplog.records if getattr(r, "event", "") == "chat_completed")
    assert done.status == "failed"


def test_a_pdf_shows_the_time_of_every_stage(client, headers, caplog):
    with caplog.at_level(logging.INFO, logger="chatbot"):
        client.post(
            "/api/documents",
            files={"file": ("private.pdf", make_simple_pdf("private text here"), "application/pdf")},
            headers=headers,
        )

    record = next(r for r in caplog.records if getattr(r, "event", "") == "document_processed")
    assert [s["stage"] for s in record.stages] == ["Read text and tables", "Clean, chunk, embed", "Save"]
    assert sum(s["duration_ms"] for s in record.stages) <= record.duration_ms + 1
    assert "private" not in str([vars(r) for r in caplog.records if r.name.startswith("chatbot.")])
