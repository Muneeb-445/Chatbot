"""The table view of the logs in the terminal, and the log file."""

import io
import json
import logging

import pytest

from app.core import logging_config
from app.core.log_tables import TableFormatter, is_for_terminal, render_table
from app.core.logging_config import LogFileHandler, configure_logging, log_event, redact


@pytest.fixture()
def terminal():
    """A logger that writes tables to memory, like the terminal does."""
    stream = io.StringIO()
    logger = logging.getLogger("chatbot.test_tables")
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(TableFormatter(lambda: "a1b2c3d4e5f6", redact))
    handler.addFilter(is_for_terminal)
    logger.addHandler(handler)

    def log(event, level="info", message="message", **fields) -> list[str]:
        """Log an event and return all lines so far, without the times."""
        log_event(logger, level, event, message, **fields)
        return [line[10:] if line[2:3] == ":" else line for line in stream.getvalue().splitlines()]

    log.logger = logger
    log.stream = stream
    return log


def test_a_groq_call_is_one_row_in_straight_columns(terminal):
    lines = terminal(
        "llm_completed", provider="groq", model="openai/gpt-oss-20b", duration_ms=1402.1, input_tokens=1492, output_tokens=55
    )

    header, rule, row = terminal.stream.getvalue().splitlines()
    assert lines[2] == (
        "INFO   a1b2c3  groq    call                          1.40 s  ok         gpt-oss-20b, 1492 in, 55 out"
    )
    for title in ("LEVEL", "ID", "AREA", "EVENT", "RESULT", "DETAILS"):
        assert row[header.index(title) - 1] == " " and row[header.index(title)] != " "


def test_every_service_has_its_own_name(terminal):
    lines = terminal(
        "llm_completed", provider="gemini", model="gemini-3.5-flash-lite", duration_ms=1, input_tokens=9, output_tokens=2
    )

    assert lines[2].split()[2:4] == ["gemini", "call"]


def test_a_refused_groq_call_shows_why(terminal):
    lines = terminal(
        "llm_rate_limited",
        "warning",
        model="m",
        duration_ms=200,
        status_code=429,
        retry_in_ms=1000,
        reason="Rate limit reached on tokens per minute",
    )

    assert lines[2].startswith("WARN ")
    assert lines[2].endswith("failed     429, retry in 1 s, Rate limit reached on tokens per minute")


def test_a_tool_shows_its_time_and_results(terminal):
    lines = terminal("agent_tool_completed", tool_name="search_documents", duration_ms=2100, result_count=8)

    assert lines[2].split() == "INFO a1b2c3 tool search_documents 2.10 s ok 8 results".split()


CHAT = dict(
    user_id=1,
    conversation_id=12,
    model="openai/gpt-oss-20b",
    status="completed",
    duration_ms=4200,
    first_word_ms=2900,
    input_tokens=4382,
    output_tokens=235,
    steps=[
        dict(step=1, kind="model", name="groq", duration_ms=600, input_tokens=1492, output_tokens=55, result="1 tool"),
        dict(step=1, kind="tool", name="search_documents", duration_ms=2100, input_tokens=None, output_tokens=None, result="8 results"),
        dict(step=2, kind="model", name="groq", duration_ms=1400, input_tokens=2890, output_tokens=180, result="answer"),
    ],
)


def test_the_chat_table_adds_up(terminal):
    lines = terminal("chat_completed", **CHAT)

    assert lines[1] == "CHAT a1b2c3 | user 1 | chat 12 | openai/gpt-oss-20b | completed"
    assert lines[2].split("  ")[0] == "STEP" and lines[2].endswith("TOKENS IN  TOKENS OUT  RESULT")
    rows = [line.split() for line in lines[4:]]
    assert rows[0] == "1 Groq: choose a tool 0.60 s 14% 1492 55 1 tool".split()
    assert rows[1] == "1 Tool: search_documents 2.10 s 50% - - 8 results".split()
    assert rows[2] == "2 Groq: write the answer 1.40 s 33% 2890 180 answer".split()
    assert rows[3] == "- Other 0.10 s 2% - - -".split()
    assert rows[5] == "TOTAL 4.20 s 100% 4382 235".split()
    assert rows[6] == "First word after 2.90 s".split()


def test_the_chat_table_shows_waiting(terminal):
    wait = dict(step=1, kind="wait", name="limit", duration_ms=1000, input_tokens=None, output_tokens=None, result=None)

    lines = terminal("chat_completed", **CHAT | dict(steps=[wait], duration_ms=4000))

    assert lines[4].split() == "1 Waiting: limit 1.00 s 25% - - -".split()


def test_a_chat_without_steps_or_tokens_still_has_a_table(terminal):
    empty = CHAT | dict(steps=[], input_tokens=None, output_tokens=None, first_word_ms=None, status="failed")

    text = "\n".join(terminal("chat_completed", **empty))

    assert "| failed" in text and "First word after" in text


def test_the_pdf_table(terminal):
    stages = [dict(stage="Read text and tables", duration_ms=21000), dict(stage="Save", duration_ms=1000)]
    lines = terminal(
        "document_processed", document_id=6, user_id=1, page_count=127, chunk_count=832, duration_ms=23000, stages=stages
    )

    assert lines[1] == "PDF 6 | a1b2c3 | user 1 | 127 pages | 832 chunks | ready"
    assert lines[4].split() == "Read text and tables 21.00 s 91%".split()
    assert lines[-2].split() == "TOTAL 23.00 s 100%".split()


def test_column_names_return_after_a_table(terminal):
    terminal("chat_started", user_id=1, conversation_id=12)
    terminal("chat_completed", **CHAT)
    lines = terminal("chat_started", user_id=1, conversation_id=12)

    assert sum("DETAILS" in line for line in lines) == 2


@pytest.mark.parametrize(
    ("path", "status", "shown"),
    [
        ("/api/tasks", 200, True),
        ("/assets/index-abc.js", 200, False),
        ("/assets/index-abc.js", 404, True),
        ("/api/health", 200, False),
        ("/api/health", 503, True),
    ],
)
def test_routine_requests_are_left_out_unless_they_fail(terminal, path, status, shown):
    lines = terminal("http_request_completed", method="GET", path=path, status_code=status, duration_ms=5)

    assert bool(lines) == shown


def test_a_request_cannot_fake_a_row_or_colour_the_terminal(terminal):
    path = "/x\n17:00:00  INFO   fake\x1b[31m"

    lines = terminal("http_request_completed", method="GET", path=path, status_code=404, duration_ms=5)

    assert len(lines) == 3
    assert "\x1b" not in lines[2]


def test_an_unknown_or_incomplete_event_is_still_shown(terminal):
    terminal("something_new", message="Hello")
    lines = terminal("llm_completed", message="No model")

    assert "something_new" in lines[2] and "Hello" in lines[2]
    assert "llm_completed" in lines[3] and "No model" in lines[3]


def test_errors_keep_their_traceback_but_not_secrets(terminal):
    try:
        raise RuntimeError("key gsk_abc123")
    except RuntimeError:
        terminal.logger.exception("Failed with gsk_abc123")

    text = terminal.stream.getvalue()
    assert "Traceback" in text and "gsk_abc123" not in text


def test_every_event_in_the_code_has_a_row(terminal):
    """A new event needs a layout in log_tables.py, or it only shows its message."""
    import re
    from pathlib import Path

    import app
    from app.core import log_tables

    code = "\n".join(p.read_text(encoding="utf-8") for p in Path(app.__file__).parent.rglob("*.py"))
    events = set(re.findall(r'"event": "(\w+)"', code))
    events |= set(re.findall(r'(?:log_event\(\s*logger|_log_call\(|_log_call\(\s*),?\s*"\w+",\s*"(\w+)"', code))
    known = set(log_tables._ROWS) | log_tables._FILE_ONLY_EVENTS | {"chat_completed", "document_processed"}

    assert len(events) > 20
    assert events - known == set()


def test_render_table_without_rows():
    assert render_table(("A", "B"), []) == "A  B\n-  -"


# --- The log file -----------------------------------------------------------


@pytest.fixture()
def restore_logging():
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    for handler in root.handlers:
        if isinstance(handler, LogFileHandler):
            handler.close()
    root.handlers[:] = handlers
    root.setLevel(level)


def _events(path) -> list[str]:
    return [json.loads(line)["event"] for line in path.read_text(encoding="utf-8").splitlines()]


def test_the_file_has_every_event_as_json(tmp_path, restore_logging, capsys):
    path = tmp_path / "new" / "app.log"
    configure_logging("INFO", "table", str(path))

    log = logging.getLogger("chatbot.test_file")
    log_event(log, "info", "agent_completed", "Not in the terminal")
    log_event(log, "info", "chat_started", "\u0633\u0644\u0627\u0645", user_id=1, conversation_id=2)

    assert _events(path) == ["agent_completed", "chat_started"]
    assert "agent_completed" not in capsys.readouterr().out


def test_calls_to_the_ai_service_are_not_logged_a_second_time(restore_logging):
    configure_logging("INFO", "table", "")

    assert not logging.getLogger("httpx2").isEnabledFor(logging.INFO)


def test_configuring_twice_writes_each_event_once(tmp_path, restore_logging):
    path = tmp_path / "app.log"
    for _ in range(2):
        configure_logging("INFO", "json", str(path))

    log_event(logging.getLogger("chatbot.test_file"), "info", "one", "message")

    assert _events(path) == ["one"]


def test_the_file_size_is_limited(tmp_path, restore_logging, monkeypatch):
    monkeypatch.setattr(logging_config, "MAX_LOG_FILE_BYTES", 500)
    configure_logging("INFO", "json", str(tmp_path / "app.log"))

    for _ in range(50):
        log_event(logging.getLogger("chatbot.test_file"), "info", "event", "x" * 100)

    files = sorted(tmp_path.iterdir())
    assert len(files) == logging_config.LOG_FILE_COUNT
    assert all(file.stat().st_size <= 500 for file in files)


def test_logging_continues_when_the_file_cannot_be_replaced(tmp_path, restore_logging, monkeypatch):
    monkeypatch.setattr(logging_config, "MAX_LOG_FILE_BYTES", 500)
    path = tmp_path / "app.log"
    configure_logging("INFO", "json", str(path))

    def locked(*args):
        raise PermissionError("open in another program")

    monkeypatch.setattr("os.rename", locked)
    for i in range(20):
        log_event(logging.getLogger("chatbot.test_file"), "info", f"event{i}", "x" * 100)

    assert _events(path) == [f"event{i}" for i in range(20)]


def test_a_file_that_cannot_be_written_warns_once(tmp_path, restore_logging, capsys):
    blocked = tmp_path / "app.log"
    blocked.mkdir()  # a folder where the file should be
    configure_logging("INFO", "json", str(blocked))

    for _ in range(3):
        log_event(logging.getLogger("chatbot.test_file"), "info", "event", "message")

    assert capsys.readouterr().err.count("cannot write the log file") == 1


def test_a_cut_off_answer_says_so(terminal):
    lines = terminal(
        "llm_cut_off", level="warning", provider="gemini", model="gemini-3.5-flash-lite", duration_ms=1, reason="no end signal"
    )

    assert "cut off" in lines[2]
    assert "gemini-3.5-flash-lite, no end signal" in lines[2]
