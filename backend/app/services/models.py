"""The AI models that a user can choose from."""

import time
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.ai.llm import factory
from app.ai.llm.base import Model
from app.core.exceptions import ConfigurationError, InvalidInputError
from app.db.models import User


# When the service does not say how long a model is used up
USED_UP_SECONDS = 60 * 60.0

# Until when each model is used up, for this process. Only used to suggest a better one
_used_up: dict[str, float] = {}


@dataclass
class ModelChoice:
    models: list[Model]
    selected: str


def check_configuration() -> None:
    """Fail at startup if no model can answer."""
    factory.check_configuration()


def get_choice(user: User) -> ModelChoice:
    """Return the models and the one that answers this user."""
    return ModelChoice(models=factory.get_models(), selected=get_selected(user))


def get_selected(user: User) -> str:
    """Return the ID of the user's model, or of the default if that model is gone."""
    try:
        return factory.choose_model(user.chat_model).id
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc


def select(db: Session, user: User, model_id: str) -> ModelChoice:
    """Remember the user's model."""
    check_available(model_id)
    user.chat_model = model_id
    db.commit()
    return get_choice(user)


def check_available(model_id: str) -> None:
    if model_id not in [model.id for model in factory.get_models()]:
        raise InvalidInputError("This model is not available. Please choose another one.")


def report_used_up(model_id: str, free_in_seconds: float | None) -> dict[str, Any]:
    """Remember that the daily limit of a model is reached, and suggest another one."""
    _used_up[model_id] = time.monotonic() + (free_in_seconds or USED_UP_SECONDS)
    models = factory.get_models()
    model = next((m for m in models if m.id == model_id), None)
    other = _suggest_instead_of(model, models)
    return {
        "model": {"id": model_id, "name": model.name if model else "This model"},
        "free_in_seconds": free_in_seconds,
        "other": {"id": other.id, "name": other.name} if other else None,
    }


def _suggest_instead_of(used_up: Model | None, models: list[Model]) -> Model | None:
    """Return a model that may still answer. Another service comes first: its limit is separate."""
    now = time.monotonic()
    free = [m for m in models if _used_up.get(m.id, 0.0) <= now]
    return min(
        free, key=lambda m: used_up is not None and m.provider_id == used_up.provider_id, default=None
    )


def forget_used_up() -> None:
    """For tests."""
    _used_up.clear()
