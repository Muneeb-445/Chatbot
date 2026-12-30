"""Dates that the assistant passes on in the user's words."""

from datetime import date

import pytest

from app.ai.tools.registry import get_tool_schemas
from app.services.tasks import resolve_due_date

MONDAY = date(2026, 12, 28)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("today", date(2026, 12, 28)),
        ("Tomorrow", date(2026, 12, 29)),
        ("day after tomorrow", date(2026, 12, 30)),
        ("friday", date(2027, 1, 1)),
        ("next Friday", date(2027, 1, 1)),
        ("monday", date(2027, 1, 4)),
        ("in 10 days", date(2027, 1, 7)),
        ("in a week", date(2027, 1, 4)),
        ("in 2 weeks", date(2027, 1, 11)),
        ("2027-02-03", date(2027, 2, 3)),
        ("2027-02-31", None),
        ("someday", None),
        (None, None),
    ],
)
def test_due_dates(text, expected):
    assert resolve_due_date(text, today=MONDAY) == expected


def test_every_task_tool_leaves_weekdays_to_the_server():
    """Models often calculate them wrongly."""
    fields = [
        found
        for schema in get_tool_schemas()
        for found in _due_date_fields(schema["function"]["parameters"])
    ]

    assert len(fields) == 4
    assert all("never calculate" in field["description"] for field in fields)


def _due_date_fields(schema: dict):
    properties = schema.get("properties", {})
    if "due_date" in properties:
        yield properties["due_date"]
    for field in properties.values():
        yield from _due_date_fields(field.get("items", field))
