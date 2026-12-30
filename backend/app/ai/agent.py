"""Multi-step agent loop with streaming SSE events and tool execution."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Iterator

from sqlalchemy.orm import Session

from app.ai.llm.base import BaseLLM, LLMChunk
from app.ai.tools.registry import execute_tool, get_tool_schemas
from app.ai.trace import ChatTrace, elapsed_ms
from app.core.logging_config import log_event

logger = logging.getLogger("chatbot.agent")

MAX_AGENT_STEPS = 8

_STEP_LABELS = {
    "save_memory": "Saving to memory",
    "list_memories": "Checking memories",
    "delete_memory": "Removing memory",
    "create_note": "Creating note",
    "create_notes": "Creating notes",
    "search_notes": "Searching your notes",
    "list_notes": "Checking your notes",
    "update_notes": "Updating notes",
    "delete_notes": "Requesting note deletion",
    "search_documents": "Searching your documents",
    "summarize_document": "Summarizing document",
    "create_task": "Creating task",
    "list_tasks": "Checking your tasks",
    "update_task": "Updating task",
    "update_tasks": "Updating tasks",
    "complete_task": "Completing task",
    "delete_task": "Requesting task deletion",
    "delete_tasks": "Requesting bulk task deletion",
}


# These change nothing, so a question that fails after them can simply be asked again
_READING_TOOLS = {
    "list_memories",
    "search_notes",
    "list_notes",
    "search_documents",
    "summarize_document",
    "list_tasks",
}


_CONTINUE = (
    "Your answer was cut off before it was complete. Write the rest of it. Begin with its last, "
    "unfinished line, which is:\n{line}\nWrite this line again exactly, complete it, and go on from "
    "there. Do not repeat anything before it and do not mention the interruption."
)
_CUT_OFF_NOTE = "This answer was cut off. Ask me to continue if you need the rest."


def _wait_label(chunk: LLMChunk) -> str:
    if chunk.wait_reason == "limit":
        return f"Waiting {chunk.wait_seconds:.0f} s for the AI service's usage limit"
    return "Trying to reach the AI service again"


def _last_line(text: str) -> str:
    """Return the last line that is not empty, with everything after it."""
    return text[text.rstrip().rfind("\n") + 1 :]


def _with_cut_off_note(text: str) -> str:
    """Add the note below the text, and outside a code block that was never closed."""
    end = "\n```" if text.count("```") % 2 else ""
    return f"{text.rstrip()}{end}\n\n*{_CUT_OFF_NOTE}*"


def _count_results(result: dict[str, Any]) -> int | None:
    """Return the length of the first list in a tool result, such as chunks or tasks."""
    return next((len(value) for value in result.values() if isinstance(value, list)), None)


def _loggable_error(error: Any) -> str:
    """Shorten a tool error to the part that cannot contain the user's text."""
    return re.sub(r"'[^']*'|\"[^\"]*\"", "'...'", str(error).split(":")[0])[:100]


def run_agent_stream(
    llm: BaseLLM,
    db: Session,
    user_id: int,
    messages: list[dict[str, Any]],
    conversation_id: int | None = None,
    trace: ChatTrace | None = None,
) -> Iterator[tuple[str, dict[str, Any]]]:
    """Run the streaming tool-calling loop up to MAX_AGENT_STEPS.

    Yields tuples of (event_name, event_payload) for SSE streaming.
    Also yields internal tuples for the caller: ("_result", {"text": ..., "metadata": ...}) at
    the end, to persist the assistant message, and ("_used_up", {"free_in_seconds": ...}) when
    the daily limit of the model is reached.
    """
    trace = trace or ChatTrace()
    tools = get_tool_schemas()
    working_messages = list(messages)
    final_text_parts: list[str] = []
    created_tasks: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []
    pending_confirmations: list[dict[str, Any]] = []
    completed_actions: list[str] = []
    failed_actions: list[str] = []
    continued = False  # a cut-off answer is continued only once per question
    unfinished_line = ""  # replaced when the model writes it again
    setattr(llm, "_conversation_id", conversation_id)

    for step in range(1, MAX_AGENT_STEPS + 1):
        yield ("status", {"state": "thinking", "step": step})
        step_started = time.perf_counter()

        step_text_parts: list[str] = []
        requested_tool_calls = None
        usage = None
        waited_ms = 0.0
        cut_off = None

        for chunk in llm.stream_chat(working_messages, tools=tools if tools else None):
            usage = chunk.usage or usage
            if chunk.type == "text":
                if unfinished_line:
                    kept = "".join(final_text_parts).removesuffix(unfinished_line)
                    final_text_parts[:] = [kept]
                    unfinished_line = ""
                    yield ("text_replaced", {"text": kept})
                step_text_parts.append(chunk.text)
                final_text_parts.append(chunk.text)
                yield ("token", {"text": chunk.text})
            elif chunk.type == "tool_calls":
                requested_tool_calls = chunk.tool_calls
            elif chunk.type == "waiting":
                trace.add_wait(step, chunk.wait_reason, chunk.wait_seconds * 1000)
                waited_ms += chunk.wait_seconds * 1000
                yield ("step", {"label": _wait_label(chunk), "tool": None, "step": step})
            elif chunk.type == "cut_off" or (
                chunk.type == "error" and continued and final_text_parts
            ):
                cut_off = chunk  # also when the rest of an answer fails: keep what is there
            elif chunk.type == "error":
                trace.add_model_call(step, llm.provider, step_started, usage, "failed", waited_ms)
                trace.status = "failed"
                if chunk.used_up:
                    yield ("_used_up", {"free_in_seconds": chunk.free_in_seconds})
                if not _READING_TOOLS.issuperset(completed_actions):
                    partial_note = (
                        f"\n\nNote: {chunk.error_message} "
                        f"(Completed before interruption: {', '.join(completed_actions)}.)"
                    )
                    final_text_parts.append(partial_note)
                    metadata = {
                        "tasks": created_tasks,
                        "citations": citations,
                        "confirmations": pending_confirmations,
                    }
                    yield ("token", {"text": partial_note})
                    yield ("_result", {"text": "".join(final_text_parts), "metadata": metadata})
                    yield ("done", metadata)
                    return
                yield ("error", {"message": chunk.error_message})
                return
            elif chunk.type == "done":
                pass

        if unfinished_line and not cut_off and not requested_tool_calls:
            cut_off = LLMChunk(type="cut_off")  # the model had nothing to add
        if cut_off:
            trace.add_model_call(step, llm.provider, step_started, usage, "cut off", waited_ms)
            if not continued and step < MAX_AGENT_STEPS:
                continued = True
                step_text = "".join(step_text_parts)
                if step_text.strip():
                    unfinished_line = _last_line(step_text)
                    request = _CONTINUE.format(line=unfinished_line.strip())
                    working_messages.append({"role": "assistant", "content": step_text})
                    working_messages.append({"role": "user", "content": request})
                    # Only text is missing, so nothing that was already done can be done twice
                    changed = not _READING_TOOLS.issuperset(completed_actions)
                    if changed and not cut_off.tool_call_started:
                        tools = []
                yield ("step", {"label": "Completing the answer", "tool": None, "step": step})
                continue
            trace.status = "cut off"
            text = "".join(final_text_parts)
            if not text.strip() and _READING_TOOLS.issuperset(completed_actions):
                yield ("error", {"message": "The answer was cut off. Please try again."})
                return
            text = _with_cut_off_note(text).lstrip()
            metadata = {
                "tasks": created_tasks,
                "citations": citations,
                "confirmations": pending_confirmations,
            }
            yield ("text_replaced", {"text": text})
            yield ("_result", {"text": text, "metadata": metadata})
            yield ("done", metadata)
            return

        call_count = len(requested_tool_calls or [])
        trace.add_model_call(
            step,
            llm.provider,
            step_started,
            usage,
            f"{call_count} tool{'s' if call_count > 1 else ''}" if call_count else "answer",
            waited_ms,
        )

        if not requested_tool_calls:
            trace.status = "completed"
            # Model finished with a normal text response
            log_event(
                logger,
                "info",
                "agent_completed",
                "Agent completed normally",
                user_id=user_id,
                conversation_id=conversation_id,
                step=step,
                duration_ms=round((time.perf_counter() - step_started) * 1000, 2),
                tool_calls=len(completed_actions),
                failed_tool_calls=len(failed_actions),
            )
            metadata = {
                "tasks": created_tasks,
                "citations": citations,
                "confirmations": pending_confirmations,
            }
            yield ("_result", {"text": "".join(final_text_parts), "metadata": metadata})
            yield ("done", metadata)
            return

        unfinished_line = ""
        # Append the assistant's tool_calls message in OpenAI format
        assistant_msg: dict[str, Any] = {
            "role": "assistant",
            "content": "".join(step_text_parts) if step_text_parts else None,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.name, "arguments": tc.arguments},
                    **({"extra_content": tc.extra_content} if tc.extra_content else {}),
                }
                for tc in requested_tool_calls
            ],
        }
        working_messages.append(assistant_msg)

        # Execute each tool call and append {"role": "tool", ...}
        total_calls = len(requested_tool_calls)
        for idx, tc in enumerate(requested_tool_calls, start=1):
            label = _STEP_LABELS.get(tc.name, f"Running {tc.name}")
            if total_calls > 1:
                label = f"{label} ({idx} of {total_calls})"
            yield ("step", {"label": label, "tool": tc.name, "step": step})

            tool_started = time.perf_counter()
            result = execute_tool(db, user_id, tc.name, tc.arguments)
            tool_ms = elapsed_ms(tool_started)
            result_count = _count_results(result)

            if "error" in result:
                failed_actions.append(f"{tc.name}: {result['error']}")
                log_event(
                    logger,
                    "warning",
                    "agent_tool_failed",
                    "Agent tool execution failed",
                    user_id=user_id,
                    conversation_id=conversation_id,
                    tool_name=tc.name,
                    step=step,
                    duration_ms=tool_ms,
                    reason=_loggable_error(result["error"]),
                )
                trace.add_tool_call(step, tc.name, tool_ms, "failed")
            else:
                completed_actions.append(tc.name)
                log_event(
                    logger,
                    "info",
                    "agent_tool_completed",
                    "Agent tool execution completed",
                    user_id=user_id,
                    conversation_id=conversation_id,
                    tool_name=tc.name,
                    step=step,
                    duration_ms=tool_ms,
                    result_count=result_count,
                )
                found = "ok" if result_count is None else f"{result_count} results"
                trace.add_tool_call(step, tc.name, tool_ms, found)

            # Collect rich UI metadata from tool outputs
            if "task" in result and isinstance(result["task"], dict):
                created_tasks.append(result["task"])
                yield ("task_created", {"task": result["task"]})

            if "created_tasks" in result and isinstance(result["created_tasks"], list):
                for t in result["created_tasks"]:
                    if isinstance(t, dict):
                        created_tasks.append(t)
                        yield ("task_created", {"task": t})

            if "chunks" in result and isinstance(result["chunks"], list):
                for ch in result["chunks"]:
                    cite = {"filename": ch.get("filename"), "page": ch.get("page")}
                    if cite not in citations:
                        citations.append(cite)

            if result.get("needs_confirmation"):
                pending_confirmations.append(result)
                yield ("confirmation", result)

            working_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result),
                }
            )

    # Step limit reached
    trace.status = "step limit reached"
    limit_msg = (
        "\n\nI reached the maximum number of steps (8) for this request."
    )
    if completed_actions or failed_actions:
        if completed_actions:
            limit_msg += f" Completed: {', '.join(completed_actions)}."
        if failed_actions:
            limit_msg += f" Failed: {'; '.join(failed_actions)}."
    final_text_parts.append(limit_msg)
    yield ("token", {"text": limit_msg})
    metadata = {
        "tasks": created_tasks,
        "citations": citations,
        "confirmations": pending_confirmations,
    }
    yield ("_result", {"text": "".join(final_text_parts), "metadata": metadata})
    yield ("done", metadata)
