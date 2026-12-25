"""Assistant tools for long-term user memories."""

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidInputError, NotFoundError
from app.services import memories as memory_service


class SaveMemoryArgs(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)


class ListMemoriesArgs(BaseModel):
    pass


class DeleteMemoryArgs(BaseModel):
    memory_id: int = Field(..., ge=1)


MEMORY_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "save_memory",
            "description": "Save a helpful long-term fact or preference about the user. Never save passwords, card numbers, or secrets.",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "The fact or preference to remember."}
                },
                "required": ["content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_memories",
            "description": "List all saved long-term memories for the user.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_memory",
            "description": "Delete a saved memory by its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "memory_id": {"type": "integer", "description": "ID of the memory to delete."}
                },
                "required": ["memory_id"],
            },
        },
    },
]


def run_save_memory(db: Session, user_id: int, args: SaveMemoryArgs) -> dict:
    """Save a memory if it does not contain sensitive secrets."""
    try:
        mem = memory_service.create_memory(db, user_id, args.content)
    except InvalidInputError:
        return {
            "error": "Cannot save passwords, card numbers, or API keys in memory for security reasons."
        }
    return {"memory": {"id": mem.id, "content": mem.content}}


def run_list_memories(db: Session, user_id: int, _args: ListMemoriesArgs) -> dict:
    """Return all memories for the user."""
    rows = memory_service.list_memories(db, user_id)
    return {"memories": [{"id": r.id, "content": r.content} for r in rows]}


def run_delete_memory(db: Session, user_id: int, args: DeleteMemoryArgs) -> dict:
    """Delete a memory owned by the user."""
    try:
        memory_service.delete_memory(db, user_id, args.memory_id)
    except NotFoundError:
        return {"error": f"Memory {args.memory_id} not found."}
    return {"deleted_id": args.memory_id}
