"""Provider-independent LLM interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass(frozen=True)
class Provider:
    """An AI service."""

    id: str  # used in the logs
    name: str
    base_url: str  # of its OpenAI-compatible API
    key_setting: str  # the name of its API key in the settings
    llm: Callable[[Provider, Model], BaseLLM] | None = None  # only if it needs its own class


@dataclass(frozen=True)
class Model:
    """A model that the user can choose."""

    id: str  # the service's name for it
    provider_id: str
    name: str
    description: str


@dataclass
class ToolCallDelta:
    """Represents a complete tool call requested by the model."""

    id: str
    name: str
    arguments: str  # JSON string
    # What the service wants back unchanged together with the tool's result
    extra_content: dict[str, Any] | None = None


@dataclass
class TokenUsage:
    """Tokens of one model call, as counted by the provider."""

    input_tokens: int
    output_tokens: int


@dataclass
class LLMChunk:
    """Normalized streaming event yielded by any LLM provider."""

    type: str  # "text" | "tool_calls" | "waiting" | "error" | "cut_off" | "done"
    text: str = ""
    tool_calls: list[ToolCallDelta] = field(default_factory=list)
    error_message: str = ""
    wait_seconds: float = 0  # for "waiting": the provider pauses before it tries again
    used_up: bool = False  # for "error": the daily limit of the model is reached
    free_in_seconds: float | None = None  # with used_up, when the provider says it
    wait_reason: str = ""  # "limit" | "connection"
    tool_call_started: bool = False  # for "cut_off": the model was asking for a tool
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
