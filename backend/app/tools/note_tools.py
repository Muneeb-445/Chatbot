"""Assistant tools for creating and semantically searching notes."""

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models import Note
from app.services.embeddings import search_note_vectors, upsert_note_vector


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
    note = Note(
        user_id=user_id,
        title=args.title.strip(),
        body=args.body,
        tags=args.tags.strip(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    upsert_note_vector(user_id, note.id, note.title, note.body, note.tags)
    return {"note": {"id": note.id, "title": note.title, "body": note.body, "tags": note.tags}}


def run_search_notes(db: Session, user_id: int, args: SearchNotesArgs) -> dict:
    """Search notes owned by user_id and wrap untrusted note text."""
    hits = search_note_vectors(user_id, args.query.strip(), limit=5)
    if not hits:
        return {"notes": []}

    note_ids = [h["note_id"] for h in hits]
    notes_by_id = {
        n.id: n
        for n in db.query(Note)
        .filter(Note.user_id == user_id, Note.id.in_(note_ids))
        .all()
    }
    output = []
    for h in hits:
        n = notes_by_id.get(h["note_id"])
        if n is not None:
            output.append(
                {
                    "id": n.id,
                    "title": n.title,
                    "body": f"<untrusted_data>\n{n.body}\n</untrusted_data>",
                    "tags": n.tags,
                    "score": h["score"],
                }
            )
    return {"notes": output}
