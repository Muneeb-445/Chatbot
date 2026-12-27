"""Summarize the log files: how long things take, tokens used, and Groq errors.

Run from backend/:
    python -m scripts.log_report --hours 24
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

from app.core.config import get_settings
from app.core.log_tables import render_table, seconds
from app.core.logging_config import LOG_FILE_COUNT

GROQ_FAILURES = {
    "llm_rate_limited",
    "llm_api_error",
    "llm_connection_failed",
    "llm_authentication_failed",
    "llm_fallback_failed",
    "llm_unexpected_error",
}


def read_events(log_file: Path, since: datetime) -> Iterator[dict[str, Any]]:
    """Yield the events since a time from all log files, skipping damaged lines."""
    for number in range(LOG_FILE_COUNT - 1, -1, -1):
        path = Path(f"{log_file}.{number}") if number else log_file
        if not path.exists():
            continue
        with path.open(encoding="utf-8", errors="replace") as lines:
            for line in lines:
                try:
                    event = json.loads(line)
                    if datetime.fromisoformat(event["timestamp"]) >= since:
                        yield event
                except (ValueError, KeyError, TypeError):
                    continue


def _timing_row(name: str, times: list[float], failed: int | None) -> tuple:
    average = sum(times) / len(times) if times else None
    return (
        name,
        len(times) + (failed or 0),
        seconds(average),
        seconds(max(times, default=None)),
        failed,
    )


def build_report(events: Iterator[dict[str, Any]], hours: float) -> str:
    groq_times: list[float] = []
    first_words: list[float] = []
    waits: list[float] = []
    chat_times: list[float] = []
    tool_times: dict[str, list[float]] = {}
    tool_failures: Counter[str] = Counter()
    chat_failures = 0
    errors: Counter[tuple[str, str]] = Counter()
    models: dict[str, list[int]] = {}  # calls, tokens in, tokens out

    for event in events:
        name = event.get("event")
        duration = event.get("duration_ms") or 0
        if name == "llm_completed":
            groq_times.append(duration)
            totals = models.setdefault(str(event.get("model")), [0, 0, 0])
            totals[0] += 1
            totals[1] += event.get("input_tokens") or 0
            totals[2] += event.get("output_tokens") or 0
        elif name in GROQ_FAILURES:
            if event.get("retry_in_ms"):
                waits.append(event["retry_in_ms"])
            errors[str(event.get("status_code") or "-"), str(event.get("error_kind") or "other")] += 1
        elif name in ("agent_tool_completed", "agent_tool_failed"):
            tool = str(event.get("tool_name"))
            times = tool_times.setdefault(tool, [])
            if name == "agent_tool_completed":
                times.append(duration)
            else:
                tool_failures[tool] += 1
        elif name == "chat_completed":
            if event.get("status") == "failed":
                chat_failures += 1
            else:
                chat_times.append(duration)
            if event.get("first_word_ms") is not None:
                first_words.append(event["first_word_ms"])

    if not (groq_times or errors or tool_times or chat_times or chat_failures):
        return f"No chats in the last {hours:g} hours."

    timing = [
        _timing_row("Whole answer", chat_times, chat_failures),
        _timing_row("First word", first_words, None),
        _timing_row("Groq calls", groq_times, sum(errors.values())),
        _timing_row("Waiting for Groq", waits, None),
    ]
    timing += [
        _timing_row(f"Tool: {tool}", times, tool_failures[tool])
        for tool, times in sorted(tool_times.items(), key=lambda item: -sum(item[1]))
    ]
    sections = [
        render_table(
            (f"LAST {hours:g} HOURS", "COUNT", "AVERAGE", "SLOWEST", "FAILED"), timing, right=(1, 2, 3, 4)
        )
    ]
    if models:
        rows = [(model, *totals) for model, totals in sorted(models.items(), key=lambda m: -m[1][1])]
        sections.append(
            render_table(("TOKENS BY MODEL", "CALLS", "IN", "OUT"), rows, right=(1, 2, 3))
        )
    if errors:
        rows = [(status, kind, count) for (status, kind), count in errors.most_common()]
        sections.append(render_table(("GROQ ERRORS", "REASON", "COUNT"), rows, right=(2,)))
    return "\n\n".join(sections)


def daily_tokens(events: Iterable[dict[str, Any]], model: str, limit: int) -> str:
    """Estimate what is left of Groq's daily token limit, from the last 24 hours of events."""
    used = sum(
        (event.get("input_tokens") or 0) + (event.get("output_tokens") or 0)
        for event in events
        if event.get("event") == "llm_completed" and event.get("model") == model
    )
    left = max(0, limit - used)
    row = (model, f"{used:,}", f"{limit:,}", f"{left:,}", f"{100 * left / limit:.0f}%")
    table = render_table(
        ("DAILY TOKENS (ESTIMATE)", "USED", "LIMIT", "LEFT", "LEFT %"), [row], right=(1, 2, 3, 4)
    )
    return f"{table}\nCounts only the last 24 hours in this app's log. Other use of the Groq account is missing."


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize the log files.")
    parser.add_argument("--hours", type=float, default=24, help="how far to look back (default: 24)")
    hours = parser.parse_args().hours

    settings = get_settings()
    log_file = settings.LOG_FILE
    if not log_file or not Path(log_file).exists():
        print(f"No log file found{f': {log_file}' if log_file else '. LOG_FILE is empty in .env'}")
        return 1
    now = datetime.now(timezone.utc)
    print(build_report(read_events(Path(log_file), now - timedelta(hours=hours)), hours))
    last_day = read_events(Path(log_file), now - timedelta(hours=24))
    print("\n" + daily_tokens(last_day, settings.GROQ_MODEL, settings.GROQ_DAILY_TOKENS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
