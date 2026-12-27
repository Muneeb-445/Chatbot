"""Task request and response shapes."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class TaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Task title cannot be empty.")
        return cleaned


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    due_date: date | None = None
    status: str | None = Field(default=None, pattern="^(open|done)$")


class TaskOut(BaseModel):
    id: int
    title: str
    description: str
    due_date: date | None
    status: str
    source: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BulkDeleteTasksRequest(BaseModel):
    task_ids: list[int] = Field(..., min_length=1, max_length=1000)
