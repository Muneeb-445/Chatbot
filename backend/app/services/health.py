"""Check the services that the app depends on."""

from app.core import redis_client
from app.core.config import get_settings
from app.db import session as db_session


def check_health() -> dict[str, str]:
    """Return the state of the app. It works without Redis, but not without the database."""
    database = db_session.is_available()
    redis = redis_client.is_available()
    return {
        "status": "down" if not database else "ok" if redis else "degraded",
        "llm_mode": get_settings().LLM_MODE,
        "database": "ok" if database else "down",
        "redis": "ok" if redis else "down",
    }
