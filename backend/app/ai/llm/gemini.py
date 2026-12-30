"""What is special about Gemini: its error messages.

Its tool calls carry a "thought signature" in extra_content. Gemini refuses the next request if it
does not get it back.
"""

import math
import re
from typing import Any

from openai import APIStatusError, RateLimitError

from app.ai.llm.openai_compatible import OpenAICompatibleLLM


def _error(exc: Exception) -> dict[str, Any]:
    """Return the error object, which Gemini often puts in a list."""
    body = getattr(exc, "body", None)
    if isinstance(body, list):
        body = body[0] if body else None
    error = body.get("error", body) if isinstance(body, dict) else None
    return error if isinstance(error, dict) else {}


def _details(exc: Exception, kind: str) -> dict[str, Any]:
    """Return one part of the error's details, such as "RetryInfo"."""
    for part in _error(exc).get("details") or []:
        if isinstance(part, dict) and str(part.get("@type")).endswith(f".{kind}"):
            return part
    return {}


class GeminiLLM(OpenAICompatibleLLM):
    """A model on the Gemini API."""

    def _reason(self, exc: Exception) -> str:
        """Return the status and the limits that were reached, such as "GenerateRequestsPerDay...".

        The message is left out, because it can repeat parts of the request.
        """
        limits = _details(exc, "QuotaFailure").get("violations") or []
        names = [str(limit.get("quotaId")) for limit in limits]
        return ", ".join([str(_error(exc).get("status") or type(exc).__name__), *names])[:200]

    def _error_kind(self, reason: str) -> str:
        limits = re.findall(r"(Token|Request)\w*?Per(Day|Minute)", reason)
        if not limits:
            return "other"
        # A limit per day matters more: waiting a minute does not help
        what, period = min(limits, key=lambda limit: limit[1])
        return f"{what.lower()}s per {period.lower()}"

    def _requested_wait(self, exc: RateLimitError) -> float | None:
        if "per day" in self._error_kind(self._reason(exc)):
            return math.inf  # the wait that Gemini names is too short in this case
        delay = re.fullmatch(r"([\d.]+)s", str(_details(exc, "RetryInfo").get("retryDelay")))
        return float(delay.group(1)) + 1 if delay else None  # Gemini leaves out the fraction

    def _is_wrong_key(self, exc: APIStatusError) -> bool:
        message = str(_error(exc).get("message"))
        return super()._is_wrong_key(exc) or (
            exc.status_code in (400, 403) and "api key" in message.lower()
        )
