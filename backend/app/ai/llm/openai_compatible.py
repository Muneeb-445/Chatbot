"""Any service with an OpenAI-compatible API. What differs per service is in a subclass."""

from __future__ import annotations

import logging
import math
import time
import uuid
from typing import Any, Iterator

from openai import (
    APIConnectionError,
    APIError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
    Timeout,
)

from app.ai.llm.base import BaseLLM, LLMChunk, Model, Provider, TokenUsage, ToolCallDelta
from app.core.config import get_settings
from app.core.logging_config import log_event

logger = logging.getLogger("chatbot.llm")

# One call may be refused several times while the limit per minute frees up
MAX_ATTEMPTS = 5
MAX_QUICK_ATTEMPTS = 3  # for errors where waiting longer does not help
MAX_WAIT_SECONDS = 60.0  # in total for one call

# Without any new word for this long, the service hangs. The library would wait 10 minutes
TIMEOUT = Timeout(30.0, connect=5.0)
CHECK_TIMEOUT_SECONDS = 5.0  # the settings page waits for this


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


class OpenAICompatibleLLM(BaseLLM):
    """One model of a service, called with the official openai library."""

    # Ask again without streaming when the model wrote a tool call that the service refuses
    repeat_refused_tool_calls = False

    def __init__(self, provider: Provider, model: Model) -> None:
        api_key = getattr(get_settings(), provider.key_setting).strip()
        if not api_key:
            raise RuntimeError(
                f"{provider.key_setting} is missing. Add it to .env or switch LLM_MODE=mock."
            )
        self.provider = provider.id
        self.model = model.id
        self._service = provider
        # The library's own retries are off: they would hide refusals and waits from the logs
        self.client = OpenAI(
            api_key=api_key,
            base_url=provider.base_url,
            max_retries=0,
            timeout=TIMEOUT,
        )

    def _reason(self, exc: Exception) -> str:
        """Describe an error for the logs. A message is used only if it cannot repeat user text."""
        return type(exc).__name__

    def _error_kind(self, reason: str) -> str:
        """Name the limit that was reached, such as "tokens per minute", to group errors."""
        return "other"

    def _requested_wait(self, exc: RateLimitError) -> float | None:
        """Return the seconds that the service asks us to wait, with a small margin."""
        try:
            return float(exc.response.headers["retry-after"]) + 0.5
        except (KeyError, ValueError):
            return None

    def _is_wrong_key(self, exc: APIStatusError) -> bool:
        return isinstance(exc, AuthenticationError)

    def is_available(self) -> bool:
        """Ask for the model list, which shows if the key and the model name are right."""
        try:
            models = self.client.models.list(timeout=CHECK_TIMEOUT_SECONDS)
        except RateLimitError:
            return True  # the service answers, it is only busy
        except Exception as exc:
            reason = self._reason(exc)
        else:
            # Gemini writes its names as models/...
            if any(model.id.removeprefix("models/") == self.model for model in models.data):
                return True
            reason = "model not found"
        log_event(
            logger,
            "warning",
            "llm_check_failed",
            "LLM provider is not available",
            provider=self.provider,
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
            provider=self.provider,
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
                    "stream_options": {"include_usage": True},
                }
                if tools:
                    kwargs["tools"] = tools
                    kwargs["tool_choice"] = "auto"

                stream = self.client.chat.completions.create(**kwargs)

                # Accumulate partial tool_call deltas by index until stream completes
                tool_acc: dict[int, dict[str, Any]] = {}
                usage: TokenUsage | None = None
                end_reason: str | None = None

                for event in stream:
                    usage = _usage(event.usage) or usage
                    if not event.choices:
                        continue
                    end_reason = event.choices[0].finish_reason or end_reason
                    delta = event.choices[0].delta

                    if getattr(delta, "content", None):
                        answer_started = True
                        yield LLMChunk(type="text", text=delta.content)

                    if getattr(delta, "tool_calls", None):
                        for tc in delta.tool_calls:
                            idx = tc.index
                            if idx is None:  # Gemini: every new ID is another call
                                known = [i for i in tool_acc if tool_acc[i]["id"] == tc.id]
                                last = max(tool_acc, default=-1)
                                idx = known[0] if known else last + 1 if tc.id else max(last, 0)
                            if idx not in tool_acc:
                                tool_acc[idx] = {
                                    "id": tc.id or f"call_{uuid.uuid4().hex[:8]}",
                                    "name": "",
                                    "arguments": "",
                                    "extra_content": None,
                                }
                            if getattr(tc, "extra_content", None):
                                tool_acc[idx]["extra_content"] = tc.extra_content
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
                        extra_content=tool_acc[i]["extra_content"],
                    )
                    for i in sorted(tool_acc.keys())
                ]
                self._log_completed(attempt, started, usage, len(completed), streaming=True)
                # A complete answer always ends with a reason. Gemini sometimes just stops sending
                if end_reason in (None, "length"):
                    self._log_call(
                        "warning",
                        "llm_cut_off",
                        "LLM provider answer was cut off",
                        attempt,
                        started,
                        reason="length limit" if end_reason else "no end signal",
                        error_kind="cut off",
                    )
                    # Its tool calls may be incomplete, so they are not passed on
                    yield LLMChunk(type="cut_off", usage=usage, tool_call_started=bool(completed))
                    return
                if completed:
                    yield LLMChunk(type="tool_calls", tool_calls=completed, usage=usage)
                else:
                    yield LLMChunk(type="done", usage=usage)
                return

            except RateLimitError as exc:
                reason = self._reason(exc)
                kind = self._error_kind(reason)
                requested_wait = self._requested_wait(exc)
                wait = requested_wait or backoff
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
                yield LLMChunk(
                    type="error",
                    error_message=_limit_message(kind),
                    used_up="per day" in kind,
                    free_in_seconds=None if requested_wait == math.inf else requested_wait,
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
                    error_message=(
                        "The AI service does not answer. Please try again or choose another model."
                        if isinstance(exc, APITimeoutError)
                        else "Could not reach the AI service. Please check your internet connection."
                    ),
                )
                return
            except APIStatusError as exc:
                if self._is_wrong_key(exc):
                    self._log_call(
                        "error",
                        "llm_authentication_failed",
                        "LLM provider authentication failed",
                        attempt,
                        started,
                        status_code=exc.status_code,
                        reason=self._reason(exc),
                        error_kind="authentication",
                    )
                    yield LLMChunk(
                        type="error",
                        error_message=(
                            f"{self._service.name} API key is invalid. "
                            f"Please check {self._service.key_setting} in your .env file."
                        ),
                    )
                    return
                reason = self._reason(exc)
                kind = self._error_kind(reason)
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
                # Non-streaming mode is more reliable for several tool calls at once
                if (
                    self.repeat_refused_tool_calls
                    and exc.status_code == 400
                    and tools
                    and attempt < MAX_QUICK_ATTEMPTS - 1
                ):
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
                            reason=self._reason(fallback_exc),
                            error_kind=self._error_kind(self._reason(fallback_exc)),
                        )
                        continue
                yield LLMChunk(
                    type="error",
                    error_message=(
                        f"The AI service {'is overloaded' if exc.status_code == 503 else 'returned an error'}. "
                        "Please try again or choose another model."
                    ),
                )
                return
            except APIError as exc:
                # Sent in the middle of the stream, for example when the model wrote a tool call
                # that Groq cannot read. The next try is usually right, so there is no wait
                reason = self._reason(exc)
                retry = attempt < MAX_QUICK_ATTEMPTS - 1 and not answer_started
                self._log_call(
                    "warning",
                    "llm_api_error",
                    "LLM provider stopped with an error",
                    attempt,
                    started,
                    reason=reason,
                    error_kind="while answering",
                    retry_in_ms=0 if retry else None,
                )
                if retry:
                    continue
                if answer_started:
                    in_tool_call = "tool" in reason.lower()
                    yield LLMChunk(type="cut_off", tool_call_started=in_tool_call)
                    return
                yield LLMChunk(
                    type="error",
                    error_message=(
                        "The AI service returned an error. Please try again or choose another model."
                    ),
                )
                return
            except Exception as exc:
                logger.exception(
                    "Unexpected error while streaming an answer",
                    extra={
                        "event": "llm_unexpected_error",
                        "provider": self.provider,
                        "model": self.model,
                        "conversation_id": getattr(self, "_conversation_id", None),
                        "attempt": attempt + 1,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                        "reason": self._reason(exc),
                        "error_kind": "unexpected",
                    },
                )
                yield LLMChunk(
                    type="error",
                    error_message="Something went wrong while generating a reply. Please try again.",
                )
                return
