"""Streaming chat endpoint (Server-Sent Events)."""

import json
from typing import Iterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import User
from app.schemas.chat import ChatRequest
from app.services import chat as chat_service

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _sse_event(event_type: str, data: dict) -> str:
    """Format a Server-Sent Event frame."""
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


@router.post("")
def chat_stream(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stream an assistant reply via SSE, persisting conversation history and using memories."""
    if payload.retry:
        turn = chat_service.start_retry(
            db, current_user, payload.conversation_id, model_id=payload.model
        )
    else:
        turn = chat_service.start_turn(
            db,
            current_user,
            payload.message,
            payload.conversation_id,
            model_id=payload.model,
        )

    def event_generator() -> Iterator[str]:
        for event_name, data in chat_service.stream_reply(turn):
            yield _sse_event(event_name, data)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
