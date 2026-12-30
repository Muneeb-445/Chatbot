"""The summary of the log files."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from scripts.log_report import build_report, daily_tokens, read_events

NOW = datetime.now(timezone.utc)


def _line(event, minutes_ago=1, **fields) -> str:
    stamp = (NOW - timedelta(minutes=minutes_ago)).isoformat()
    return json.dumps({"timestamp": stamp, "event": event, **fields})


@pytest.fixture()
def report(tmp_path):
    def run(*lines, older=()) -> list[list[str]]:
        log = tmp_path / "app.log"
        log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if older:
            (tmp_path / "app.log.1").write_text("\n".join(older) + "\n", encoding="utf-8")
        text = build_report(read_events(log, NOW - timedelta(hours=24)), 24)
        return [line.split() for line in text.splitlines()]

    return run


def _call(ms, tokens_in, tokens_out, **fields):
    return _line(
        "llm_completed", model="m", duration_ms=ms, input_tokens=tokens_in, output_tokens=tokens_out, **fields
    )


def test_times_tokens_and_errors_are_added_up(report):
    rows = report(
        _call(1000, 100, 10),
        _call(3000, 200, 20),
        _line("llm_rate_limited", status_code=429, error_kind="requests per day"),
        _line("agent_tool_completed", tool_name="search_documents", duration_ms=2000),
        _line("agent_tool_failed", tool_name="search_documents", duration_ms=1),
        _line("chat_completed", status="completed", duration_ms=5000, first_word_ms=4000),
        _line("chat_completed", status="failed", duration_ms=100, first_word_ms=None),
    )

    assert "Groq calls 3 2.00 s 3.00 s 1".split() in rows
    assert "Tool: search_documents 2 2.00 s 2.00 s 1".split() in rows
    assert "Whole answer 2 5.00 s 5.00 s 1".split() in rows
    assert "First word 1 4.00 s 4.00 s -".split() in rows
    assert "m 2 300 30".split() in rows
    assert "Groq 429 requests per day 1".split() in rows


def test_every_service_has_its_own_rows(report):
    rows = report(
        _call(1000, 1, 1, provider="groq"),
        _call(3000, 1, 1, provider="gemini"),
        _line("llm_rate_limited", provider="gemini", status_code=429, error_kind="requests per minute", retry_in_ms=9000),
    )

    assert "Groq calls 1 1.00 s 1.00 s 0".split() in rows
    assert "Gemini calls 2 3.00 s 3.00 s 1".split() in rows
    assert "Waiting for Gemini 1 9.00 s 9.00 s -".split() in rows
    assert "Gemini 429 requests per minute 1".split() in rows


def test_older_files_count_but_old_events_do_not(report):
    rows = report(_call(1000, 1, 1), older=[_call(1000, 1, 1), _call(9000, 1, 1, minutes_ago=60 * 25)])

    assert "Groq calls 2 1.00 s 1.00 s 0".split() in rows


def test_damaged_lines_are_skipped(report):
    rows = report("not json", "[1, 2]", "null", '{"event": "x"}', '{"timestamp": "yesterday"}', _call(1000, 1, 1))

    assert "Groq calls 1 1.00 s 1.00 s 0".split() in rows


def test_nothing_to_report(report):
    assert report(_line("http_request_completed")) == ["No chats in the last 24 hours.".split()]


@pytest.mark.parametrize(
    ("limit", "row"), [(1000, "m 330 1,000 670 67%"), (300, "m 330 300 0 0%")]
)
def test_the_daily_estimate_counts_one_model(limit, row):
    events = [
        json.loads(line)
        for line in (
            _call(1, 100, 10),
            _call(1, 200, 20),
            _call(1, None, None),
            _line("llm_completed", model="other", input_tokens=500, output_tokens=50),
        )
    ]

    assert row.split() in [line.split() for line in daily_tokens(events, ["m"], limit).splitlines()]
