"""Chat request shape."""

from typing import Self

from pydantic import BaseModel, Field, model_validator


class ChatRequest(BaseModel):
    conversation_id: int | None = None
    message: str = Field("", max_length=8000)
    # Answer the last question of the conversation again, without a message
    retry: bool = False
    # Which model answers this question. Without it: the model that the user has saved
    model: str | None = Field(None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def check_message(self) -> Self:
        self.message = self.message.strip()
        if self.retry:
            if self.message or self.conversation_id is None:
                raise ValueError("A retry needs a conversation and no message.")
        elif not self.message:
            raise ValueError("Message cannot be empty.")
        return self
