"""Select the model that answers."""

from app.ai.llm.base import BaseLLM, Model, Provider
from app.ai.llm.mock import MockLLM
from app.ai.llm.models import MOCK_MODEL, MODELS, PROVIDERS
from app.ai.llm.openai_compatible import OpenAICompatibleLLM
from app.core.config import get_settings


def _provider_of(model: Model) -> Provider:
    return next(provider for provider in PROVIDERS if provider.id == model.provider_id)


def get_models() -> list[Model]:
    """Return the models that can be used: those of services with an API key."""
    settings = get_settings()
    if settings.LLM_MODE == "mock":
        return [MOCK_MODEL]
    return [m for m in MODELS if getattr(settings, _provider_of(m).key_setting).strip()]


def choose_model(wanted: str | None = None) -> Model:
    """Return the wanted model. If it cannot be used, return the default or the first one."""
    models = {model.id: model for model in get_models()}
    if not models:
        keys = " or ".join(provider.key_setting for provider in PROVIDERS)
        raise RuntimeError(f"No AI service has an API key. Add {keys} to .env or set LLM_MODE=mock.")
    return (
        models.get(wanted or "")
        or models.get(get_settings().GROQ_MODEL)
        or next(iter(models.values()))
    )


def check_configuration() -> None:
    """Fail with a helpful message if the settings cannot work."""
    choose_model()
    default = get_settings().GROQ_MODEL
    if get_settings().LLM_MODE != "mock" and default not in [model.id for model in MODELS]:
        known = ", ".join(model.id for model in MODELS)
        raise RuntimeError(f"GROQ_MODEL is {default!r}, which is not one of: {known}.")


def get_llm(model_id: str | None = None) -> BaseLLM:
    """Return the implementation of a model, or of the default model."""
    model = choose_model(model_id)
    if model is MOCK_MODEL:
        return MockLLM()
    provider = _provider_of(model)
    return (provider.llm or OpenAICompatibleLLM)(provider, model)
