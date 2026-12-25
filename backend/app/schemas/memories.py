"""Memory request and response shapes."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class MemoryCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)

    @field_validator("content")
    @classmethod
    def strip_content(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Memory cannot be empty.")
        return cleaned


class MemoryOut(BaseModel):
    id: int
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}
