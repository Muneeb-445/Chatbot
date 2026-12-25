"""Assistant tools for creating and semantically searching notes."""

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.services import notes as note_service


class CreateNoteArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    tags: str = Field(default="", max_length=300)


class SearchNotesArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)


NOTE_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "create_note",
            "description": "Create a new note for the user.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short title for the note."},
                    "body": {"type": "string", "description": "Content of the note."},
                    "tags": {"type": "string", "description": "Optional comma-separated tags."},
                },
                "required": ["title", "body"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_notes",
            "description": "Search the user's saved notes by meaning.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Natural language search query."}
                },
                "required": ["query"],
            },
        },
    },
]


def run_create_note(db: Session, user_id: int, args: CreateNoteArgs) -> dict:
    """Create a note for user_id and index it for semantic search."""
    note = note_service.create_note(
        db, user_id, title=args.title, body=args.body, tags=args.tags
    )
    return {"note": {"id": note.id, "title": note.title, "body": note.body, "tags": note.tags}}


def run_search_notes(db: Session, user_id: int, args: SearchNotesArgs) -> dict:
    """Search notes owned by user_id and wrap untrusted note text."""
    return {
        "notes": [
            {
                "id": note.id,
                "title": note.title,
                "body": f"<untrusted_data>\n{note.body}\n</untrusted_data>",
                "tags": note.tags,
                "score": score,
            }
            for note, score in note_service.search_notes(db, user_id, args.query, limit=5)
        ]
    }
