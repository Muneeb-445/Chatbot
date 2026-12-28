"""Assistant tools for creating, listing, searching, updating, and deleting notes.

Every tool description is sent to the LLM with every call, so list, update and delete have
one tool each, for one note or many.
"""

from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidInputError, NotFoundError
from app.db.models import Note
from app.services import notes as note_service

MAX_LISTED = 100
MAX_READ_CHARS = 12000  # about 3,000 tokens of note text in one tool result
MAX_TITLES_IN_QUESTION = 10


class CreateNoteArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    tags: str = Field(default="", max_length=300)


class CreateNotesArgs(BaseModel):
    notes: list[CreateNoteArgs] = Field(..., min_length=1, max_length=20)


class SearchNotesArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)


class ListNotesArgs(BaseModel):
    note_ids: list[int] = Field(default_factory=list, max_length=20)


class NoteChange(BaseModel):
    note_id: int = Field(..., ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=20000)
    append_text: str | None = Field(default=None, max_length=20000)
    tags: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def has_a_change(self) -> "NoteChange":
        if all(v is None for v in (self.title, self.body, self.append_text, self.tags)):
            raise ValueError("Give at least one field to change.")
        return self


class UpdateNotesArgs(BaseModel):
    updates: list[NoteChange] = Field(..., min_length=1, max_length=50)


class DeleteNotesArgs(BaseModel):
    note_ids: list[int] = Field(default_factory=list, max_length=1000)
    delete_all: bool = False


NOTE_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "create_note",
            "description": "Create one note for the user.",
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
            "name": "create_notes",
            "description": "Create several notes in one call. Use for two or more notes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "notes": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 20,
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "body": {"type": "string"},
                                "tags": {"type": "string"},
                            },
                            "required": ["title", "body"],
                        },
                    }
                },
                "required": ["notes"],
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
    {
        "type": "function",
        "function": {
            "name": "list_notes",
            "description": (
                "List the ID, title and tags of all notes. "
                "Pass note_ids to read the full text of those notes instead."
            ),
            "parameters": {
                "type": "object",
                "properties": {"note_ids": {"type": "array", "items": {"type": "integer"}}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_notes",
            "description": "Change one or more notes in one call. Fields that are left out stay the same.",
            "parameters": {
                "type": "object",
                "properties": {
                    "updates": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "note_id": {"type": "integer"},
                                "title": {"type": "string"},
                                "body": {
                                    "type": "string",
                                    "description": "Replaces the whole text. Read the note first.",
                                },
                                "append_text": {
                                    "type": "string",
                                    "description": "Added below the existing text.",
                                },
                                "tags": {"type": "string", "description": "Replaces all tags."},
                            },
                            "required": ["note_id"],
                        },
                    }
                },
                "required": ["updates"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_notes",
            "description": "Show a Confirm button that deletes one, several, or all notes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "note_ids": {"type": "array", "items": {"type": "integer"}},
                    "delete_all": {"type": "boolean"},
                },
            },
        },
    },
]


def _untrusted(text: str) -> str:
    return f"<untrusted_data>\n{text}\n</untrusted_data>"


def run_create_note(db: Session, user_id: int, args: CreateNoteArgs) -> dict:
    """Create a note for user_id and index it for semantic search."""
    note = note_service.create_note(
        db, user_id, title=args.title, body=args.body, tags=args.tags
    )
    return {"note": {"id": note.id, "title": note.title, "body": note.body, "tags": note.tags}}


def run_create_notes(db: Session, user_id: int, args: CreateNotesArgs) -> dict:
    """Create several notes at once. The bodies are left out of the result to save tokens."""
    created = note_service.create_notes(db, user_id, [item.model_dump() for item in args.notes])
    return {"created_notes": [{"id": note.id, "title": note.title} for note in created]}


def run_search_notes(db: Session, user_id: int, args: SearchNotesArgs) -> dict:
    """Search notes owned by user_id and wrap untrusted note text."""
    return {
        "notes": [
            {
                "id": note.id,
                "title": note.title,
                "body": _untrusted(note.body),
                "tags": note.tags,
                "score": score,
            }
            for note, score in note_service.search_notes(db, user_id, args.query, limit=5)
        ]
    }


def run_list_notes(db: Session, user_id: int, args: ListNotesArgs) -> dict:
    """List all notes without their text, or read the given notes."""
    if not args.note_ids:
        notes = note_service.list_notes(db, user_id)
        return {
            "notes": [{"id": n.id, "title": n.title, "tags": n.tags} for n in notes[:MAX_LISTED]],
            "total_count": len(notes),
        }
    try:
        notes = note_service.find_notes(db, user_id, args.note_ids)
    except NotFoundError as exc:
        return {"error": exc.message}
    return {"notes": _read(notes)}


def _read(notes: list[Note]) -> list[dict]:
    """Return whole texts only. After reading half a note, the LLM could overwrite the rest."""
    result = []
    space = MAX_READ_CHARS
    for note in notes:
        item = {"id": note.id, "title": note.title, "tags": note.tags}
        if len(note.body) <= space:
            space -= len(note.body)
            item["body"] = _untrusted(note.body)
        elif len(note.body) <= MAX_READ_CHARS:
            item["not_read"] = "Too much text at once. Read this note in another call."
        else:
            item["not_read"] = "Too long to read in chat. The user can open it on the Notes page."
        result.append(item)
    return result


def run_update_notes(db: Session, user_id: int, args: UpdateNotesArgs) -> dict:
    """Update one or more notes in one transaction."""
    changes = {item.note_id: item.model_dump(exclude={"note_id"}) for item in args.updates}
    if len(changes) < len(args.updates):
        return {"error": "Each note can appear only once in updates. Nothing was changed."}
    try:
        replaced = [note_id for note_id, change in changes.items() if change["body"] is not None]
        for note in note_service.find_notes(db, user_id, replaced):
            if len(note.body) > MAX_READ_CHARS:
                return {
                    "error": f"Note {note.id} is too long to rewrite in chat. Use append_text, or "
                    "ask the user to edit it on the Notes page. Nothing was changed."
                }
        updated = note_service.update_notes(db, user_id, changes)
    except (NotFoundError, InvalidInputError) as exc:
        return {"error": f"{exc.message} Nothing was changed."}
    return {"updated_notes": [{"id": n.id, "title": n.title, "tags": n.tags} for n in updated]}


def run_delete_notes(db: Session, user_id: int, args: DeleteNotesArgs) -> dict:
    """Return a needs_confirmation response instead of deleting immediately."""
    if not args.note_ids and not args.delete_all:
        return {"error": "Provide note_ids or set delete_all=true."}
    try:
        if args.note_ids:
            notes = note_service.find_notes(db, user_id, args.note_ids)
        else:
            notes = note_service.list_notes(db, user_id)
    except NotFoundError as exc:
        return {"error": exc.message}
    if not notes:
        return {"error": "There are no notes to delete."}

    titles = ", ".join(f'"{note.title}"' for note in notes[:MAX_TITLES_IN_QUESTION])
    if len(notes) > MAX_TITLES_IN_QUESTION:
        titles += f" and {len(notes) - MAX_TITLES_IN_QUESTION} more"
    count = "1 note" if len(notes) == 1 else f"{len(notes)} notes"
    return {
        "needs_confirmation": True,
        "action": "delete_notes",
        "target_ids": [note.id for note in notes],
        "titles": [note.title for note in notes[:MAX_TITLES_IN_QUESTION]],
        "message": f"Confirm deleting {count}: {titles}?",
    }
