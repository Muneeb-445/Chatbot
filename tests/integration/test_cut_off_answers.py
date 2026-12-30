"""An answer that breaks off is continued once, and nothing is done twice."""

import json

import pytest

from app.ai.llm.base import BaseLLM, LLMChunk, ToolCallDelta
from app.services import chat as chat_service

NOTE = "This answer was cut off."


def _text(text):
    return LLMChunk(type="text", text=text)


def _tool(name="create_task", **arguments):
    return LLMChunk(type="tool_calls", tool_calls=[ToolCallDelta("1", name, json.dumps(arguments))])


CREATE = [_tool(title="Learn")]
CUT, DONE = LLMChunk(type="cut_off"), LLMChunk(type="done")
CUT_IN_TOOL = LLMChunk(type="cut_off", tool_call_started=True)
ERROR = LLMChunk(type="error", error_message="Busy")


class ScriptedLLM(BaseLLM):
    provider = model = "test"

    def __init__(self, *steps):
        self.steps = iter(steps)
        self.requests = []

    def stream_chat(self, messages, tools=None):
        self.requests.append((list(messages), tools))
        yield from next(self.steps)


@pytest.fixture()
def ask(client, monkeypatch):
    """Ask a question. Returns the text on the page, the saved messages, the tasks and the requests."""
    body = {"email": "cut@example.com", "password": "Password1"}
    token = client.post("/api/auth/register", json=body).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    def run(*steps):
        llm = ScriptedLLM(*steps)
        monkeypatch.setattr(chat_service, "get_llm", lambda model_id: llm)
        response = client.post("/api/chat", json={"message": "Explain"}, headers=headers)
        shown, names, chat_id = "", [], None
        for event in response.text.strip().split("\n\n"):
            name, data = event.split("\n")
            name, data = name.removeprefix("event: "), json.loads(data.removeprefix("data: "))
            names.append(name)
            if name == "conversation":
                chat_id = data["id"]
            elif name == "token":
                shown += data["text"]
            elif name == "text_replaced":
                shown = data["text"]
        messages = client.get(f"/api/conversations/{chat_id}", headers=headers).json()["messages"]
        tasks = client.get("/api/tasks", headers=headers).json()
        return shown, names, [m["content"] for m in messages[1:]], tasks, llm.requests

    return run


def test_the_unfinished_line_is_written_again(ask):
    shown, names, saved, _, requests = ask(
        [_text("Intro\n\n- Install\n- Defin"), CUT], [_text("- Defining"), _text(" routes"), DONE]
    )

    assert saved == [shown] == ["Intro\n\n- Install\n- Defining routes"]
    assert names[-1] == "done"
    partial, request = requests[1][0][-2:]
    assert partial == {"role": "assistant", "content": "Intro\n\n- Install\n- Defin"}
    assert "\n- Defin\n" in request["content"]


def test_tasks_are_not_created_twice(ask):
    _, _, saved, tasks, requests = ask(CREATE, [_text("Stage"), CUT], [_text("Stage 1"), DONE])

    assert (saved, len(tasks)) == (["Stage 1"], 1)
    assert requests[1][1] and not requests[2][1]  # no tools while the text is completed


def test_text_before_the_tools_stays(ask):
    _, _, saved, _, _ = ask(
        [_text("I will.\n\n"), *CREATE], [_text("One\nTw"), CUT], [_text("Two"), DONE]
    )

    assert saved == ["I will.\n\nOne\nTwo"]


def test_tools_stay_available_when_nothing_was_done_yet(ask):
    _, _, saved, tasks, requests = ask([_text("I will"), CUT], CREATE, [_text(". Done"), DONE])

    assert (saved, len(tasks)) == (["I will. Done"], 1)
    assert requests[1][1]


def test_a_cut_off_tool_call_is_asked_for_again(ask):
    _, _, saved, tasks, requests = ask([CUT_IN_TOOL], CREATE, [_text("Done"), DONE])

    assert (saved, len(tasks)) == (["Done"], 1)
    assert requests[1] == requests[0]


@pytest.mark.parametrize("second", [[_text("One\nTwo and"), CUT], [_text("One\nTwo and"), ERROR]])
def test_after_a_second_time_the_answer_says_that_it_is_cut_off(ask, second):
    shown, names, saved, _, requests = ask([_text("On"), CUT], second)

    assert saved == [shown]
    assert shown.startswith("One\nTwo and\n\n*" + NOTE)
    assert (names[-1], len(requests)) == ("done", 2)


@pytest.mark.parametrize("second", [[CUT], [ERROR], [DONE]])
def test_the_first_part_stays_when_nothing_follows(ask, second):
    _, _, saved, _, _ = ask([_text("Half an"), CUT], second)

    assert saved[0].startswith("Half an\n\n*" + NOTE)


def test_the_note_is_not_part_of_a_code_block(ask):
    _, _, saved, _, _ = ask([_text("```python\nx = 1"), CUT], [CUT])

    assert saved[0].startswith("```python\nx = 1\n```\n\n*" + NOTE)


def test_an_empty_answer_can_be_tried_again(ask):
    _, names, saved, _, _ = ask([CUT], [CUT])

    assert (names[-1], saved) == ("error", [])


def test_created_tasks_are_kept_when_no_text_follows(ask):
    _, names, saved, tasks, _ = ask(CREATE, [CUT], [CUT])

    assert (names[-1], len(tasks)) == ("done", 1)
    assert saved[0].startswith("*" + NOTE)
