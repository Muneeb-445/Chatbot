"""Assistant tools for long-term user memories."""

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models import Memory
from app.routers.memories import contains_sensitive_secret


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
    text = args.content.strip()
    if contains_sensitive_secret(text):
        return {
            "error": "Cannot save passwords, card numbers, or API keys in memory for security reasons."
        }
    mem = Memory(user_id=user_id, content=text)
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return {"memory": {"id": mem.id, "content": mem.content}}


def run_list_memories(db: Session, user_id: int, _args: ListMemoriesArgs) -> dict:
    """Return all memories for the user."""
    rows = (
        db.query(Memory)
        .filter(Memory.user_id == user_id)
        .order_by(Memory.id.desc())
        .all()
    )
    return {"memories": [{"id": r.id, "content": r.content} for r in rows]}


def run_delete_memory(db: Session, user_id: int, args: DeleteMemoryArgs) -> dict:
    """Delete a memory owned by the user."""
    row = db.query(Memory).filter(Memory.id == args.memory_id, Memory.user_id == user_id).first()
    if row is None:
        return {"error": f"Memory {args.memory_id} not found."}
    db.delete(row)
    db.commit()
    return {"deleted_id": args.memory_id}
