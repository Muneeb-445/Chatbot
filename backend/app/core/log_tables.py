"""Show log events as tables: one row per event, and a summary for each chat and PDF.

Only plain characters are used, so the output is correct in every terminal and file.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Callable, Iterable, Sequence

HEADER_EVERY = 40  # rows, so the column names stay visible
MAX_DETAILS = 110

# (title, width, right-aligned); the last column has no fixed width
_COLUMNS = [
    ("TIME", 8, False),
    ("LEVEL", 5, False),
    ("ID", 6, False),
    ("AREA", 6, False),
    ("EVENT", 24, False),
    ("TIME TAKEN", 10, True),
    ("RESULT", 9, False),
    ("DETAILS", 0, False),
]
_LEVELS = {"WARNING": "WARN", "CRITICAL": "FATAL"}
_COLOURS = {"WARNING": "\033[33m", "ERROR": "\033[31m", "CRITICAL": "\033[31m"}

# Shown in the file only: the chat table says the same, or the request is routine
_FILE_ONLY_EVENTS = {"agent_completed"}
_ROUTINE_PATHS = ("/assets/", "/api/health")


def seconds(milliseconds: float | None) -> str:
    return "-" if milliseconds is None else f"{milliseconds / 1000:.2f} s"


def render_table(
    headers: Sequence[str],
    rows: Iterable[Sequence[Any]],
    right: Sequence[int] = (),
    footer: Iterable[Sequence[Any]] = (),
) -> str:
    """Draw a table. "right" holds the positions of right-aligned columns."""
    body = [[_cell(value) for value in row] for row in rows]
    foot = [[_cell(value) for value in row] for row in footer]
    widths = [max(map(len, column)) for column in zip(headers, *body, *foot)]

    def line(cells: Sequence[str]) -> str:
        return "  ".join(
            cell.rjust(width) if i in right else cell.ljust(width)
            for i, (cell, width) in enumerate(zip(cells, widths))
        ).rstrip()

    rule = "  ".join("-" * width for width in widths)
    lines = [line(headers), rule, *map(line, body)]
    if foot:
        lines += [rule, *map(line, foot)]
    return "\n".join(lines)


def _cell(value: Any) -> str:
    """Text for one cell. Line breaks and control characters could fake other log rows."""
    if value is None:
        return "-"
    return re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+", " ", str(value))


def _cut(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 3] + "..."


def _shares(parts: list[float], total: float) -> list[str]:
    return [f"{100 * part / total:.0f}%" if total else "-" for part in parts]


def chat_table(record: Any, request_id: str) -> str:
    """Where the time and the tokens of one answer went."""
    steps = record.steps
    other = max(0.0, record.duration_ms - sum(step["duration_ms"] for step in steps))
    shares = _shares([step["duration_ms"] for step in steps] + [other], record.duration_ms)
    rows = [
        (
            step["step"],
            _step_name(step),
            seconds(step["duration_ms"]),
            share,
            step["input_tokens"],
            step["output_tokens"],
            step["result"],
        )
        for step, share in zip(steps, shares)
    ]
    rows.append(("-", "Other", seconds(other), shares[-1], None, None, None))
    footer = [
        ("", "TOTAL", seconds(record.duration_ms), "100%", record.input_tokens, record.output_tokens, ""),
        ("", "First word after", seconds(record.first_word_ms), "", "", "", ""),
    ]
    title = (
        f"CHAT {request_id} | user {_cell(record.user_id)} | chat {_cell(record.conversation_id)}"
        f" | {_cell(record.model)} | {_cell(record.status)}"
    )
    headers = ("STEP", "WHAT", "TIME", "SHARE", "TOKENS IN", "TOKENS OUT", "RESULT")
    table = render_table(headers, rows, right=(2, 3, 4, 5), footer=footer)
    return f"\n{title}\n{table}\n"


def _step_name(step: dict[str, Any]) -> str:
    if step["kind"] == "tool":
        return f"Tool: {step['name']}"
    if step["kind"] == "wait":
        return f"Waiting: {step['name']}"
    action = {"answer": "write the answer", "cut off": "write", "failed": "call"}.get(step["result"], "choose a tool")
    return f"{step['name'].capitalize()}: {action}"


def pdf_table(record: Any, request_id: str) -> str:
    """Where the time went while a PDF was processed."""
    stages = record.stages
    other = max(0.0, record.duration_ms - sum(stage["duration_ms"] for stage in stages))
    parts = [*stages, {"stage": "Other", "duration_ms": other}]
    shares = _shares([part["duration_ms"] for part in parts], record.duration_ms)
    rows = [(p["stage"], seconds(p["duration_ms"]), share) for p, share in zip(parts, shares)]
    title = (
        f"PDF {_cell(record.document_id)} | {request_id} | user {_cell(record.user_id)}"
        f" | {_cell(record.page_count)} pages | {_cell(record.chunk_count)} chunks | ready"
    )
    footer = [("TOTAL", seconds(record.duration_ms), "100%")]
    table = render_table(("STAGE", "TIME", "SHARE"), rows, right=(1, 2), footer=footer)
    return f"\n{title}\n{table}\n"


# --- Rows -------------------------------------------------------------------
# Each function returns (area, event, result, details)
Row = tuple[str, str, Any, str]


def _join(*parts: Any) -> str:
    return ", ".join(str(part) for part in parts if part not in (None, ""))


def _count(value: int | None, name: str) -> str | None:
    return None if value is None else f"{value} {name}"


def _http(record: Any) -> Row:
    status = getattr(record, "status_code", "failed")
    # The time is measured until the answer starts, not until it is complete
    details = "answer starts" if record.path == "/api/chat" and status == 200 else ""
    return "http", f"{record.method} {record.path}", status, details


def _ai_service(record: Any) -> Row:
    service = getattr(record, "provider", "ai")
    model = record.model.split("/")[-1]
    if record.event == "llm_completed":
        details = _join(model, _count(record.input_tokens, "in"), _count(record.output_tokens, "out"))
        return service, "call", "ok", details
    status = getattr(record, "status_code", None)
    wait = getattr(record, "retry_in_ms", None)
    # The wait comes first, so that a long reason cannot push it out
    details = _join(status, wait and f"retry in {wait / 1000:.0f} s", getattr(record, "reason", None))
    return service, "call", "failed", details


def _tool(record: Any) -> Row:
    if record.event == "agent_tool_failed":
        return "tool", record.tool_name, "failed", record.reason
    return "tool", record.tool_name, "ok", _count(record.result_count, "results") or ""


def _row(area: str, event: str, result: str, details: Callable[[Any], str] = lambda r: "") -> Any:
    return lambda record: (area, event, result, details(record))


_ROWS: dict[str, Callable[[Any], Row]] = {
    "http_request_completed": _http,
    "http_request_failed": _http,
    "http_unhandled_exception": _row("http", "error", "failed", lambda r: r.exception_type),
    "llm_completed": _ai_service,
    "llm_rate_limited": _ai_service,
    "llm_api_error": _ai_service,
    "llm_connection_failed": _ai_service,
    "llm_authentication_failed": _ai_service,
    "llm_fallback_failed": _ai_service,
    "llm_unexpected_error": _ai_service,
    "llm_cut_off": lambda r: (
        r.provider,
        "answer",
        "cut off",
        _join(r.model.split("/")[-1], r.reason),
    ),
    "llm_check_failed": lambda r: (r.provider, "check", "failed", _join(r.model, r.reason)),
    "agent_tool_completed": _tool,
    "agent_tool_failed": _tool,
    "chat_started": _row(
        "chat", "started", "-", lambda r: f"user {r.user_id}, chat {r.conversation_id}"
    ),
    "reranking_completed": _row("search", "rerank", "ok", lambda r: f"{r.text_count} candidates"),
    "reranking_failed": _row("search", "rerank", "failed"),
    "reranker_loaded": _row("search", "load reranker", "ok"),
    "reranker_load_failed": _row("search", "load reranker", "failed", lambda r: r.getMessage()),
    "document_processing_failed": _row(
        "pdf",
        "process",
        "failed",
        lambda r: _join(f"document {r.document_id}", getattr(r, "reason", None)),
    ),
    "file_delete_failed": _row("pdf", "delete file", "failed", lambda r: r.exception_type),
    "ocr_model_loading": _row("pdf", "load OCR model", "-"),
    "embedding_model_loading": _row("app", "load embedding model", "-", lambda r: r.model),
    "embedding_model_loaded": _row("app", "load embedding model", "ok"),
    "application_started": _row("app", "started", "ok", lambda r: f"LLM mode {r.llm_mode}"),
    "rate_limit_redis_unavailable": _row(
        "app", "redis", "failed", lambda r: f"{r.limiter} limit: {r.exception_type}"
    ),
}


def is_for_terminal(record: logging.LogRecord) -> bool:
    """Leave out events that only add noise. They are still written to the log file."""
    event = getattr(record, "event", None)
    if event in _FILE_ONLY_EVENTS:
        return False
    if event == "http_request_completed" and getattr(record, "status_code", 500) < 400:
        return not str(getattr(record, "path", "")).startswith(_ROUTINE_PATHS)
    return True


class TableFormatter(logging.Formatter):
    """Format records as table rows. The handler's lock keeps rows and tables whole."""

    def __init__(
        self,
        get_request_id: Callable[[], str | None],
        hide_secrets: Callable[[str], str],
        colour: bool = False,
    ):
        super().__init__()
        self._hide_secrets = hide_secrets
        self._get_request_id = get_request_id
        self._colour = colour
        self._rows_until_header = 0

    def format(self, record: logging.LogRecord) -> str:
        request_id = (self._get_request_id() or "")[:6] or "-"
        event = getattr(record, "event", None)
        try:
            if event in ("chat_completed", "document_processed"):
                table = chat_table if event == "chat_completed" else pdf_table
                self._rows_until_header = 0
                return table(record, request_id)
            area, name, result, details = _ROWS[event](record) if event in _ROWS else _plain(record)
        except (AttributeError, KeyError, TypeError):  # a field is missing: still show the event
            area, name, result, details = _plain(record)

        text = self._line(record, request_id, area, name, result, details)
        if record.exc_info:
            text += "\n" + self.formatException(record.exc_info)
        text = self._hide_secrets(text)
        if self._colour and record.levelname in _COLOURS:
            text = f"{_COLOURS[record.levelname]}{text}\033[0m"
        return self._header() + text

    def _line(self, record: logging.LogRecord, request_id: str, *row: Any) -> str:
        area, name, result, details = row
        values = [
            time.strftime("%H:%M:%S", time.localtime(record.created)),
            _LEVELS.get(record.levelname, record.levelname),
            request_id,
            area,
            name,
            seconds(getattr(record, "duration_ms", None)),
            result,
            details or None,
        ]
        cells = []
        for value, (_, width, right) in zip(values, _COLUMNS):
            cell = _cut(_cell(value), width or MAX_DETAILS)
            cells.append(cell.rjust(width) if right else cell.ljust(width))
        return "  ".join(cells).rstrip()

    def _header(self) -> str:
        if self._rows_until_header > 0:
            self._rows_until_header -= 1
            return ""
        self._rows_until_header = HEADER_EVERY - 1
        titles = "  ".join(t.rjust(w) if right else t.ljust(w) for t, w, right in _COLUMNS)
        rule = "  ".join("-" * (width or 30) for _, width, _ in _COLUMNS)
        return f"{titles.rstrip()}\n{rule}\n"


def _plain(record: logging.LogRecord) -> Row:
    """A row for events without their own layout, such as messages from libraries."""
    ours = record.name.split(".")[0] == "chatbot"
    result = "failed" if record.levelno >= logging.ERROR else "-"
    name = getattr(record, "event", None) or record.name.split(".")[0]
    return ("app" if ours else "other"), name, result, record.getMessage()
