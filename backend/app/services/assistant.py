"""Tell the user if the assistant can answer."""

import time
from threading import Lock

from app.ai.llm.factory import get_llm
from app.core.config import get_settings
from app.core.exceptions import ConfigurationError
from app.db.models import User
from app.services import models as model_service

# A failure is remembered only briefly, so that "Try again" asks again
KEEP_CONNECTED_SECONDS = 60.0
KEEP_FAILED_SECONDS = 5.0

_lock = Lock()  # many open settings pages start one check, not one each
_checked: dict[str, tuple[bool, float]] = {}  # per model: the last result, and until when it counts


def get_status(user: User) -> str:
    """Return "connected", "not_connected" or "mock" for the user's model."""
    if get_settings().LLM_MODE == "mock":
        return "mock"
    try:
        model_id = model_service.get_selected(user)
    except ConfigurationError:  # no service has an API key
        return "not_connected"
    with _lock:
        connected, valid_until = _checked.get(model_id, (False, 0.0))
        if time.monotonic() >= valid_until:
            connected = get_llm(model_id).is_available()
            keep = KEEP_CONNECTED_SECONDS if connected else KEEP_FAILED_SECONDS
            _checked[model_id] = (connected, time.monotonic() + keep)
        return "connected" if connected else "not_connected"


def forget_status() -> None:
    """Check again next time. For tests."""
    _checked.clear()
