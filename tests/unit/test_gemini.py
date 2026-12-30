"""What is special about Gemini, with a fake client. The formats were copied from real answers."""

import logging
from types import SimpleNamespace

import httpx2 as httpx
import pytest
from openai import APIStatusError, AuthenticationError, BadRequestError, RateLimitError

from app.ai import agent
from app.ai.llm import openai_compatible
from app.ai.llm.factory import get_llm
from app.ai.llm.gemini import GeminiLLM
from app.core.config import get_settings
from app.core.logging_config import redact

REQUEST = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/")
SECRET_TEXT = "my private question"
SIGNATURE = {"google": {"thought_signature": "EqQBCqEB"}}


def _chunk(content=None, calls=(), tokens=(9, 2), end="stop"):
    delta = SimpleNamespace(content=content, tool_calls=list(calls))
    usage = SimpleNamespace(prompt_tokens=tokens[0], completion_tokens=tokens[1])
    return SimpleNamespace(choices=[SimpleNamespace(delta=delta, finish_reason=end)], usage=usage)


def _call(call_id, name, arguments="{}", **extra):
    function = SimpleNamespace(name=name, arguments=arguments)
    return SimpleNamespace(index=None, id=call_id, function=function, **extra)


def _refusal(cls, code, status, details=(), message=SECRET_TEXT):
    error = {"code": code, "message": message, "status": status, "details": list(details)}
    return cls("x", response=httpx.Response(code, request=REQUEST), body=[{"error": error}])


def _limit(*quota_ids, delay="48s"):
    google = "type.googleapis.com/google.rpc."
    return _refusal(
        RateLimitError,
        429,
        "RESOURCE_EXHAUSTED",
        [
            {"@type": f"{google}QuotaFailure", "violations": [{"quotaId": q} for q in quota_ids]},
            {"@type": f"{google}RetryInfo", "retryDelay": delay},
        ],
    )


PER_MINUTE = "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"
PER_DAY = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
TOKENS_PER_MINUTE = "GenerateContentInputTokensPerModelPerMinute-FreeTier"


@pytest.fixture()
def gemini(isolated_db, monkeypatch) -> GeminiLLM:
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(openai_compatible.time, "sleep", lambda seconds: None)
    get_settings.cache_clear()
    llm = get_llm("gemini-3.5-flash-lite")
    assert isinstance(llm, GeminiLLM)
    return llm


@pytest.fixture()
def script(gemini):
    """Set Gemini's answers. Returns the list of requests that it gets."""

    def run(*responses):
        answers = iter(responses)
        requests = []

        def create(**request):
            requests.append({**request, "messages": list(request["messages"])})
            answer = next(answers)
            if isinstance(answer, Exception):
                raise answer
            return answer

        completions = SimpleNamespace(create=create)
        gemini.client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        return requests

    return run


@pytest.fixture()
def ask(gemini, script, caplog):
    def run(*responses):
        script(*responses)
        with caplog.at_level(logging.INFO, logger="chatbot.llm"):
            chunks = list(gemini.stream_chat([{"role": "user", "content": SECRET_TEXT}], tools=[{}]))
        assert SECRET_TEXT not in str([vars(record) for record in caplog.records])
        return chunks, caplog.records

    return run


def test_several_tool_calls_without_an_index_stay_apart(ask):
    chunks, _ = ask(
        [
            _chunk(calls=[_call("a", "create_task", '{"title":"1"}', extra_content=SIGNATURE)]),
            _chunk(calls=[_call("b", "create_task", '{"title":"2"}'), _call("c", "list_notes")]),
            _chunk(),
        ]
    )

    calls = chunks[-1].tool_calls
    assert [(call.id, call.name, call.arguments) for call in calls] == [
        ("a", "create_task", '{"title":"1"}'),
        ("b", "create_task", '{"title":"2"}'),
        ("c", "list_notes", "{}"),
    ]
    assert [call.extra_content for call in calls] == [SIGNATURE, None, None]


def test_a_tool_call_in_pieces_is_put_together(ask):
    pieces = [_call("a", "create_task", '{"title":'), _call("a", None, '"1'), _call(None, None, '"}')]

    chunks, _ = ask([_chunk(calls=[piece]) for piece in pieces])

    assert [call.arguments for call in chunks[-1].tool_calls] == ['{"title":"1"}']


def test_only_the_last_token_count_is_used(ask):
    chunks, _ = ask([_chunk("Par", tokens=(9, 1)), _chunk("is.", tokens=(9, 3))])

    assert (chunks[-1].usage.input_tokens, chunks[-1].usage.output_tokens) == (9, 3)


def test_the_signature_goes_back_with_the_tool_result(gemini, script, db):
    requests = script(
        [_chunk(calls=[_call("a", "list_tasks", extra_content=SIGNATURE), _call("b", "list_tasks")])],
        [_chunk("Done")],
    )

    list(agent.run_agent_stream(gemini, db, 1, [{"role": "user", "content": "Hi"}]))

    first, second = requests[1]["messages"][1]["tool_calls"]
    assert first["extra_content"] == SIGNATURE
    assert "extra_content" not in second


def test_it_waits_as_long_as_gemini_asks(ask):
    chunks, records = ask(_limit(PER_MINUTE), [_chunk("Hi")])

    assert [chunk.type for chunk in chunks] == ["waiting", "text", "done"]
    assert chunks[0].wait_seconds == 49
    assert records[0].error_kind == "requests per minute"
    assert records[0].reason == f"RESOURCE_EXHAUSTED, {PER_MINUTE}"


def test_a_daily_limit_does_not_wait_even_if_gemini_names_a_time(ask):
    chunks, records = ask(_limit(PER_MINUTE, PER_DAY, delay="5s"))

    assert [chunk.type for chunk in chunks] == ["error"]
    assert "daily limit" in chunks[0].error_message
    assert records[0].error_kind == "requests per day"
    assert records[0].retry_in_ms is None
    assert (chunks[0].used_up, chunks[0].free_in_seconds) == (True, None)


def test_a_token_limit_is_named(ask):
    _, records = ask(_limit(TOKENS_PER_MINUTE), [_chunk("Hi")])

    assert records[0].error_kind == "tokens per minute"


@pytest.mark.parametrize(
    ("cls", "code"), [(BadRequestError, 400), (APIStatusError, 403), (AuthenticationError, 401)]
)
def test_a_wrong_key_is_explained(ask, cls, code):
    chunks, records = ask(
        _refusal(cls, code, "INVALID_ARGUMENT", message="Please pass a valid API key")
    )

    assert "Gemini API key is invalid. Please check GEMINI_API_KEY" in chunks[0].error_message
    assert records[0].event == "llm_authentication_failed"


def test_another_bad_request_is_not_a_wrong_key(ask):
    chunks, records = ask(_refusal(BadRequestError, 400, "INVALID_ARGUMENT"))

    assert "returned an error" in chunks[0].error_message
    assert (records[0].event, records[0].reason) == ("llm_api_error", "INVALID_ARGUMENT")


def test_an_overloaded_model_is_tried_again(ask):
    chunks, _ = ask(_refusal(APIStatusError, 503, "UNAVAILABLE"), [_chunk("Hi")])

    assert [chunk.type for chunk in chunks] == ["waiting", "text", "done"]


def test_a_model_that_stays_overloaded_is_explained(ask):
    chunks, _ = ask(*[_refusal(APIStatusError, 503, "UNAVAILABLE")] * 3)

    assert [chunk.type for chunk in chunks] == ["waiting", "waiting", "error"]
    assert "overloaded" in chunks[-1].error_message


@pytest.mark.parametrize("body", [None, [], ["x"], {"error": "x"}, [{"error": {"details": ["x"]}}]])
def test_an_unreadable_error_is_no_problem(gemini, body):
    error = RateLimitError("x", response=httpx.Response(429, request=REQUEST), body=body)

    assert gemini._reason(error) == "RateLimitError"
    assert gemini._requested_wait(error) is None


def test_the_model_list_with_long_names(gemini):
    names = [SimpleNamespace(id="models/gemini-3.5-flash-lite")]
    models = SimpleNamespace(list=lambda timeout: SimpleNamespace(data=names))
    gemini.client = SimpleNamespace(models=models)

    assert gemini.is_available()


@pytest.mark.parametrize("key", ["AIzaSyMadeUp_1-2", "AQ.MadeUp_1-2"])
def test_google_keys_never_reach_the_logs(key):
    assert key not in redact(f"failed with {key}")


@pytest.mark.parametrize(("end", "reason"), [(None, "no end signal"), ("length", "length limit")])
def test_a_cut_off_answer_is_noticed(ask, end, reason):
    chunks, records = ask([_chunk("Half an", end=end)])

    assert [chunk.type for chunk in chunks] == ["text", "cut_off"]
    assert (chunks[-1].usage.output_tokens, chunks[-1].tool_call_started) == (2, False)
    assert [record.event for record in records] == ["llm_completed", "llm_cut_off"]
    assert records[1].reason == reason


def test_a_cut_off_tool_call_is_not_passed_on(ask):
    chunks, _ = ask([_chunk(calls=[_call("a", "create_task", '{"title":')], end=None)])

    assert [chunk.type for chunk in chunks] == ["cut_off"]
    assert chunks[0].tool_call_started
