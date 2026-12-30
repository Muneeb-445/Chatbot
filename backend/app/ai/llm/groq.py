"""What is special about Groq: its error messages."""

import re

from app.ai.llm.openai_compatible import OpenAICompatibleLLM

MAX_REASON_CHARS = 200


class GroqLLM(OpenAICompatibleLLM):
    """A model on Groq."""

    repeat_refused_tool_calls = True

    def _reason(self, exc: Exception) -> str:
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

    def _error_kind(self, reason: str) -> str:
        if "too large" in reason.lower():
            return "request too large"
        limit = re.search(r"\bon ([a-z ]+ per [a-z]+)\b", reason)
        return limit.group(1) if limit else "other"
