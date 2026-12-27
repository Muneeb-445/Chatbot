import io
import json
import logging

from app.core.logging_config import JsonFormatter, log_event, redact, set_log_context, clear_log_context


def test_redact_secret_values_and_keys():
    assert redact({"GROQ_API_KEY": "real-value"})["GROQ_API_KEY"] == "[REDACTED]"
    assert "[REDACTED]" in redact("using gsk_abcdef123")


def test_json_formatter_includes_context_and_event():
    stream = io.StringIO()
    logger = logging.getLogger("test.structured")
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)

    tokens = set_log_context(request_id="req-123", user_id=7, conversation_id=42)
    log_event(
        logger,
        "info",
        "chat_completed",
        "Chat stream completed",
        duration_ms=12.5,
    )
    clear_log_context(tokens)

    payload = json.loads(stream.getvalue())
    assert payload["event"] == "chat_completed"
    assert payload["request_id"] == "req-123"
    assert payload["user_id"] == 7
    assert payload["conversation_id"] == 42


def test_explicit_conversation_id_overrides_missing_context():
    stream = io.StringIO()
    logger = logging.getLogger("test.conversation")
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)

    log_event(
        logger,
        "info",
        "llm_completed",
        "LLM provider request completed",
        provider="groq",
        conversation_id=31,
    )

    payload = json.loads(stream.getvalue())
    assert payload["conversation_id"] == 31


def test_token_counts_are_shown_but_other_tokens_are_not():
    fields = {"input_tokens": 1492, "output_tokens": None, "access_token": "abc", "x_tokens": "abc"}

    assert redact(fields) == {
        "input_tokens": 1492,
        "output_tokens": None,
        "access_token": "[REDACTED]",
        "x_tokens": "[REDACTED]",
    }
