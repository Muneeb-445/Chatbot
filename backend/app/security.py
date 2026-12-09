"""Authentication, password hashing, JWT helpers, and rate limiting."""

import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import TokenBlacklist, User

ALGORITHM = "HS256"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(user_id: int, email: str, expires_minutes: Optional[int] = None) -> str:
    """Create a signed JWT access token containing user_id, email, and a unique jti."""
    settings = get_settings()
    minutes = expires_minutes if expires_minutes is not None else settings.ACCESS_TOKEN_MINUTES
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=minutes)
    payload = {
        "sub": str(user_id),
        "email": email,
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Extract and validate the Bearer token, returning the authenticated User."""
    auth_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Please sign in again.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise auth_error

    token = credentials.credentials
    try:
        payload = decode_access_token(token)
        user_id_str = payload.get("sub")
        jti = payload.get("jti")
        if not user_id_str or not jti:
            raise auth_error
        user_id = int(user_id_str)
    except (JWTError, ValueError):
        raise auth_error

    # Check if token was explicitly revoked via /api/auth/logout
    revoked = db.query(TokenBlacklist).filter(TokenBlacklist.jti == jti).first()
    if revoked is not None:
        raise auth_error

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise auth_error
    return user


class LoginRateLimiter:
    """Sliding-window rate limiter for failed login attempts per (email, ip)."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 15 * 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[tuple[str, str], list[float]] = defaultdict(list)
        self._lock = Lock()

    def _prune(self, key: tuple[str, str], now: float) -> list[float]:
        cutoff = now - self.window_seconds
        recent = [t for t in self._attempts[key] if t > cutoff]
        self._attempts[key] = recent
        return recent

    def is_blocked(self, email: str, ip: str) -> bool:
        """Return True if this (email, ip) has exceeded max failed attempts."""
        now = time.monotonic()
        key = (email.lower(), ip)
        with self._lock:
            recent = self._prune(key, now)
            return len(recent) >= self.max_attempts

    def record_failure(self, email: str, ip: str) -> None:
        """Record a failed login attempt."""
        now = time.monotonic()
        key = (email.lower(), ip)
        with self._lock:
            self._prune(key, now)
            self._attempts[key].append(now)

    def reset(self, email: str, ip: str) -> None:
        """Clear failed attempts after a successful login."""
        key = (email.lower(), ip)
        with self._lock:
            self._attempts.pop(key, None)


login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=15 * 60)


class UserRateLimiter:
    """Sliding-window per-user rate limiter (e.g. for chat requests)."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[int, list[float]] = defaultdict(list)
        self._lock = Lock()

    def allow(self, user_id: int) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            recent = [t for t in self._hits[user_id] if t > cutoff]
            if len(recent) >= self.max_requests:
                self._hits[user_id] = recent
                return False
            recent.append(now)
            self._hits[user_id] = recent
            return True


chat_rate_limiter = UserRateLimiter(max_requests=30, window_seconds=60)
