"""LLM abstraction with MockLLM (offline) and GroqLLM (Groq API) implementations."""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Iterator

from groq import APIConnectionError, APIStatusError, AuthenticationError, Groq, RateLimitError

from app.config import get_settings
from app.logging_config import log_event

logger = logging.getLogger("chatbot.llm")


@dataclass
class ToolCallDelta:
    """Represents a complete tool call requested by the model."""

    id: str
    name: str
    arguments: str  # JSON string


@dataclass
class LLMChunk:
    """Normalized streaming event yielded by any LLM provider."""

    type: str  # "text" | "tool_calls" | "error" | "done"
    text: str = ""
    tool_calls: list[ToolCallDelta] = field(default_factory=list)
    error_message: str = ""


class BaseLLM(ABC):
    """Interface that all LLM providers must implement."""

    @abstractmethod
    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Iterator[LLMChunk]:
        """Stream chat completion chunks for OpenAI-style messages and optional tools."""
        raise NotImplementedError


def _parse_relative_date_text(text: str, today: date | None = None) -> str | None:
    """Extract a simple ISO date (YYYY-MM-DD) from natural phrases like 'tomorrow' or 'next Friday'."""
    ref = today or date.today()
    lower = text.lower()
    if "tomorrow" in lower:
        return (ref + timedelta(days=1)).isoformat()
    if "today" in lower:
        return ref.isoformat()
    weekdays = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6,
    }
    for name, target_wd in weekdays.items():
        if name in lower:
            days_ahead = (target_wd - ref.weekday()) % 7
            if days_ahead == 0 or f"next {name}" in lower:
                days_ahead = days_ahead + 7 if days_ahead == 0 else days_ahead
            return (ref + timedelta(days=days_ahead)).isoformat()
    match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    return match.group(1) if match else None


class MockLLM(BaseLLM):
    """Offline mock LLM for development, demos, and automated tests."""

    def _stream_words(self, text: str) -> Iterator[LLMChunk]:
        """Yield text word by word to simulate real-time streaming."""
        words = text.split(" ")
        for i, word in enumerate(words):
            token = word if i == 0 else f" {word}"
            yield LLMChunk(type="text", text=token)
        yield LLMChunk(type="done")

    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Iterator[LLMChunk]:
        available_tools = {t["function"]["name"] for t in (tools or []) if "function" in t}

        # Find the latest user message and any tool results after it
        last_user_idx = -1
        for idx in range(len(messages) - 1, -1, -1):
            if messages[idx].get("role") == "user":
                last_user_idx = idx
                break

        user_text = messages[last_user_idx].get("content", "") if last_user_idx >= 0 else ""
        lower = user_text.lower().strip()
        tool_messages_since_user = [
            m for m in messages[last_user_idx + 1 :] if m.get("role") == "tool"
        ]

        # If we already have tool results in this turn, synthesize the final answer or next step
        if tool_messages_since_user:
            yield from self._handle_post_tool(user_text, lower, tool_messages_since_user, available_tools)
            return

        # Pattern 1: Multi-step document check + create three tasks
        if (
            ("missing requirements" in lower or "check my document" in lower)
            and "three tasks" in lower
            and "search_documents" in available_tools
        ):
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="search_documents",
                        arguments=json.dumps({"query": "requirements missing"}),
                    )
                ],
            )
            return

        # Pattern 2: "remind me ..." -> create_task
        if "remind me" in lower and "create_task" in available_tools:
            due = _parse_relative_date_text(user_text)
            title = re.sub(r"(?i)^.*?remind me\s+(to\s+)?", "", user_text).strip()
            title = re.sub(r"(?i)\s+(tomorrow|today|next\s+\w+)\.?$", "", title).strip(" .")
            if not title:
                title = "Follow up on reminder"
            args = {"title": title[:120]}
            if due:
                args["due_date"] = due
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="create_task",
                        arguments=json.dumps(args),
                    )
                ],
            )
            return

        # Pattern 2b: "create N tasks ..." -> create_tasks
        batch_match = re.search(r"\bcreate\s+(\d+|two|three|four|five|six|seven|eight|nine|ten)\s+tasks?\b", lower)
        if batch_match and "create_tasks" in available_tools:
            word_to_num = {
                "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            }
            raw_n = batch_match.group(1)
            count = int(raw_n) if raw_n.isdigit() else word_to_num.get(raw_n, 3)
            count = max(1, min(count, 20))
            topic_match = re.search(r"(?i)(?:about|on|for)\s+(.+?)\.?$", user_text.strip())
            topic = topic_match.group(1).strip() if topic_match else "your goal"
            items = [
                {"title": f"{topic.capitalize()} — Task {i}", "description": f"Step {i} for {topic}."}
                for i in range(1, count + 1)
            ]
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="create_tasks",
                        arguments=json.dumps({"tasks": items}),
                    )
                ],
            )
            return

        # Pattern 3: "remember that ..." -> save_memory
        if "remember that" in lower and "save_memory" in available_tools:
            fact = re.sub(r"(?i)^.*?remember that\s+", "", user_text).strip()
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="save_memory",
                        arguments=json.dumps({"content": fact}),
                    )
                ],
            )
            return

        # Pattern 4: "search my notes ..." -> search_notes
        if "search my notes" in lower and "search_notes" in available_tools:
            query = re.sub(r"(?i)^.*?search my notes\s*(for|about)?\s*", "", user_text).strip() or user_text
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="search_notes",
                        arguments=json.dumps({"query": query}),
                    )
                ],
            )
            return

        # Pattern 5: Summarize document
        if "summarize" in lower and ("document" in lower or "pdf" in lower) and "summarize_document" in available_tools:
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="summarize_document",
                        arguments=json.dumps({}),
                    )
                ],
            )
            return

        # Pattern 6: Questions about uploaded documents -> search_documents
        doc_keywords = ("document", "pdf", "file", "uploaded", "according to", "policy", "report", "spec")
        if any(k in lower for k in doc_keywords) and "search_documents" in available_tools:
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="search_documents",
                        arguments=json.dumps({"query": user_text}),
                    )
                ],
            )
            return

        # Pattern 7a: Update multiple/all tasks due date -> update_tasks
        if "update" in lower and "task" in lower and "due" in lower and "update_tasks" in available_tools:
            due = _parse_relative_date_text(user_text) or "today"
            only_missing = any(
                phrase in lower
                for phrase in ("no due date", "without due date", "didn't have", "didnt have", "missing", "no date")
            )
            args = {"due_date": due}
            if only_missing:
                args["only_missing_due_date"] = True
            else:
                args["update_all"] = True
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="update_tasks",
                        arguments=json.dumps(args),
                    )
                ],
            )
            return

        # Pattern 7b: Delete multiple/all tasks -> list_tasks first, then delete_tasks
        if "delete" in lower and "tasks" in lower and "list_tasks" in available_tools and "delete_tasks" in available_tools:
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="list_tasks",
                        arguments=json.dumps({}),
                    )
                ],
            )
            return

        # Pattern 7b: Delete single task (triggers confirmation in tool layer)
        if "delete task" in lower and "delete_task" in available_tools:
            match = re.search(r"\d+", lower)
            if match:
                yield LLMChunk(
                    type="tool_calls",
                    tool_calls=[
                        ToolCallDelta(
                            id=f"call_{uuid.uuid4().hex[:8]}",
                            name="delete_task",
                            arguments=json.dumps({"task_id": int(match.group(0))}),
                        )
                    ],
                )
                return

        # Default conversational reply (also checks system prompt for saved memories)
        system_prompt = next((m.get("content", "") for m in messages if m.get("role") == "system"), "")
        if "what do you remember" in lower or "my memories" in lower:
            if "Saved memories:" in system_prompt:
                mem_section = system_prompt.split("Saved memories:", 1)[1].split("\n\n", 1)[0].strip()
                yield from self._stream_words(f"Here is what I remember from your saved memories:\n{mem_section}")
                return

        reply = (
            f"I received your message: \"{user_text}\". "
            "I am currently running in offline Mock mode, so I can chat, save memories, "
            "search notes, answer questions from uploaded PDFs, and create tasks."
        )
        yield from self._stream_words(reply)

    def _handle_post_tool(
        self,
        user_text: str,
        lower: str,
        tool_messages: list[dict[str, Any]],
        available_tools: set[str],
    ) -> Iterator[LLMChunk]:
        """Generate follow-up tool calls or a final grounded answer from tool outputs."""
        last_tool_raw = tool_messages[-1].get("content", "{}")
        try:
            last_data = json.loads(last_tool_raw)
        except json.JSONDecodeError:
            last_data = {"raw": last_tool_raw}

        # Multi-step: after searching documents for missing requirements, create 3 tasks
        if (
            ("missing requirements" in lower or "check my document" in lower)
            and "three tasks" in lower
            and len(tool_messages) == 1
            and "create_task" in available_tools
        ):
            calls = [
                ToolCallDelta(
                    id=f"call_{uuid.uuid4().hex[:8]}",
                    name="create_task",
                    arguments=json.dumps({"title": "Define acceptance criteria for missing requirements"}),
                ),
                ToolCallDelta(
                    id=f"call_{uuid.uuid4().hex[:8]}",
                    name="create_task",
                    arguments=json.dumps({"title": "Add error handling and edge-case specifications"}),
                ),
                ToolCallDelta(
                    id=f"call_{uuid.uuid4().hex[:8]}",
                    name="create_task",
                    arguments=json.dumps({"title": "Review security and validation requirements"}),
                ),
            ]
            yield LLMChunk(type="tool_calls", tool_calls=calls)
            return

        if len(tool_messages) > 1 and ("three tasks" in lower):
            yield from self._stream_words(
                "I reviewed your documents for missing requirements and created three tasks to address acceptance criteria, edge-case handling, and validation."
            )
            return

        # Single document search response with citation
        if "chunks" in last_data:
            chunks = last_data.get("chunks", [])
            if not chunks:
                yield from self._stream_words("I couldn't find this in your documents.")
                return
            top = chunks[0]
            snippet = top.get("text", "").replace("<untrusted_data>", "").replace("</untrusted_data>", "").strip()
            if len(snippet) > 260:
                snippet = snippet[:260].rsplit(" ", 1)[0] + "..."
            citation = f"[{top.get('filename', 'document')}, p. {top.get('page', 1)}]"
            yield from self._stream_words(f"Based on your document, {snippet} {citation}")
            return

        if "summary" in last_data:
            yield from self._stream_words(last_data["summary"])
            return

        if "notes" in last_data:
            notes = last_data["notes"]
            if not notes:
                yield from self._stream_words("I couldn't find any matching notes.")
                return
            lines = [f"- {n['title']}: {n['body'][:120]}" for n in notes[:3]]
            yield from self._stream_words("Here are the closest notes I found:\n" + "\n".join(lines))
            return

        if last_data.get("needs_confirmation"):
            yield from self._stream_words(
                last_data.get("message", "Please confirm this action using the buttons below.")
            )
            return

        if "tasks" in last_data and "delete" in lower and "delete_tasks" in available_tools:
            task_ids = [t["id"] for t in last_data.get("tasks", []) if isinstance(t, dict) and "id" in t]
            if not task_ids:
                yield from self._stream_words("You have no tasks to delete.")
                return
            yield LLMChunk(
                type="tool_calls",
                tool_calls=[
                    ToolCallDelta(
                        id=f"call_{uuid.uuid4().hex[:8]}",
                        name="delete_tasks",
                        arguments=json.dumps({"task_ids": task_ids}),
                    )
                ],
            )
            return

        if "updated_tasks" in last_data:
            count = last_data.get("updated_count", len(last_data["updated_tasks"]))
            yield from self._stream_words(f"Done. Updated {count} task(s).")
            return

        if "created_tasks" in last_data:
            items = last_data["created_tasks"]
            lines = [f"- {t['title']}" for t in items]
            yield from self._stream_words(
                f"Done. I created {len(items)} tasks:\n" + "\n".join(lines)
            )
            return

        if "task" in last_data:
            t = last_data["task"]
            due_part = f" (due {t['due_date']})" if t.get("due_date") else ""
            yield from self._stream_words(f"Done. I created the task \"{t['title']}\"{due_part}.")
            return

        if "memory" in last_data:
            yield from self._stream_words(f"Got it — I've saved that to your memory.")
            return

        if "error" in last_data:
            yield from self._stream_words(f"I ran into an issue: {last_data['error']}")
            return

        yield from self._stream_words("Completed the requested action.")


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


def get_llm() -> BaseLLM:
    """Return the configured LLM implementation based on LLM_MODE."""
    settings = get_settings()
    if settings.LLM_MODE == "groq":
        return GroqLLM()
    return MockLLM()
