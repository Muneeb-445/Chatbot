"""Select the LLM provider from configuration."""

from app.ai.llm.base import BaseLLM
from app.ai.llm.groq import GroqLLM
from app.ai.llm.mock import MockLLM
from app.core.config import get_settings


def get_llm() -> BaseLLM:
    """Return the configured LLM implementation based on LLM_MODE."""
    settings = get_settings()
    if settings.LLM_MODE == "groq":
        return GroqLLM()
    return MockLLM()
