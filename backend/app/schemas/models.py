"""AI model request and response shapes."""

from pydantic import BaseModel, Field


class ModelOut(BaseModel):
    id: str
    name: str
    description: str
    provider_id: str

    model_config = {"from_attributes": True}


class ModelChoiceOut(BaseModel):
    models: list[ModelOut]
    selected: str

    model_config = {"from_attributes": True}


class ModelPreferencesRequest(BaseModel):
    model: str = Field(..., min_length=1, max_length=100)
