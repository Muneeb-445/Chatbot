"""Structured application logging with request correlation and secret redaction."""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import uuid
from contextvars import ContextVar
from copy import copy
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Mapping

from app.core.log_tables import TableFormatter, is_for_terminal

MAX_LOG_FILE_BYTES = 5 * 1024 * 1024
LOG_FILE_COUNT = 5  # the oldest is deleted


request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
user_id_var: ContextVar[int | None] = ContextVar("user_id", default=None)
conversation_id_var: ContextVar[int | None] = ContextVar("conversation_id", default=None)

_SECRET_KEYS = re.compile(
    r"(authorization|api[_-]?key|token|password|secret|cookie|set-cookie)",
    re.IGNORECASE,
)
_SECRET_VALUES = re.compile(
    r"\b(?:gsk_[A-Za-z0-9_-]+|AIza[A-Za-z0-9_-]+|AQ\.[A-Za-z0-9_-]+|sk-[A-Za-z0-9_-]+|Bearer\s+[A-Za-z0-9._~+/-]+)\b",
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


def _is_secret(key: str, value: Any) -> bool:
    if key.endswith("_tokens") and (value is None or type(value) is int):
        return False  # a token count, such as input_tokens
    return bool(_SECRET_KEYS.search(key))


def redact(value: Any) -> Any:
    """Recursively redact credentials and common secret-bearing values."""
    if isinstance(value, Mapping):
        return {
            str(key): "[REDACTED]" if _is_secret(str(key), item) else redact(item)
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


class TextFormatter(logging.Formatter):
    """One line per event, without its details."""

    def __init__(self) -> None:
        super().__init__(
            "%(asctime)s %(levelname)s [%(name)s] "
            "request_id=%(request_id)s user_id=%(user_id)s "
            "conversation_id=%(conversation_id)s event=%(event_name)s %(message)s"
        )

    def format(self, record: logging.LogRecord) -> str:
        record = copy(record)  # the file handler formats the same record
        record.request_id = request_id_var.get() or "-"
        record.user_id = user_id_var.get() or "-"
        record.conversation_id = conversation_id_var.get() or "-"
        record.event_name = getattr(record, "event", "-")
        return super().format(record)


class LogFileHandler(RotatingFileHandler):
    """Write JSON lines to a file of limited size. Problems never stop the app."""

    def __init__(self, path: Path):
        super().__init__(
            path,
            maxBytes=MAX_LOG_FILE_BYTES,
            backupCount=LOG_FILE_COUNT - 1,
            encoding="utf-8",
            delay=True,
        )
        self.setFormatter(JsonFormatter())
        self._warned = False

    def doRollover(self) -> None:
        try:
            super().doRollover()
        except OSError:
            # Windows cannot rename a file that another program has open. Keep writing to it
            self.stream = self._open()

    def handleError(self, record: logging.LogRecord) -> None:
        if not self._warned:
            self._warned = True
            print(f"Warning: cannot write the log file {self.baseFilename}", file=sys.stderr)


def _terminal_handler(log_format: str) -> logging.Handler:
    handler = logging.StreamHandler(sys.stdout)
    if log_format == "json":
        handler.setFormatter(JsonFormatter())
    elif log_format == "text":
        handler.setFormatter(TextFormatter())
    else:
        colour = sys.stdout.isatty() and "NO_COLOR" not in os.environ
        if colour and os.name == "nt":
            os.system("")  # turns on colours in older Windows terminals
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="backslashreplace")  # characters the terminal lacks
        handler.setFormatter(TableFormatter(request_id_var.get, redact, colour))
        handler.addFilter(is_for_terminal)
    return handler


def _file_handler(path: str) -> logging.Handler | None:
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        return LogFileHandler(Path(path))
    except OSError:
        print(f"Warning: cannot write the log file {path}", file=sys.stderr)
        return None


def configure_logging(level: str = "INFO", log_format: str = "table", log_file: str = "") -> None:
    """Send logs to the terminal in the chosen format and, as JSON, to a file."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    log_format = log_format.lower()

    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
        if isinstance(handler, LogFileHandler):
            handler.close()
    root.addHandler(_terminal_handler(log_format))
    file_handler = _file_handler(log_file) if log_file else None
    if file_handler:
        root.addHandler(file_handler)
    root.setLevel(numeric_level)

    if log_format == "table":
        # Show uvicorn's messages as rows too, instead of in its own format
        for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
            logging.getLogger(name).handlers.clear()
            logging.getLogger(name).propagate = True
    logging.getLogger("uvicorn.error").setLevel(numeric_level)
    # Every request, and every call to an AI service, is already logged by the app itself
    logging.getLogger("uvicorn.access").setLevel(max(numeric_level, logging.WARNING))
    logging.getLogger("httpx").setLevel(max(numeric_level, logging.WARNING))
    logging.getLogger("httpx2").setLevel(max(numeric_level, logging.WARNING))
    # Loading the models is logged by the integrations
    logging.getLogger("sentence_transformers").setLevel(max(numeric_level, logging.WARNING))
    # Reports harmless font problems, sometimes for every page of a PDF
    logging.getLogger("pdfminer").setLevel(logging.ERROR)


def log_event(logger: logging.Logger, level: str, event: str, message: str, **fields: Any) -> None:
    """Emit a structured event without user prompts or retrieved content."""
    getattr(logger, level.lower())(message, extra={"event": event, **redact(fields)})
