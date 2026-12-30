"""AI model endpoints, for the model menu in the chat."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import User
from app.schemas.models import ModelChoiceOut, ModelPreferencesRequest
from app.services import models as model_service

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("", response_model=ModelChoiceOut)
def list_models(current_user: User = Depends(get_current_user)):
    """Return the available models and the user's choice."""
    return model_service.get_choice(current_user)


@router.patch("/preferences", response_model=ModelChoiceOut)
def update_preferences(
    payload: ModelPreferencesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save which model answers from now on."""
    return model_service.select(db, current_user, payload.model)
