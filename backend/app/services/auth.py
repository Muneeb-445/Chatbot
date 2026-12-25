"""Registration, sign-in, sign-out, and account deletion."""

from datetime import datetime, timezone

from jose import JWTError
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, InvalidInputError, RateLimitedError
from app.core.rate_limit import login_rate_limiter
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db.models import User
from app.integrations import vector_store
from app.repositories import users as user_repo


def register(db: Session, email: str, password: str) -> tuple[User, str]:
    """Create an account and return it with an access token."""
    if user_repo.get_by_email(db, email) is not None:
        raise InvalidInputError(
            "An account with this email already exists. Try signing in instead."
        )
    user = user_repo.add(db, email, hash_password(password))
    db.commit()
    db.refresh(user)
    return user, create_access_token(user.id, user.email)


def login(db: Session, email: str, password: str, client_ip: str) -> tuple[User, str]:
    """Check credentials, limiting failed attempts per email and IP."""
    if login_rate_limiter.is_blocked(email, client_ip):
        raise RateLimitedError(
            "Too many failed sign-in attempts. Please wait 15 minutes and try again."
        )
    user = user_repo.get_by_email(db, email)
    if user is None or not verify_password(password, user.hashed_password):
        login_rate_limiter.record_failure(email, client_ip)
        raise AuthenticationError("Incorrect email or password.")
    login_rate_limiter.reset(email, client_ip)
    return user, create_access_token(user.id, user.email)


def get_user_for_token(db: Session, token: str) -> User | None:
    """Return the token's user, or None if it is invalid, expired, or revoked."""
    try:
        payload = decode_access_token(token)
        user_id_str = payload.get("sub")
        jti = payload.get("jti")
        if not user_id_str or not jti:
            return None
        user_id = int(user_id_str)
    except (JWTError, ValueError):
        return None
    if user_repo.is_token_revoked(db, jti):
        return None
    return user_repo.get_by_id(db, user_id)


def logout(db: Session, token: str) -> None:
    """Revoke an access token until it expires."""
    try:
        payload = decode_access_token(token)
    except JWTError:
        return
    jti = payload.get("jti")
    exp = payload.get("exp")
    if jti and exp and not user_repo.is_token_revoked(db, jti):
        user_repo.revoke_token(db, jti, datetime.fromtimestamp(exp, tz=timezone.utc))
        db.commit()


def delete_account(db: Session, user: User, password: str) -> None:
    """Delete the user and their data after confirming the password."""
    if not verify_password(password, user.hashed_password):
        raise InvalidInputError("Password is incorrect. Account was not deleted.")
    vector_store.delete_user(user.id)
    user_repo.delete(db, user)
    db.commit()
