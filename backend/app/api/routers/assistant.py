"""Assistant status endpoint, for the settings page."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.db.models import User
from app.schemas.assistant import AssistantStatusOut
from app.services import assistant as assistant_service

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.get("/status", response_model=AssistantStatusOut)
def assistant_status(current_user: User = Depends(get_current_user)):
    """Report if the user's model answers. It uses no tokens."""
    return {"status": assistant_service.get_status(current_user)}
