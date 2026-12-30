"""The list of tools that only read."""

from app.ai import agent
from app.ai.tools.registry import get_tool_schemas


def test_every_tool_is_sorted_into_reading_or_changing():
    """A new tool that changes something must not be called again after an error."""
    names = {schema["function"]["name"] for schema in get_tool_schemas()}
    changing = {name for name in names if name.startswith(("save_", "create_", "update_", "complete_", "delete_"))}

    assert agent._READING_TOOLS == names - changing
