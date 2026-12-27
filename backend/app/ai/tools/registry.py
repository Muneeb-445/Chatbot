"""Central tool registry that validates arguments with Pydantic and executes tools."""

from __future__ import annotations

import json
from typing import Any, Callable

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.ai.tools.document_tools import (
    DOCUMENT_TOOL_SCHEMAS,
    SearchDocumentsArgs,
    SummarizeDocumentArgs,
    run_search_documents,
    run_summarize_document,
)
from app.ai.tools.memory_tools import (
    MEMORY_TOOL_SCHEMAS,
    DeleteMemoryArgs,
    ListMemoriesArgs,
    SaveMemoryArgs,
    run_delete_memory,
    run_list_memories,
    run_save_memory,
)
from app.ai.tools.note_tools import (
    NOTE_TOOL_SCHEMAS,
    CreateNoteArgs,
    CreateNotesArgs,
    DeleteNotesArgs,
    ListNotesArgs,
    SearchNotesArgs,
    UpdateNotesArgs,
    run_create_note,
    run_create_notes,
    run_delete_notes,
    run_list_notes,
    run_search_notes,
    run_update_notes,
)
from app.ai.tools.task_tools import (
    TASK_TOOL_SCHEMAS,
    CompleteTaskArgs,
    CreateTaskArgs,
    CreateTasksArgs,
    DeleteTaskArgs,
    DeleteTasksArgs,
    ListTasksArgs,
    UpdateTaskArgs,
    UpdateTasksArgs,
    run_complete_task,
    run_create_task,
    run_create_tasks,
    run_delete_task,
    run_delete_tasks,
    run_list_tasks,
    run_update_task,
    run_update_tasks,
)

ToolEntry = tuple[type[BaseModel], Callable[[Session, int, Any], dict]]

_REGISTRY: dict[str, ToolEntry] = {
    "save_memory": (SaveMemoryArgs, run_save_memory),
    "list_memories": (ListMemoriesArgs, run_list_memories),
    "delete_memory": (DeleteMemoryArgs, run_delete_memory),
    "create_note": (CreateNoteArgs, run_create_note),
    "create_notes": (CreateNotesArgs, run_create_notes),
    "search_notes": (SearchNotesArgs, run_search_notes),
    "list_notes": (ListNotesArgs, run_list_notes),
    "update_notes": (UpdateNotesArgs, run_update_notes),
    "delete_notes": (DeleteNotesArgs, run_delete_notes),
    "search_documents": (SearchDocumentsArgs, run_search_documents),
    "summarize_document": (SummarizeDocumentArgs, run_summarize_document),
    "create_task": (CreateTaskArgs, run_create_task),
    "create_tasks": (CreateTasksArgs, run_create_tasks),
    "list_tasks": (ListTasksArgs, run_list_tasks),
    "update_task": (UpdateTaskArgs, run_update_task),
    "update_tasks": (UpdateTasksArgs, run_update_tasks),
    "complete_task": (CompleteTaskArgs, run_complete_task),
    "delete_task": (DeleteTaskArgs, run_delete_task),
    "delete_tasks": (DeleteTasksArgs, run_delete_tasks),
}


def get_tool_schemas() -> list[dict[str, Any]]:
    """Return all registered OpenAI/Groq tool definitions."""
    return (
        list(MEMORY_TOOL_SCHEMAS)
        + list(NOTE_TOOL_SCHEMAS)
        + list(DOCUMENT_TOOL_SCHEMAS)
        + list(TASK_TOOL_SCHEMAS)
    )


def execute_tool(db: Session, user_id: int, name: str, raw_arguments: str) -> dict[str, Any]:
    """Validate JSON arguments with Pydantic and execute the requested tool for user_id."""
    if name not in _REGISTRY:
        return {"error": f"Unknown tool '{name}'."}

    schema_cls, handler = _REGISTRY[name]
    try:
        parsed = json.loads(raw_arguments) if raw_arguments else {}
        if not isinstance(parsed, dict):
            return {"error": "Tool arguments must be a JSON object."}
        validated = schema_cls.model_validate(parsed)
    except (json.JSONDecodeError, ValidationError) as exc:
        return {"error": f"Invalid arguments for {name}: {exc}"}

    return handler(db, user_id, validated)
