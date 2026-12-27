"""What is logged about Groq calls, with a fake Groq client."""

import logging
from types import SimpleNamespace

import httpx
import pytest
from groq import APIConnectionError, APIError, APIStatusError, RateLimitError

from app.ai.llm import groq as groq_module
from app.ai.llm.groq import GroqLLM, _error_kind, _reason

REQUEST = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
SECRET_TEXT = "my private question"


def _chunk(content=None, tool=None, usage=None):
    calls = tool and [
        SimpleNamespace(index=0, id="c1", function=SimpleNamespace(name=tool, arguments="{}"))
    ]
    delta = SimpleNamespace(content=content, tool_calls=calls)
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=delta)],
        x_groq=usage and SimpleNamespace(usage=usage),
    )


USAGE = SimpleNamespace(prompt_tokens=1492, completion_tokens=55)


def _refusal(cls, status, message, headers=None):
    body = {"error": {"message": message, "failed_generation": SECRET_TEXT}}
    return cls(message, response=httpx.Response(status, request=REQUEST, headers=headers), body=body)


def _limit(name="tokens per minute (TPM)", retry_after=None):
    return _refusal(
        RateLimitError,
        429,
        f"Rate limit reached for model `m` in organization `org_abc123` service tier `on_demand` on {name}: "
        "Limit 8000, Used 7900. Please try again in 14s. Need more tokens? Upgrade today",
        retry_after and {"retry-after": str(retry_after)},
    )


@pytest.fixture()
def ask(isolated_db, monkeypatch, caplog):
    """Run one call against scripted responses. Returns the chunks and the log records."""
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(groq_module.time, "sleep", lambda seconds: None)
    groq_module.get_settings.cache_clear()

    def run(*responses):
        script = iter(responses)

        def create(**kwargs):
            response = next(script)
            if isinstance(response, Exception):
                raise response
            return response

        llm = GroqLLM()
        llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="chatbot.llm"):
            chunks = list(llm.stream_chat([{"role": "user", "content": SECRET_TEXT}], tools=[{}]))
        assert SECRET_TEXT not in str([vars(record) for record in caplog.records])
        return chunks, caplog.records

    return run


def test_tokens_are_logged_and_passed_on(ask):
    chunks, records = ask([_chunk("Hi"), _chunk(usage=USAGE)])

    assert chunks[-1].type == "done"
    assert (chunks[-1].usage.input_tokens, chunks[-1].usage.output_tokens) == (1492, 55)
    assert (records[0].event, records[0].input_tokens, records[0].output_tokens) == (
        "llm_completed",
        1492,
        55,
    )


def test_tool_calls_carry_the_tokens_too(ask):
    chunks, records = ask([_chunk(tool="list_tasks"), _chunk(usage=USAGE)])

    assert chunks[-1].tool_calls[0].name == "list_tasks"
    assert chunks[-1].usage.input_tokens == 1492
    assert records[0].tool_call_count == 1


def test_a_missing_token_count_is_not_a_problem(ask):
    chunks, records = ask([_chunk("Hi")])

    assert chunks[-1].usage is None
    assert records[0].input_tokens is None


def test_a_refusal_shows_its_reason_and_the_wait(ask):
    chunks, records = ask(_limit(), [_chunk("Hi")])

    refused, completed = records
    assert refused.error_kind == "tokens per minute"
    assert refused.reason.startswith("Rate limit reached for model `m` on tokens per minute")
    assert "abc123" not in refused.reason and "Upgrade" not in refused.reason
    assert refused.retry_in_ms == 1000
    assert (completed.event, completed.attempt) == ("llm_completed", 2)
    assert [chunk.type for chunk in chunks] == ["waiting", "text", "done"]


def test_the_wait_follows_groqs_request(ask):
    chunks, records = ask(_limit(retry_after=23), _limit(retry_after=18), [_chunk("Hi")])

    assert [c.wait_seconds for c in chunks if c.type == "waiting"] == [23.5, 18.5]
    assert [r.retry_in_ms for r in records[:2]] == [23500, 18500]
    assert chunks[-1].type == "done"


def test_it_never_waits_longer_than_a_minute(ask):
    chunks, records = ask(_limit(retry_after=40), _limit(retry_after=40))

    assert [chunk.type for chunk in chunks] == ["waiting", "error"]
    assert records[-1].retry_in_ms is None


def test_a_daily_limit_fails_at_once_and_says_so(ask):
    chunks, _ = ask(_limit("requests per day (RPD)", retry_after=864))

    assert [chunk.type for chunk in chunks] == ["error"]
    assert "daily limit" in chunks[0].error_message


@pytest.mark.parametrize(("cls", "status"), [(RateLimitError, 429), (APIStatusError, 413)])
def test_a_request_that_is_too_large_is_not_repeated(ask, cls, status):
    chunks, _ = ask(_refusal(cls, status, "Request too large for model `m`", {"retry-after": "1"}))

    assert [chunk.type for chunk in chunks] == ["error"]
    assert "too long" in chunks[0].error_message


def test_short_outages_are_retried(ask):
    outage = _refusal(APIStatusError, 503, "Over capacity")

    chunks, _ = ask(APIConnectionError(request=REQUEST), outage, [_chunk("Hi")])

    assert [chunk.type for chunk in chunks] == ["waiting", "waiting", "text", "done"]


def test_a_long_outage_ends_with_an_error(ask):
    chunks, records = ask(*[APIConnectionError(request=REQUEST)] * 3)

    assert [chunk.type for chunk in chunks] == ["waiting", "waiting", "error"]
    assert len(records) == 3


def test_an_answer_that_already_started_is_not_repeated(ask):
    def stream():
        yield _chunk("Hi")
        raise APIConnectionError(request=REQUEST)

    chunks, _ = ask(stream())

    assert [chunk.type for chunk in chunks] == ["text", "error"]


def test_the_groq_library_does_not_retry_by_itself(isolated_db, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    groq_module.get_settings.cache_clear()

    assert GroqLLM().client.max_retries == 0


def test_the_last_refusal_has_no_retry(ask):
    chunks, records = ask(*[_limit()] * 5)

    assert chunks[-1].type == "error"
    assert [record.retry_in_ms for record in records] == [1000, 2000, 4000, 8000, None]


def test_the_non_streaming_retry_is_logged(ask):
    message = SimpleNamespace(content="Hi", tool_calls=None)
    answer = SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=USAGE)

    chunks, records = ask(_refusal(APIStatusError, 400, "Failed to call a function."), answer)

    assert [record.event for record in records] == ["llm_api_error", "llm_completed"]
    assert records[0].reason == "Failed to call a function."
    assert records[1].streaming is False
    assert chunks[-1].usage.output_tokens == 55


def test_an_error_in_the_middle_of_the_stream_shows_its_reason(ask):
    def stream():
        yield _chunk("Hi")
        raise APIError("Tool call failed", request=REQUEST, body={"message": "Tool call failed"})

    chunks, records = ask(stream())

    assert chunks[-1].type == "error"
    assert (records[-1].event, records[-1].reason) == ("llm_unexpected_error", "Tool call failed")


@pytest.mark.parametrize(
    ("message", "kind"),
    [
        ("Request too large for model `m` on output tokens per minute (OTPM): Limit 1000", "request too large"),
        ("Rate limit reached on requests per day (RPD): Limit 100", "requests per day"),
        ("Something new", "other"),
        ("", "other"),
    ],
)
def test_error_kinds(message, kind):
    assert _error_kind(message) == kind


def test_a_reason_without_a_readable_body():
    assert _reason(ValueError(SECRET_TEXT)) == "ValueError"
    assert len(_reason(_refusal(APIStatusError, 500, "x" * 5000))) == 200
