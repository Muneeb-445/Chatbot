"""Structured application logging with request correlation and secret redaction."""

from __future__ import annotations

import json
import logging
import re
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Mapping


request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
user_id_var: ContextVar[int | None] = ContextVar("user_id", default=None)
conversation_id_var: ContextVar[int | None] = ContextVar("conversation_id", default=None)

_SECRET_KEYS = re.compile(
    r"(authorization|api[_-]?key|token|password|secret|cookie|set-cookie)",
    re.IGNORECASE,
)
_SECRET_VALUES = re.compile(
    r"\b(?:gsk_[A-Za-z0-9_-]+|sk-[A-Za-z0-9_-]+|Bearer\s+[A-Za-z0-9._~+/-]+)\b",
    re.IGNORECASE,
)


def generate_request_id() -> str:
    return uuid.uuid4().hex


def sanitize_request_id(value: str | None) -> str:
    """Accept only short, safe request identifiers supplied by a caller."""
    if value:
        cleaned = re.sub(r"[^A-Za-z0-9._-]", "", value.strip())
        if 1 <= len(cleaned) <= 128:
            return cleaned
    return generate_request_id()


def set_log_context(
    *,
    request_id: str | None = None,
    user_id: int | None = None,
    conversation_id: int | None = None,
) -> tuple[Any, Any, Any]:
    """Set context values and return reset tokens."""
    return (
        request_id_var.set(request_id if request_id is not None else request_id_var.get()),
        user_id_var.set(user_id if user_id is not None else user_id_var.get()),
        conversation_id_var.set(
            conversation_id if conversation_id is not None else conversation_id_var.get()
        ),
    )


def clear_log_context(tokens: tuple[Any, Any, Any]) -> None:
    # BaseHTTPMiddleware and StreamingResponse may execute in different asyncio
    # contexts. Setting values back to None is safe across those boundaries.
    del tokens
    conversation_id_var.set(None)
    user_id_var.set(None)
    request_id_var.set(None)


def redact(value: Any) -> Any:
    """Recursively redact credentials and common secret-bearing values."""
    if isinstance(value, Mapping):
        return {
            str(key): "[REDACTED]" if _SECRET_KEYS.search(str(key)) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return _SECRET_VALUES.sub("[REDACTED]", value)
    return value


class JsonFormatter(logging.Formatter):
    """Render logs as one JSON object per line."""

    _reserved = {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
    }

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
            "user_id": user_id_var.get(),
            "conversation_id": conversation_id_var.get(),
        }

        for key, value in record.__dict__.items():
            if key not in self._reserved and not key.startswith("_"):
                payload[key] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(redact(payload), ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO", log_format: str = "json") -> None:
    """Configure the application-wide root logger."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    if log_format.lower() == "json":
        handler.setFormatter(JsonFormatter())
    else:
        class TextFormatter(logging.Formatter):
            def format(self, record: logging.LogRecord) -> str:
                record.request_id = request_id_var.get() or "-"
                record.user_id = user_id_var.get() or "-"
                record.conversation_id = conversation_id_var.get() or "-"
                record.event_name = getattr(record, "event", "-")
                return super().format(record)

        handler.setFormatter(
            TextFormatter(
                "%(asctime)s %(levelname)s [%(name)s] "
                "request_id=%(request_id)s user_id=%(user_id)s "
                "conversation_id=%(conversation_id)s event=%(event_name)s %(message)s"
            )
        )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(numeric_level)

    logging.getLogger("uvicorn.access").setLevel(numeric_level)
    logging.getLogger("uvicorn.error").setLevel(numeric_level)


def log_event(logger: logging.Logger, level: str, event: str, message: str, **fields: Any) -> None:
    """Emit a structured event without user prompts or retrieved content."""
    getattr(logger, level.lower())(message, extra={"event": event, **redact(fields)})
