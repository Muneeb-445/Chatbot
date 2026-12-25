"""Provider-independent LLM interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Iterator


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
