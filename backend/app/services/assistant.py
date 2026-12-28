"""Tell the user if the assistant can answer."""

import time
from threading import Lock

from app.ai.llm.factory import get_llm
from app.core.config import get_settings

# A failure is remembered only briefly, so that "Try again" asks again
KEEP_CONNECTED_SECONDS = 60.0
KEEP_FAILED_SECONDS = 5.0

_lock = Lock()  # many open settings pages start one check, not one each
_checked: tuple[bool, float] | None = None  # the last result, and until when it counts


def get_status() -> str:
    """Return "connected", "not_connected" or "mock"."""
    global _checked
    if get_settings().LLM_MODE == "mock":
        return "mock"
    with _lock:
        if _checked is None or time.monotonic() >= _checked[1]:
            connected = _check()
            keep = KEEP_CONNECTED_SECONDS if connected else KEEP_FAILED_SECONDS
            _checked = (connected, time.monotonic() + keep)
        return "connected" if _checked[0] else "not_connected"


def _check() -> bool:
    try:
        llm = get_llm()
    except RuntimeError:  # the API key is missing
        return False
    return llm.is_available()


def forget_status() -> None:
    """Check again next time. For tests."""
    global _checked
    _checked = None
