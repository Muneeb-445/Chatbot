"""Authentication endpoints: register, login, me, logout, and delete account."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import bearer_scheme, get_current_user, get_db
from app.db.models import User
from app.schemas.auth import (
    AuthResponse,
    DeleteAccountRequest,
    LoginRequest,
    RegisterRequest,
    UserOut,
)
from app.services import auth as auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    """Return the address of the connection.

    Never read X-Forwarded-For here: anyone can fake it. Behind a proxy, Uvicorn
    sets the visitor's address when started with --forwarded-allow-ips.
    """
    return request.client.host if request.client else "unknown"


def _auth_response(user: User, token: str) -> AuthResponse:
    return AuthResponse(access_token=token, email=user.email, user=UserOut.model_validate(user))


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Create a new user account and return an access token so they are signed in."""
    return _auth_response(*auth_service.register(db, payload.email, payload.password))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate an existing user with rate limiting on failed attempts."""
    return _auth_response(
        *auth_service.login(db, payload.email, payload.password, _client_ip(request))
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user."""
    return current_user


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke the current token on the server; client should also discard the token."""
    if credentials is not None:
        auth_service.logout(db, credentials.credentials)
    return {"message": "Signed out. Please discard your access token."}


@router.delete("/account")
def delete_account(
    payload: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete the user and all their associated data after password confirmation."""
    auth_service.delete_account(db, current_user, payload.password)
    return {"message": "Your account and all associated data have been deleted."}
