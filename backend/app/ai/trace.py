"""What happened during one chat answer, for the logs. Holds no user text."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from app.ai.llm.base import TokenUsage


@dataclass
class ChatTrace:
    """Collects the model calls and tool calls of one answer, in order.

    It travels with the chat turn, because streaming moves between threads and values
    stored per thread would be lost.
    """

    steps: list[dict[str, Any]] = field(default_factory=list)
    status: str = "interrupted"  # until the agent says otherwise

    def add_model_call(
        self,
        step: int,
        provider: str,
        started: float,
        usage: TokenUsage | None,
        result: str,
        waited_ms: float = 0,
    ) -> None:
        """Record a call and its retries, without the waits between them."""
        self.steps.append(
            {
                "step": step,
                "kind": "model",
                "name": provider,
                "duration_ms": max(0.0, round(elapsed_ms(started) - waited_ms, 2)),
                "input_tokens": usage.input_tokens if usage else None,
                "output_tokens": usage.output_tokens if usage else None,
                "result": result,
            }
        )

    def add_tool_call(self, step: int, name: str, duration_ms: float, result: str) -> None:
        self.steps.append(
            {
                "step": step,
                "kind": "tool",
                "name": name,
                "duration_ms": duration_ms,
                "input_tokens": None,
                "output_tokens": None,
                "result": result,
            }
        )

    def add_wait(self, step: int, reason: str, duration_ms: float) -> None:
        self.steps.append(
            {
                "step": step,
                "kind": "wait",
                "name": reason,
                "duration_ms": duration_ms,
                "input_tokens": None,
                "output_tokens": None,
                "result": None,
            }
        )

    def total(self, key: str) -> int | None:
        """Add up "input_tokens" or "output_tokens". None when no call reported them."""
        values = [step[key] for step in self.steps if step[key] is not None]
        return sum(values) if values else None


def elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)
