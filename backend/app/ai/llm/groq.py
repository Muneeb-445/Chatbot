"""Groq API provider."""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Iterator

from groq import APIConnectionError, APIStatusError, AuthenticationError, Groq, RateLimitError

from app.ai.llm.base import BaseLLM, LLMChunk, ToolCallDelta
from app.core.config import get_settings
from app.core.logging_config import log_event

logger = logging.getLogger("chatbot.llm")


class GroqLLM(BaseLLM):
    """Real Groq API implementation using the official groq Python SDK."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.GROQ_API_KEY.strip():
            raise RuntimeError(
                "GROQ_API_KEY is missing. Add it to .env or switch LLM_MODE=mock."
            )
        self.client = Groq(api_key=settings.GROQ_API_KEY.strip())
        self.model = settings.GROQ_MODEL

    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Iterator[LLMChunk]:
        max_retries = 3
        backoff = 1.0
        started = time.perf_counter()

        for attempt in range(max_retries):
            try:
                kwargs: dict[str, Any] = {
                    "model": self.model,
                    "messages": messages,
                    "stream": True,
                }
                if tools:
                    kwargs["tools"] = tools
                    kwargs["tool_choice"] = "auto"

                stream = self.client.chat.completions.create(**kwargs)

                # Accumulate partial tool_call deltas by index until stream completes
                tool_acc: dict[int, dict[str, str]] = {}

                for event in stream:
                    if not event.choices:
                        continue
                    delta = event.choices[0].delta

                    if getattr(delta, "content", None):
                        yield LLMChunk(type="text", text=delta.content)

                    if getattr(delta, "tool_calls", None):
                        for tc in delta.tool_calls:
                            idx = tc.index if tc.index is not None else 0
                            if idx not in tool_acc:
                                tool_acc[idx] = {
                                    "id": tc.id or f"call_{uuid.uuid4().hex[:8]}",
                                    "name": "",
                                    "arguments": "",
                                }
                            if tc.id:
                                tool_acc[idx]["id"] = tc.id
                            if tc.function:
                                if tc.function.name:
                                    tool_acc[idx]["name"] += tc.function.name
                                if tc.function.arguments:
                                    tool_acc[idx]["arguments"] += tc.function.arguments

                if tool_acc:
                    completed = [
                        ToolCallDelta(
                            id=tool_acc[i]["id"],
                            name=tool_acc[i]["name"],
                            arguments=tool_acc[i]["arguments"] or "{}",
                        )
                        for i in sorted(tool_acc.keys())
                    ]
                    yield LLMChunk(type="tool_calls", tool_calls=completed)
                else:
                    yield LLMChunk(type="done")
                log_event(
                    logger,
                    "info",
                    "llm_completed",
                    "LLM provider request completed",
                    provider="groq",
                    model=self.model,
                    conversation_id=getattr(self, "_conversation_id", None),
                    attempt=attempt + 1,
                    duration_ms=round((time.perf_counter() - started) * 1000, 2),
                    tool_call_count=len(completed) if tool_acc else 0,
                    streaming=True,
                )
                return

            except RateLimitError:
                log_event(
                    logger,
                    "warning",
                    "llm_rate_limited",
                    "LLM provider was rate limited",
                    provider="groq",
                    model=self.model,
                    conversation_id=getattr(self, "_conversation_id", None),
                    attempt=attempt + 1,
                    max_attempts=max_retries,
                    status_code=429,
                )
                if attempt < max_retries - 1:
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                yield LLMChunk(
                    type="error",
                    error_message="The assistant is busy, please try again in a moment.",
                )
                return
            except AuthenticationError:
                log_event(
                    logger,
                    "error",
                    "llm_authentication_failed",
                    "LLM provider authentication failed",
                    provider="groq",
                    model=self.model,
                    conversation_id=getattr(self, "_conversation_id", None),
                )
                yield LLMChunk(
                    type="error",
                    error_message="Groq API key is invalid. Please check GROQ_API_KEY in your .env file.",
                )
                return
            except APIConnectionError:
                log_event(
                    logger,
                    "warning",
                    "llm_connection_failed",
                    "LLM provider connection failed",
                    provider="groq",
                    model=self.model,
                    conversation_id=getattr(self, "_conversation_id", None),
                    attempt=attempt + 1,
                )
                yield LLMChunk(
                    type="error",
                    error_message="Could not reach the AI service. Please check your internet connection.",
                )
                return
            except APIStatusError as exc:
                log_event(
                    logger,
                    "warning",
                    "llm_api_error",
                    "LLM provider returned an error",
                    provider="groq",
                    model=self.model,
                    conversation_id=getattr(self, "_conversation_id", None),
                    status_code=exc.status_code,
                    attempt=attempt + 1,
                )
                # Retry 400 tool_use_failed using non-streaming mode, which is more reliable for parallel/batch tool calls
                if exc.status_code == 400 and tools and attempt < max_retries - 1:
                    try:
                        resp = self.client.chat.completions.create(
                            model=self.model,
                            messages=messages,
                            tools=tools,
                            tool_choice="auto",
                            stream=False,
                        )
                        if resp.choices:
                            msg = resp.choices[0].message
                            if getattr(msg, "content", None):
                                yield LLMChunk(type="text", text=msg.content)
                            if getattr(msg, "tool_calls", None):
                                completed = [
                                    ToolCallDelta(
                                        id=tc.id or f"call_{uuid.uuid4().hex[:8]}",
                                        name=tc.function.name,
                                        arguments=tc.function.arguments or "{}",
                                    )
                                    for tc in msg.tool_calls
                                ]
                                yield LLMChunk(type="tool_calls", tool_calls=completed)
                                return
                            yield LLMChunk(type="done")
                            return
                    except Exception:
                        log_event(
                            logger,
                            "warning",
                            "llm_fallback_failed",
                            "LLM non-streaming fallback failed",
                            provider="groq",
                            model=self.model,
                            conversation_id=getattr(self, "_conversation_id", None),
                            attempt=attempt + 1,
                        )
                        continue
                yield LLMChunk(
                    type="error",
                    error_message="The AI service returned an error. Please check GROQ_MODEL in .env and try again.",
                )
                return
            except Exception:
                logger.exception(
                    "Unexpected error during Groq streaming",
                    extra={
                        "event": "llm_unexpected_error",
                        "provider": "groq",
                        "model": self.model,
                        "conversation_id": getattr(self, "_conversation_id", None),
                        "attempt": attempt + 1,
                    },
                )
                yield LLMChunk(
                    type="error",
                    error_message="Something went wrong while generating a reply. Please try again.",
                )
                return
