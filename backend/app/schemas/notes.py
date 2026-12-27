"""Note request and response shapes."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class NoteCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    tags: str = Field(default="", max_length=300)

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Note title cannot be empty.")
        return cleaned


class NoteUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=20000)
    tags: str | None = Field(default=None, max_length=300)


class NoteOut(BaseModel):
    id: int
    title: str
    body: str
    tags: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NoteSearchHitOut(NoteOut):
    score: float


class BulkDeleteNotesRequest(BaseModel):
    note_ids: list[int] = Field(..., min_length=1, max_length=1000)
