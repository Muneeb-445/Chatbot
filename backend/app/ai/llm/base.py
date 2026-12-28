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
class TokenUsage:
    """Tokens of one model call, as counted by the provider."""

    input_tokens: int
    output_tokens: int


@dataclass
class LLMChunk:
    """Normalized streaming event yielded by any LLM provider."""

    type: str  # "text" | "tool_calls" | "waiting" | "error" | "done"
    text: str = ""
    tool_calls: list[ToolCallDelta] = field(default_factory=list)
    error_message: str = ""
    wait_seconds: float = 0  # for "waiting": the provider pauses before it tries again
    wait_reason: str = ""  # "limit" | "connection"
    usage: TokenUsage | None = None  # on the last chunk, when the provider reports it


class BaseLLM(ABC):
    """Interface that all LLM providers must implement."""

    provider = "model"  # names used in the logs
    model = ""

    def is_available(self) -> bool:
        """Check quickly, without using tokens, if the provider would answer."""
        return True

    @abstractmethod
    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Iterator[LLMChunk]:
        """Stream chat completion chunks for OpenAI-style messages and optional tools."""
        raise NotImplementedError
