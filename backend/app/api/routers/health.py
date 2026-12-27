"""Health check endpoint, for monitoring and the settings page."""

from fastapi import APIRouter, Response, status

from app.schemas.health import HealthOut
from app.services import health as health_service

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("", response_model=HealthOut)
def health(response: Response):
    """Report if the app can work. Status 503 means that it cannot."""
    result = health_service.check_health()
    if result["status"] == "down":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
