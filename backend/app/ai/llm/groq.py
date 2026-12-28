"""Groq API provider."""

from __future__ import annotations

import logging
import re
import time
import uuid
from typing import Any, Iterator

from groq import APIConnectionError, APIStatusError, AuthenticationError, Groq, RateLimitError

from app.ai.llm.base import BaseLLM, LLMChunk, TokenUsage, ToolCallDelta
from app.core.config import get_settings
from app.core.logging_config import log_event

logger = logging.getLogger("chatbot.llm")

MAX_REASON_CHARS = 200

# One call may be refused several times while Groq's limit per minute frees up
MAX_ATTEMPTS = 5
MAX_QUICK_ATTEMPTS = 3  # for errors where waiting longer does not help
MAX_WAIT_SECONDS = 60.0  # in total for one call

CHECK_TIMEOUT_SECONDS = 5.0  # the settings page waits for this


def _reason(exc: Exception) -> str:
    """Return Groq's error message without account details or advertising.

    Reads only the message: other parts of the response can repeat the user's text.
    """
    body = getattr(exc, "body", None)
    error = body.get("error", body) if isinstance(body, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    text = " ".join(str(message or type(exc).__name__).split())
    text = re.sub(r" in organization `?[\w-]+`?( service tier `?\w+`?)?", "", text)
    text = re.sub(r"\borg_\w+", "[organization]", text)
    text = re.split(r" Need more tokens\?", text)[0]
    return text[:MAX_REASON_CHARS]


def _error_kind(reason: str) -> str:
    """Name the limit that was reached, such as "tokens per minute", to group errors."""
    if "too large" in reason.lower():
        return "request too large"
    limit = re.search(r"\bon ([a-z ]+ per [a-z]+)\b", reason)
    return limit.group(1) if limit else "other"


def _requested_wait(exc: RateLimitError) -> float | None:
    """Return the seconds that Groq asks us to wait, with a small margin."""
    try:
        return float(exc.response.headers["retry-after"]) + 0.5
    except (KeyError, ValueError):
        return None


def _limit_message(kind: str) -> str:
    """Tell the user what to do about a refusal."""
    if kind == "request too large":
        return "This request is too long for the AI service. Start a new chat or ask for less at once."
    if "per day" in kind:
        return "The AI service's daily limit is reached. Please try again later."
    return "The assistant is busy, please try again in a moment."


def _usage(usage: Any) -> TokenUsage | None:
    if usage is None:
        return None
    return TokenUsage(input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens)


class GroqLLM(BaseLLM):
    """Real Groq API implementation using the official groq Python SDK."""

    provider = "groq"

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.GROQ_API_KEY.strip():
            raise RuntimeError(
                "GROQ_API_KEY is missing. Add it to .env or switch LLM_MODE=mock."
            )
        # The library's own retries are off: they would hide refusals and waits from the logs
        self.client = Groq(api_key=settings.GROQ_API_KEY.strip(), max_retries=0)
        self.model = settings.GROQ_MODEL

    def is_available(self) -> bool:
        """Ask for the model list, which shows if the key and the model name are right."""
        try:
            models = self.client.models.list(timeout=CHECK_TIMEOUT_SECONDS)
        except RateLimitError:
            return True  # Groq answers, it is only busy
        except Exception as exc:
            reason = _reason(exc)
        else:
            if any(model.id == self.model for model in models.data):
                return True
            reason = "model not found"
        log_event(
            logger,
            "warning",
            "llm_check_failed",
            "LLM provider is not available",
            provider="groq",
            model=self.model,
            reason=reason,
        )
        return False

    def _log_call(
        self, level: str, event: str, message: str, attempt: int, started: float, **fields: Any
    ) -> None:
        """Log one attempt with the time it took, without the wait before a retry."""
        log_event(
            logger,
            level,
            event,
            message,
            provider="groq",
            model=self.model,
            conversation_id=getattr(self, "_conversation_id", None),
            attempt=attempt + 1,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
            **fields,
        )

    def _log_completed(
        self, attempt: int, started: float, usage: TokenUsage | None, tool_calls: int, streaming: bool
    ) -> None:
        self._log_call(
            "info",
            "llm_completed",
            "LLM provider request completed",
            attempt,
            started,
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            tool_call_count=tool_calls,
            streaming=streaming,
        )

    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Iterator[LLMChunk]:
        backoff = 1.0
        waited = 0.0
        answer_started = False  # trying again would repeat text that the user already sees

        for attempt in range(MAX_ATTEMPTS):
            started = time.perf_counter()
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
                usage: TokenUsage | None = None

                for event in stream:
                    x_groq = getattr(event, "x_groq", None)
                    if x_groq is not None and x_groq.usage is not None:
                        usage = _usage(x_groq.usage)
                    if not event.choices:
                        continue
                    delta = event.choices[0].delta

                    if getattr(delta, "content", None):
                        answer_started = True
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

                completed = [
                    ToolCallDelta(
                        id=tool_acc[i]["id"],
                        name=tool_acc[i]["name"],
                        arguments=tool_acc[i]["arguments"] or "{}",
                    )
                    for i in sorted(tool_acc.keys())
                ]
                self._log_completed(attempt, started, usage, len(completed), streaming=True)
                if completed:
                    yield LLMChunk(type="tool_calls", tool_calls=completed, usage=usage)
                else:
                    yield LLMChunk(type="done", usage=usage)
                return

            except RateLimitError as exc:
                reason = _reason(exc)
                kind = _error_kind(reason)
                wait = _requested_wait(exc) or backoff
                retry = (
                    attempt < MAX_ATTEMPTS - 1
                    and kind != "request too large"  # it will not fit later either
                    and waited + wait <= MAX_WAIT_SECONDS
                )
                self._log_call(
                    "warning",
                    "llm_rate_limited",
                    "LLM provider was rate limited",
                    attempt,
                    started,
                    max_attempts=MAX_ATTEMPTS,
                    status_code=429,
                    reason=reason,
                    error_kind=kind,
                    retry_in_ms=wait * 1000 if retry else None,
                )
                if retry:
                    yield LLMChunk(type="waiting", wait_seconds=wait, wait_reason="limit")
                    time.sleep(wait)
                    waited += wait
                    backoff *= 2
                    continue
                yield LLMChunk(type="error", error_message=_limit_message(kind))
                return
            except AuthenticationError as exc:
                self._log_call(
                    "error",
                    "llm_authentication_failed",
                    "LLM provider authentication failed",
                    attempt,
                    started,
                    status_code=401,
                    reason=_reason(exc),
                    error_kind="authentication",
                )
                yield LLMChunk(
                    type="error",
                    error_message="Groq API key is invalid. Please check GROQ_API_KEY in your .env file.",
                )
                return
            except APIConnectionError as exc:
                retry = attempt < MAX_QUICK_ATTEMPTS - 1 and not answer_started
                self._log_call(
                    "warning",
                    "llm_connection_failed",
                    "LLM provider connection failed",
                    attempt,
                    started,
                    reason=type(exc.__cause__ or exc).__name__,
                    error_kind="connection",
                    retry_in_ms=backoff * 1000 if retry else None,
                )
                if retry:
                    yield LLMChunk(type="waiting", wait_seconds=backoff, wait_reason="connection")
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                yield LLMChunk(
                    type="error",
                    error_message="Could not reach the AI service. Please check your internet connection.",
                )
                return
            except APIStatusError as exc:
                reason = _reason(exc)
                kind = _error_kind(reason)
                retry = (
                    exc.status_code >= 500
                    and attempt < MAX_QUICK_ATTEMPTS - 1
                    and not answer_started
                )
                self._log_call(
                    "warning",
                    "llm_api_error",
                    "LLM provider returned an error",
                    attempt,
                    started,
                    status_code=exc.status_code,
                    reason=reason,
                    error_kind=kind,
                    retry_in_ms=backoff * 1000 if retry else None,
                )
                if retry:
                    yield LLMChunk(type="waiting", wait_seconds=backoff, wait_reason="connection")
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                if kind == "request too large":
                    yield LLMChunk(type="error", error_message=_limit_message(kind))
                    return
                # Retry 400 tool_use_failed using non-streaming mode, which is more reliable for parallel/batch tool calls
                if exc.status_code == 400 and tools and attempt < MAX_QUICK_ATTEMPTS - 1:
                    started = time.perf_counter()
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
                            usage = _usage(resp.usage)
                            tool_calls = getattr(msg, "tool_calls", None) or []
                            self._log_completed(
                                attempt, started, usage, len(tool_calls), streaming=False
                            )
                            if getattr(msg, "content", None):
                                yield LLMChunk(type="text", text=msg.content)
                            if tool_calls:
                                completed = [
                                    ToolCallDelta(
                                        id=tc.id or f"call_{uuid.uuid4().hex[:8]}",
                                        name=tc.function.name,
                                        arguments=tc.function.arguments or "{}",
                                    )
                                    for tc in tool_calls
                                ]
                                yield LLMChunk(
                                    type="tool_calls", tool_calls=completed, usage=usage
                                )
                                return
                            yield LLMChunk(type="done", usage=usage)
                            return
                    except Exception as fallback_exc:
                        self._log_call(
                            "warning",
                            "llm_fallback_failed",
                            "LLM non-streaming fallback failed",
                            attempt,
                            started,
                            status_code=getattr(fallback_exc, "status_code", None),
                            reason=_reason(fallback_exc),
                            error_kind=_error_kind(_reason(fallback_exc)),
                        )
                        continue
                yield LLMChunk(
                    type="error",
                    error_message="The AI service returned an error. Please check GROQ_MODEL in .env and try again.",
                )
                return
            except Exception as exc:
                logger.exception(
                    "Unexpected error during Groq streaming",
                    extra={
                        "event": "llm_unexpected_error",
                        "provider": "groq",
                        "model": self.model,
                        "conversation_id": getattr(self, "_conversation_id", None),
                        "attempt": attempt + 1,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                        "reason": _reason(exc),
                        "error_kind": "unexpected",
                    },
                )
                yield LLMChunk(
                    type="error",
                    error_message="Something went wrong while generating a reply. Please try again.",
                )
                return
