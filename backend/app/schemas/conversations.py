"""Conversation request and response shapes."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    metadata_json: str = "{}"
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetailOut(ConversationOut):
    summary: str = ""
    messages: list[MessageOut] = []


class ConversationRenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Title cannot be empty.")
        return cleaned
