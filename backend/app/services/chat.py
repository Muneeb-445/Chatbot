"""Chat orchestration: conversation history, context building, and reply persistence."""

import json
import logging
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.ai.agent import run_agent_stream
from app.ai.llm.base import BaseLLM
from app.ai.llm.factory import get_llm
from app.ai.prompts import build_system_prompt
from app.ai.trace import ChatTrace, elapsed_ms
from app.core.exceptions import ConfigurationError, InvalidInputError, RateLimitedError
from app.core.logging_config import clear_log_context, log_event, set_log_context
from app.core.rate_limit import chat_rate_limiter
from app.db import session as db_session
from app.db.base import utcnow
from app.db.models import Conversation, Message, User
from app.repositories import conversations as conversation_repo
from app.repositories import memories as memory_repo
from app.services import models as model_service
from app.services.conversations import get_conversation

logger = logging.getLogger("chatbot.chat")

RECENT_MESSAGE_LIMIT = 12


@dataclass
class ChatTurn:
    """Everything needed to stream one reply after the request's session is closed."""

    llm: BaseLLM
    user_id: int
    conversation_id: int
    conversation_title: str
    messages: list[dict[str, Any]]
    started: float
    trace: ChatTrace = field(default_factory=ChatTrace)


def _make_title(first_message: str) -> str:
    """Auto-generate a short conversation title from the first paragraph of the first message."""
    cleaned = " ".join(first_message.strip().split("\n\n")[0].split())
    if len(cleaned) <= 48:
        return cleaned or "New conversation"
    return cleaned[:48].rsplit(" ", 1)[0] + "..."


def _summarize_older_messages(older: list[Message]) -> str:
    """Create a concise running summary of older messages to keep context bounded."""
    snippets = []
    for m in older[-10:]:
        role_label = "User" if m.role == "user" else "Assistant"
        text = " ".join(m.content.split())
        if len(text) > 100:
            text = text[:100].rsplit(" ", 1)[0] + "..."
        snippets.append(f"{role_label}: {text}")
    return " | ".join(snippets)


def start_turn(
    db: Session,
    user: User,
    message: str,
    conversation_id: int | None = None,
    model_id: str | None = None,
) -> ChatTurn:
    """Save the user's message and prepare the LLM context for the reply."""
    started = time.perf_counter()
    user_id = user.id
    llm = _get_llm_for(user, model_id)

    if conversation_id is not None:
        conversation = get_conversation(db, user_id, conversation_id)
    else:
        conversation = conversation_repo.add(db, user_id, _make_title(message))
        db.commit()
        db.refresh(conversation)

    conversation_repo.add_message(db, user_id, conversation.id, "user", message)
    conversation.updated_at = utcnow()
    db.commit()
    return _prepare_turn(db, user_id, conversation, llm, started)


def start_retry(
    db: Session, user: User, conversation_id: int, model_id: str | None = None
) -> ChatTurn:
    """Prepare another reply to the last question, which is already saved."""
    started = time.perf_counter()
    user_id = user.id
    conversation = get_conversation(db, user_id, conversation_id)
    messages = conversation_repo.list_messages(db, user_id, conversation_id)
    if not messages or messages[-1].role != "user":
        raise InvalidInputError("This question already has an answer.")
    return _prepare_turn(db, user_id, conversation, _get_llm_for(user, model_id), started)


def _get_llm_for(user: User, model_id: str | None) -> BaseLLM:
    """Return the model for one question: the wanted one, or the one that the user has saved."""
    if model_id is not None:
        model_service.check_available(model_id)
    if not chat_rate_limiter.allow(user.id):
        raise RateLimitedError(
            "You are sending messages too quickly. Please wait a moment and try again."
        )
    try:
        return get_llm(model_id or user.chat_model)
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc


def _prepare_turn(
    db: Session, user_id: int, conversation: Conversation, llm: BaseLLM, started: float
) -> ChatTurn:
    """Build the LLM context. The last saved message is the question."""
    # Keep the context bounded: a digest of older messages plus the recent window
    recent = conversation_repo.list_messages(db, user_id, conversation.id)
    if len(recent) > RECENT_MESSAGE_LIMIT:
        conversation.summary = _summarize_older_messages(recent[:-RECENT_MESSAGE_LIMIT])
        recent = recent[-RECENT_MESSAGE_LIMIT:]
        db.commit()

    system_prompt = build_system_prompt(
        memories=memory_repo.list_contents(db, user_id), summary=conversation.summary
    )
    messages = [{"role": "system", "content": system_prompt}]
    messages += [{"role": m.role, "content": m.content} for m in recent]

    turn = ChatTurn(
        llm=llm,
        user_id=user_id,
        conversation_id=conversation.id,
        conversation_title=conversation.title,
        messages=messages,
        started=started,
    )
    log_event(
        logger,
        "info",
        "chat_started",
        "Chat request started",
        user_id=user_id,
        conversation_id=turn.conversation_id,
        message_chars=len(recent[-1].content),
    )
    return turn


def stream_reply(turn: ChatTurn) -> Iterator[tuple[str, dict[str, Any]]]:
    """Run the agent, yielding (event name, data) pairs and saving the final reply."""
    tokens = set_log_context(user_id=turn.user_id, conversation_id=turn.conversation_id)
    yield "conversation", {"id": turn.conversation_id, "title": turn.conversation_title}
    db = db_session.SessionLocal()
    trace = turn.trace
    first_word_ms: float | None = None
    try:
        for event_name, data in run_agent_stream(
            turn.llm,
            db,
            turn.user_id,
            turn.messages,
            conversation_id=turn.conversation_id,
            trace=trace,
        ):
            if event_name == "token" and first_word_ms is None:
                first_word_ms = elapsed_ms(turn.started)
            if event_name == "_result":
                _save_reply(db, turn, data)
            elif event_name == "_used_up":
                yield "model_used_up", model_service.report_used_up(turn.llm.model, **data)
            else:
                yield event_name, data
    except Exception:
        trace.status = "failed"
        raise
    finally:
        db.close()
        log_event(
            logger,
            "info",
            "chat_completed",
            "Chat stream completed",
            user_id=turn.user_id,
            conversation_id=turn.conversation_id,
            status=trace.status,
            provider=turn.llm.provider,
            model=turn.llm.model,
            duration_ms=elapsed_ms(turn.started),
            first_word_ms=first_word_ms,
            input_tokens=trace.total("input_tokens"),
            output_tokens=trace.total("output_tokens"),
            steps=trace.steps,
        )
        clear_log_context(tokens)


def _save_reply(db: Session, turn: ChatTurn, result: dict[str, Any]) -> None:
    text = result.get("text", "").strip()
    if not text:
        return
    conversation_repo.add_message(
        db,
        turn.user_id,
        turn.conversation_id,
        "assistant",
        text,
        metadata_json=json.dumps({**result.get("metadata", {}), "model": turn.llm.model}),
    )
    conversation = conversation_repo.get(db, turn.user_id, turn.conversation_id)
    if conversation is not None:
        conversation.updated_at = utcnow()
    db.commit()
