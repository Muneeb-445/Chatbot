"""Assistant status endpoint, for the settings page."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.schemas.assistant import AssistantStatusOut
from app.services import assistant as assistant_service

router = APIRouter(
    prefix="/api/assistant", tags=["assistant"], dependencies=[Depends(get_current_user)]
)


@router.get("/status", response_model=AssistantStatusOut)
def assistant_status():
    """Report if the AI provider answers. It uses no tokens."""
    return {"status": assistant_service.get_status()}
